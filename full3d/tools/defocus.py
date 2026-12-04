# Lens blur of the background plates as a per-pixel Gaussian, for mattes that are drawn from the sharp render (depth, masks) but sit on the
# lens-blurred plate DOF_* in After Effects. Review 12-04 (user, E10): the shadow matte kept every grass blade and leaf edge of the sharp
# render, so crisp light lines showed through the blurred floor next to the hand.
#   sigma_map(root, stem)  -> 4K map of the blur (Gaussian sigma, px) of that plate, from its depth map Z_* (gen/g3d/v5; .5 = focus)
#   varblur(m, sig)        -> m blurred by sig, pixel by pixel (stack of Gaussians, linear between the two nearest)
# Thin lens: circle of confusion (px) = f_px * (f / N) / (zf - f) * |1 - zf / z|, and with the depth map v = 1 - zf / (2 z): |1 - zf/z| = |2v - 1|.
# A disc of that diameter has the spread of a Gaussian with sigma = diameter / 4.
import os
import numpy as np, cv2

W4, H4 = 3840, 2160
# plate -> pixels of focal length at 4K, focus (m), f-number behind the focus, f-number in front of it. Behind the focus the garden lens was
# opened on 12-04 (garden3d FLU_DOFK .5, then .67 = 1.5x the old blur circle; E11 .8); the rows in front keep the old lens (tools/dof_mix.py),
# the switch is at v .50 - .535.
LENS = {
    'BG_E01_E03': (51.470550537 / 36 * 3840, 6.7, 1.5 * .67, 1.5),
    'BG_E02': (51.084049 / 36 * 3840, 3.4, 2.2 * .67, 2.2),
    'BG_E04_E06_E07': (1857.8 * 3840 / 1672, 7.4, .62 * .67, .62),
    'BG_E08': (1857.8 * 3840 / 1672, 7.4, .62 * .67, .62),        # the E08 plate (bg8) is rendered with the E04 lens; 8.4 / 2.4 is only the framing plate
    'BG_E05': (2923., 4.0, .58 * .67, .58),
    'BG_E09_E12': (2923., 4.2, .58 * .67, .58),
    'BG_E11': (7200., 2.3, 2.67 * .8, 2.67),
    'BG_E10': (7200., .85, 2.8, 2.8),
    'BG_H01': (2827.3, 4.5, .9, .9),
}
LEVELS = (0., 1., 2., 4., 8., 16., 32., 64., 128.)
rd = lambda p: cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)


def _depth(root, stem, size=None):
    z = rd(os.path.join(root, 'gen', 'g3d', 'v5', stem.replace('BG_', 'Z_') + '.png'))
    z = z if z.ndim == 2 else z[..., 0]
    v = z.astype(np.float32) / (65535 if z.dtype == np.uint16 else 255)
    return v if size is None else cv2.resize(v, size, interpolation=cv2.INTER_AREA)


def _k(stem):
    f_px, zf, nb, nf = LENS[stem]
    f = f_px * .036 / 3840
    return f_px * (f / nb) / (zf - f), f_px * (f / nf) / (zf - f)


def blurred(m, s):
    if s <= 0:
        return m
    k = 1
    while s / k > 6 and k < 32:
        k *= 2
    h, w = m.shape[:2]
    small = cv2.resize(m, (w // k, h // k), interpolation=cv2.INTER_AREA) if k > 1 else m
    b = cv2.GaussianBlur(small, (0, 0), s / k)
    return cv2.resize(b, (w, h), interpolation=cv2.INTER_LINEAR) if k > 1 else b


def weights(sig):
    """per level of LEVELS: weight map (linear between the two levels around sig); reuse it for every frame of a plate"""
    sig = np.clip(sig, 0, LEVELS[-1] - 1e-3).astype(np.float32)
    i = np.searchsorted(LEVELS, sig, side='right') - 1
    L = np.array(LEVELS, np.float32)
    t = (sig - L[i]) / (L[i + 1] - L[i])
    W = {}
    for q in np.unique(i):
        s_ = i == q
        for qq, ww in ((q, 1 - t), (q + 1, t)):
            if qq not in W:
                W[qq] = np.zeros(sig.shape, np.float32)
            W[qq][s_] += ww[s_]
    return W


def varblur(m, sig=None, W=None):
    W = weights(sig) if W is None else W
    m = m.astype(np.float32)
    out = np.zeros_like(m)
    for q, w in W.items():
        out += blurred(m, LEVELS[q]) * w
    return out


def fit_k(root, stem):
    """Lens of a plate measured from the plate itself: the blur of the sharp render that matches the lens render best (960x540)."""
    g = lambda p: cv2.cvtColor(cv2.resize(rd(p)[..., :3], (960, 540), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32) / 65535
    B = g(os.path.join(root, 'AF', 'BG_3D', stem + '.png'))
    D = g(os.path.join(root, 'AF', 'BG_3D', stem.replace('BG_', 'DOF_') + '.png'))
    v = _depth(root, stem, (960, 540))
    a = np.abs(2 * v - 1)
    tex = cv2.GaussianBlur(np.abs(cv2.Laplacian(B, cv2.CV_32F)), (0, 0), 6)
    sel = (v > .56) & (v < .995) & (tex > np.percentile(tex, 60))
    best = None
    for K in np.geomspace(4, 500, 36):
        e = float(((varblur(B, K * a / 16) - D)[sel] ** 2).mean())
        if best is None or e < best[0]:
            best = (e, K)
    return float(best[1])


def sigma_map(root, stem):
    v = _depth(root, stem)
    if stem in LENS:
        kb, kf = _k(stem)
    else:
        kb = kf = fit_k(root, stem)
    x = np.clip((v - .50) / .035, 0, 1)
    k = kf + (kb - kf) * x * x * (3 - 2 * x)
    return (k * np.abs(2 * v - 1) / 4).astype(np.float32)


if __name__ == '__main__':          # python -X utf8 tools/defocus.py <project> <plate stem ...>: lens from the table next to the measured one
    import sys
    for st in sys.argv[2:]:
        print(st, 'table', [round(x, 1) for x in _k(st)] if st in LENS else '-', 'measured', round(fit_k(sys.argv[1], st), 1), flush=True)
