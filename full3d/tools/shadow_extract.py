# Real cast shadows of the performers: each frame divided by the empty plate of the same locked-off camera, the person left out.
# python -I tools/shadow_extract.py <project_dir> [shot ...]      -> gen/shadow/<shot>/s_####.png (960x540, 8 bit, white = shadow), gen/shadow/<shot>_sheet.png
import sys, os
import numpy as np, cv2
root = sys.argv[1]
SRC = os.path.join(root, 'AF', '원본')
CLEAN = {'E02': None, 'E03': ('E01', 0), 'E04': ('E04', 0), 'E06': ('E04', 0), 'E07': ('E04', 0), 'E08': None, 'G01': ('G08', -1), 'G05': ('G08', -1), 'G08': ('G08', -1), 'H01': ('H01', 0)}
W, H = 960, 540


def lin(x):
    x = x / 255.0
    return np.maximum((np.power(10.0, (x - 0.385537) / 0.247190) - 0.052272) / 5.555556, 0.0005)


def load(code):
    f = [x for x in os.listdir(SRC) if x.startswith('FlareU_A-' + code)][0]
    c = cv2.VideoCapture(os.path.join(SRC, f))
    o = []
    while True:
        ok, im = c.read()
        if not ok:
            break
        o.append(cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32))
    return o


def alphas(code, n):
    d = os.path.join(root, 'gen', 'alpha', code)
    o = []
    for f in sorted(os.listdir(d)):
        im = cv2.imdecode(np.fromfile(os.path.join(d, f), np.uint8), cv2.IMREAD_UNCHANGED)
        o.append(im[..., 3].astype(np.float32) / 255)
    while len(o) < n:
        o.append(o[-1])
    return o[:n]


def wr(p, im):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    cv2.imencode('.png', im)[1].tofile(p)


for code in (sys.argv[2:] or list(CLEAN)):
    fr = load(code)
    n = len(fr)
    al = alphas(code, n)
    person = []
    for a, f in zip(al, fr):
        b = f[..., 1] - np.maximum(f[..., 0], f[..., 2])         # green key screen value
        p = (a > .04) | (b < 8)
        person.append(cv2.dilate(p.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))) > 0)
    L = [lin(cv2.GaussianBlur(f, (0, 0), 1.2))[..., 1] for f in fr]
    st = np.stack([np.where(p, np.nan, l) for l, p in zip(L, person)])
    pool, pc_ = st[::max(1, n // 40)], 90
    if isinstance(CLEAN[code], str):          # same cloth in the sister shot: share the clean areas
        f2 = load(CLEAN[code])
        a2 = alphas(CLEAN[code], len(f2))
        o2 = []
        for a, f in zip(a2, f2):
            p = (a > .04) | ((f[..., 1] - np.maximum(f[..., 0], f[..., 2])) < 8)
            p = cv2.dilate(p.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))) > 0
            o2.append(np.where(p, np.nan, lin(cv2.GaussianBlur(f, (0, 0), 1.2))[..., 1]))
        pool, pc_ = np.concatenate([pool[:18], np.stack(o2)[:: max(1, len(o2) // 18)][:18]]), 80
    own = np.nanpercentile(pool, pc_, axis=0).astype(np.float32)
    if isinstance(CLEAN[code], tuple):
        src, k = CLEAN[code]
        cf = fr if src == code else load(src)
        c = cf[k]
        sh, resp = cv2.phaseCorrelate(cv2.cvtColor(c.astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32), cv2.cvtColor(fr[n // 2].astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32))
        cl = lin(cv2.GaussianBlur(np.mean(cf[k:k + 3] if k >= 0 else cf[-3:], axis=0), (0, 0), 1.2))[..., 1]
        ok = np.isfinite(own)
        g = np.median((own / cl)[ok])
        cl = cl * g
        print(code, n, 'shift', np.round(sh, 2), round(resp, 2), 'gain', round(float(g), 3))
    else:
        cl = own.copy()
        print(code, n, 'own percentile plate')
    cl = np.where(np.isfinite(cl), cl, np.nan)
    m = ~np.isfinite(cl)
    cl = np.nan_to_num(cl, nan=float(np.nanmedian(cl)))
    out = []
    for l, p in zip(L, person):
        r = l / cl
        r = r / np.median(r[~(p | m)])
        s = np.clip(1 - r, 0, .6)
        bad = (p | m)
        # fill the person area from its surroundings (normalised blur, two scales)
        wgt = (~bad).astype(np.float32)
        sx, sy = (18, 2) if code[0] == 'E' else (9, 9)          # floor shadows run sideways: carry them on under the feet
        a_ = cv2.GaussianBlur(s * wgt, (0, 0), sx, sigmaY=sy) / np.maximum(cv2.GaussianBlur(wgt, (0, 0), sx, sigmaY=sy), 1e-3)
        a_ = np.where(cv2.GaussianBlur(wgt, (0, 0), sx, sigmaY=sy) < .02, 0, a_)
        s = np.where(bad, a_, s)
        out.append(cv2.bilateralFilter(s.astype(np.float32), 9, .10, 4))
    out = np.stack(out)
    k3 = np.stack([out[max(0, i - 1)] for i in range(n)]), out, np.stack([out[min(n - 1, i + 1)] for i in range(n)])
    out = np.median(np.stack(k3), axis=0)
    for i in range(n):
        wr(os.path.join(root, 'gen', 'shadow', code, 's_%04d.png' % (i + 1)), np.clip(out[i] * 255 / .6, 0, 255).astype(np.uint8))
    rows = []
    for q in (.1, .5, .9):
        i = int(q * (n - 1))
        rows.append(np.hstack([fr[i].astype(np.uint8), cv2.cvtColor(np.clip(out[i] * 255 / .4, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)]))
    wr(os.path.join(root, 'gen', 'shadow', code + '_sheet.png'), np.vstack(rows))
