# Performer behind the paper flower of E04 E06 E07 (review 12-04 late, user's crops next to the red flower: "fix every one of these").
# On set a real paper flower stood in front of the performers; the keyer cut it out, so the key has a hole the shape of the REAL flower.
# The CG flower (FG3D) is a little different: its petal tips, the notches between them, the gap between head and leaf and the leaves
# themselves (the real ones hang ~70 px lower) do not match that hole, so the set showed through the performer (pale teal notch between
# two petal tips) or a cut-off piece of the performer showed in a gap (grey triangle between the petals and the leaf).
# Fix: the real flower (head, leaves, stem) is found once per shot on the camera original (colour against the screen, only where the key is
# transparent in every frame); inside it the key is filled from the performer around it (push-pull fill of the premultiplied colour and of
# the alpha), so the performer simply continues behind the CG flower, and stays transparent where the screen was around it.
#   python -X utf8 tools/key_holdfill.py [shot ...]  -> AF/CorridorKey2_KEY_FINAL2/FlareU_A-<shot>_KEY_FIX.mov   (+ gen/key_holdfill/P_<shot>.png)
#   --check n,n  : no movie, writes gen/key_holdfill/chk_<shot>_<n>.png (old | new key over magenta)
# After Effects caches movies by path: a new run needs a folder name AE has never seen (here and KD2 in ae_layers.jsx).
import sys, os, glob, subprocess
import numpy as np, cv2
from scipy.ndimage import median_filter, binary_fill_holes

FF = os.environ.get("FFMPEG", "ffmpeg")      # ffmpeg (set FFMPEG when it is not on PATH)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 3840, 2160
X0, Y0, X1, Y1 = 1650, 1000, 2800, 2160          # around the real flower (same camera for E04 E06 E07)
SRC = os.path.join(ROOT, 'AF', 'CorridorKey2_KEY_FINAL')
DST = os.path.join(ROOT, 'AF', 'CorridorKey2_KEY_FINAL2')
GEN = os.path.join(ROOT, 'gen', 'key_holdfill')
GROW = 5            # px around the found flower: its edge pixels in the key are mixed with the paper
args = sys.argv[1:]
check = None
if '--check' in args:
    i = args.index('--check'); check = [int(v) for v in args[i + 1].split(',')]; del args[i:i + 2]
shots = args or ['E04', 'E06', 'E07']
rd = lambda p: cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)
wr = lambda p, im: cv2.imencode('.png', im)[1].tofile(p)


def key_path(code):
    return glob.glob(os.path.join(SRC, 'FlareU_A-%s*_KEY_FIX.mov' % code))[0]


def read(path, fmt, c):
    p = subprocess.Popen([FF, '-v', 'error', '-i', path, '-f', 'rawvideo', '-pix_fmt', fmt, '-'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=W * H * c * 2)
    while True:
        b = p.stdout.read(W * H * c * 2)
        if len(b) < W * H * c * 2:
            break
        yield np.frombuffer(b, np.uint16).reshape(H, W, c)
    p.stdout.close(); p.wait()


def prop(code):
    """mask of the real flower inside the ROI (bool), cached as a PNG"""
    pp = os.path.join(GEN, 'P_%s.png' % code)
    if os.path.exists(pp):
        return rd(pp) > 127
    al = np.stack([f[Y0:Y1, X0:X1, 3] for f in read(key_path(code), 'rgba64le', 4)])
    A = al.max(0) < 1500                        # never part of a performer in this shot
    n = int(np.argmin((al > 32767).reshape(len(al), -1).mean(1)))
    raw = glob.glob(os.path.join(ROOT, 'AF', '원본', 'FlareU_A-%s*.mov' % code))[0]
    for k, f in enumerate(read(raw, 'rgb48le', 3)):
        if k == n:
            f = cv2.GaussianBlur(f[Y0:Y1, X0:X1].astype(np.float32) / 65535, (0, 0), 1.5)
            break
    R, G, B = f[..., 0], f[..., 1], f[..., 2]
    dev = np.zeros(R.shape, np.float32)
    for v, sc in ((R - B, .02), ((R + G + B) / 3, .035), (R - G, .03)):     # distance from the screen of the same row (wall / floor)
        sm = cv2.resize(v, (v.shape[1] // 8, v.shape[0] // 8), interpolation=cv2.INTER_AREA)
        md = cv2.resize(median_filter(sm, size=(1, 101), mode='nearest'), (v.shape[1], v.shape[0]), interpolation=cv2.INTER_LINEAR)
        dev = np.maximum(dev, np.abs(v - md) / sc)
    head = (R - G > -.05) & A                  # red paper and the yellow middle
    ns = cv2.morphologyEx(((dev > 1) & A).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
    nl, lab, st, _ = cv2.connectedComponentsWithStats((ns | head).astype(np.uint8), 8)
    P = np.isin(lab, [l for l in np.unique(lab[head]) if l and st[l, 4] > 2000])
    P = binary_fill_holes(cv2.morphologyEx(P.astype(np.uint8), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))) > 0)
    os.makedirs(GEN, exist_ok=True)
    wr(pp, P.astype(np.uint8) * 255)
    print(code, 'real flower from frame', n, int(P.sum()), 'px', flush=True)
    return P


def pushpull(v, w):
    """fill where w = 0 from the known pixels around (pyramid of weighted means; a pixel takes the finest level that has known neighbours,
    so it gets what is right next to it - performer or screen - and never more than the values around it, no overshoot)"""
    lv = [(v * w[..., None], w)]
    while min(lv[-1][1].shape) > 8:
        pv, pw = lv[-1]
        s_ = (max(1, pw.shape[1] // 2), max(1, pw.shape[0] // 2))
        lv.append((cv2.resize(pv, s_, interpolation=cv2.INTER_AREA), cv2.resize(pw, s_, interpolation=cv2.INTER_AREA)))
    pv, pw = lv[-1]
    c = pv / np.maximum(pw, 1e-6)[..., None]
    for pv, pw in lv[-2::-1]:
        up = cv2.resize(c, (pw.shape[1], pw.shape[0]), interpolation=cv2.INTER_LINEAR)
        t = np.clip(pw * 4, 0, 1)[..., None]
        c = t * (pv / np.maximum(pw, 1e-6)[..., None]) + (1 - t) * up
    return c


def fill(K, U):
    """K: ROI RGBA uint16 (straight), U: uint8 mask -> ROI with U filled from around it (premultiplied colour and alpha)"""
    k = K.astype(np.float32) / 65535
    a = k[..., 3:]
    o = pushpull(np.concatenate([k[..., :3] * a, a], -1), (U == 0).astype(np.float32))
    na = np.clip(o[..., 3:], 0, 1)
    rgb = np.where(na > 2e-3, o[..., :3] / np.maximum(na, 2e-3), o[..., :3])
    # deeper inside the flower the mean of both sides would read as a haze of the performer: there the alpha is made decisive
    d = cv2.distanceTransform(U, cv2.DIST_L2, 5)[..., None]
    t, x = np.clip((d - 6) / 24, 0, 1), np.clip((na - .3) / .4, 0, 1)
    na = na * (1 - t) + x * x * (3 - 2 * x) * t
    out = np.concatenate([np.clip(rgb, 0, 1), na], -1)
    m = U.astype(bool)
    r = K.copy()
    r[m] = (out[m] * 65535 + .5).astype(np.uint16)
    return r


def main():
    os.makedirs(DST, exist_ok=True)
    for code in shots:
        P = prop(code)
        U = cv2.dilate(P.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * GROW + 1, 2 * GROW + 1)))
        src = key_path(code)
        dst = os.path.join(DST, os.path.basename(src))
        w = None
        if check is None:
            w = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba64le', '-s', '%dx%d' % (W, H), '-r', '24000/1001', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-i', '-',
                                  '-c:v', 'prores_ks', '-profile:v', '4444xq', '-pix_fmt', 'yuva444p12le', '-alpha_bits', '16', '-qscale:v', '1', '-bits_per_mb', '8000', '-vendor', 'apl0',
                                  '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-movflags', '+write_colr', dst], stdin=subprocess.PIPE, bufsize=W * H * 8)
        n = moved = 0
        ring = cv2.dilate(U, np.ones((25, 25), np.uint8)) & ~U
        for f in read(src, 'rgba64le', 4):
            if check is not None and n > max(check):
                break
            f = f.copy()
            roi = f[Y0:Y1, X0:X1]
            if (roi[..., 3][ring > 0] > 600).any():          # a performer touches the flower in this frame
                new = fill(roi, U)
                moved += 1
                if check is not None and n in check:
                    def mg(x):
                        x = x.astype(np.float32) / 65535
                        return (np.clip(x[..., :3] * x[..., 3:] + np.array([1, 0, 1]) * (1 - x[..., 3:]), 0, 1)[..., ::-1] * 255).astype(np.uint8)
                    wr(os.path.join(GEN, 'chk_%s_%04d.png' % (code, n)), np.hstack([mg(roi), mg(new)]))
                f[Y0:Y1, X0:X1] = new
            if w:
                w.stdin.write(f.tobytes())
            n += 1
        if w:
            w.stdin.close(); w.wait()
        print(code, n, 'frames,', moved, 'with the performer at the flower ->', dst if w else 'check only', flush=True)


main()
