# Shadow mattes for After Effects, 3840x2160 8 bit (white = full shadow): the measured contact shadows (only where the set has a floor or a block)
# together with the shadows thrown along the key light of the set (tools/shadow_cast.py). Also writes what a full shadow takes off the LogC code values.
#   python -I tools/shadow_finish.py <project_dir> [shot ...]   -> AF/BG_3D/shadow/<shot>/SH_<shot>_####.png  and  AF/BG_3D/shadow/offsets.json
import sys, os, json
import numpy as np, cv2
root = sys.argv[1]
OUT = os.path.join(root, 'AF', 'BG_3D', 'shadow')
#        mask   receivers          s at full   dead zone  feet band (px up, down, of 540)
CFG = {'E02': ('E02', ('block',), .40, .05, None), 'E03': ('E01', ('block', 'floor'), .42, .05, None), 'E04': ('E04', ('floor',), .30, .035, (34, 22)),
       'E06': ('E04', ('floor',), .30, .035, (26, 14)), 'E07': ('E04', ('floor',), .30, .035, (26, 14)), 'E08': ('E04', ('floor',), .36, .04, (40, 34)),
       'G01': ('G08', ('block',), .58, .05, None), 'G05': ('G08', ('block',), .58, .05, None), 'G08': ('G08', ('block',), .58, .05, None), 'H01': ('H01', ('block',), .25, .025, None)}
# what a full shadow leaves of the plate (linear R, G, B), measured on the shadows the set throws itself: pink floor, block, flowers, town, terrace
FULL = {'E': (.60, .57, .60), 'H': (.50, .49, .52), 'G': (.38, .36, .42)}
FLOOR, BLOCK = (.615, .645, .685), (.60, .61, .64)
FULL.update({'E03': FLOOR, 'E04': FLOOR, 'E06': FLOOR, 'E07': FLOOR, 'E08': FLOOR, 'E01': BLOCK, 'E02': BLOCK, 'E10': (.64, .64, .66)})
rd = lambda p: cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)


def wr(p, im, q=None):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    cv2.imencode('.png', im, q or [])[1].tofile(p)


SOFT = {'E02': 6, 'E03': 2}                  # close floor / block shadows with a wider penumbra
CAST = os.path.join(root, 'gen', 'shadow_cast')
shots = json.load(open(os.path.join(root, 'project.json'), encoding='utf-8'))['shots']
ALL = sorted(set(CFG) | set(d for d in os.listdir(CAST) if not d.endswith('_a')))
ONLY = '--colour' in sys.argv          # only recompute what a full shadow does to the colours
sel = [a for a in sys.argv[2:] if not a.startswith('--')] or ALL


W4, H4 = 3840, 2160
_z = {}


def depth(code):                             # (relative) depth of the plate, 4K and at the pixels the shadow was traced for
    if code not in _z:
        z = rd(os.path.join(root, 'gen', 'g3d', 'v5', shots[code]['bg'].replace('BG_', 'Z_') + '.png'))
        z = z if z.ndim == 2 else z[..., 0]
        lo = cv2.resize(z, (960, 540), interpolation=cv2.INTER_NEAREST)
        f = lambda v: (1 / np.maximum(1 - v.astype(np.float32) / 65535, 1e-4)).astype(np.float32)
        _z.clear()
        _z[code] = f(z), f(lo)
    return _z[code]


def cast(code, i):                           # 960x540 -> 4K, cut at the outlines of petals, leaves and blocks (joint bilateral, guided by the depth)
    p = os.path.join(CAST, code, 'c_%04d.png' % (i + 1))
    if not os.path.exists(p):
        return None
    c = rd(p).copy()
    n_, lb, st, _ = cv2.connectedComponentsWithStats((c > 8).astype(np.uint8), connectivity=8)
    for q in range(1, n_):
        if st[q, cv2.CC_STAT_AREA] < 60:                   # specks along the edges, from a depth between two pieces
            c[lb == q] = 0
    out = np.zeros((H4, W4), np.float32)
    ys, xs = np.where(c > 1)
    if not len(ys):
        return out
    Z, zl = depth(code)
    y0, y1, x0, x1 = max(0, ys.min() - 3), min(540, ys.max() + 4), max(0, xs.min() - 3), min(960, xs.max() + 4)
    Y, X = np.arange(y0 * 4, y1 * 4), np.arange(x0 * 4, x1 * 4)
    u, v = (X + .5) / 4 - .5, (Y + .5) / 4 - .5
    bu, bv = np.floor(u).astype(int), np.floor(v).astype(int)
    zz = Z[y0 * 4:y1 * 4, x0 * 4:x1 * 4]
    cf = c.astype(np.float32) / 255
    num, den = np.zeros_like(zz), np.zeros_like(zz)
    for dy in (-1, 0, 1, 2):
        iy = np.clip(bv + dy, 0, 539)
        wy = np.exp(-((bv + dy - v) ** 2) / .98).astype(np.float32)[:, None]
        for dx in (-1, 0, 1, 2):
            ix = np.clip(bu + dx, 0, 959)
            ws = wy * np.exp(-((bu + dx - u) ** 2) / .98).astype(np.float32)[None]
            g = np.ix_(iy, ix)
            w = ws * (np.exp(-((zl[g] - zz) / (.012 * zz)) ** 2) + 1e-6)
            num += w * cf[g]
            den += w
    r = (np.clip(num / np.maximum(den, 1e-12), 0, 1) * 255 + .5).astype(np.uint8)
    out[y0 * 4:y1 * 4, x0 * 4:x1 * 4] = cv2.medianBlur(r, 3).astype(np.float32) / 255
    return out

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import defocus
_sg = {}


def lens(code, m):       # review 12-04 (E10): the matte darkens the lens-blurred plate DOF_*, so it gets the same blur, pixel by pixel from the
    st = shots[code]['bg']   # depth map; drawn sharp, every grass blade and leaf edge showed as a crisp light line in the blurred floor
    if st not in _sg:
        _sg.clear()
        sg = defocus.sigma_map(root, st)
        _sg[st] = sg, defocus.weights(sg)
        print(code, 'lens blur of', st, 'sigma px median', round(float(np.median(sg)), 1), 'max', round(float(sg.max()), 1), flush=True)
    sg, W = _sg[st]
    ys, xs = np.where(m > .002)
    if not len(ys):
        return m
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    pad = int(3 * min(float(sg[y0:y1, x0:x1].max()), defocus.LEVELS[-1])) + 8
    y0, y1, x0, x1 = max(0, y0 - pad), min(m.shape[0], y1 + pad), max(0, x0 - pad), min(m.shape[1], x1 + pad)
    out = np.zeros_like(m)
    out[y0:y1, x0:x1] = defocus.varblur(m[y0:y1, x0:x1], W={q: w[y0:y1, x0:x1] for q, w in W.items()})
    return out


for code in ([] if ONLY else sel):
    if code not in CFG:                   # close shots: only the thrown shadow
        n_ = len(os.listdir(os.path.join(CAST, code)))
        for i in range(n_):
            wr(os.path.join(OUT, code, 'SH_%s_%04d.png' % (code, i + 1)), np.clip(lens(code, cast(code, i)) * 255 + .5, 0, 255).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 9])
        print(code, n_, 'frames, thrown only')
        continue
    mn, rec, full, dead, band = CFG[code]
    M = np.zeros((1080, 1920), np.float32)
    for t in rec:
        M = np.maximum(M, rd(os.path.join(root, 'gen', 'shadow', 'mask_%s_%s.png' % (mn, t)))[..., 3].astype(np.float32) / 255)
    d = os.path.join(root, 'gen', 'shadow', code)
    fs = sorted(os.listdir(d))
    ad = os.path.join(root, 'gen', 'alpha', code)
    afs = sorted(os.listdir(ad))
    yy = np.arange(1080, dtype=np.float32)[:, None] / 2
    feet = []
    for i in range(len(fs)):
        a = rd(os.path.join(ad, afs[min(i, len(afs) - 1)]))[..., 3]
        rows = np.where((a > 128).sum(1) > 3)[0]
        feet.append(float(rows.max()) if len(rows) else (feet[-1] if feet else 400.0))
    raw = list(feet)
    feet = np.convolve(np.pad(feet, 3, mode='edge'), np.ones(7) / 7, 'valid')
    for i, f in enumerate(fs):
        s = rd(os.path.join(d, f)).astype(np.float32) / 255 * .6
        b = cv2.GaussianBlur(s, (0, 0), 6)
        k = np.clip((s - .10) / .12, 0, 1)                 # strong shadows stay crisp, faint ones are smoothed
        s = s * k + b * (1 - k)
        s = cv2.resize(s, (1920, 1080), interpolation=cv2.INTER_CUBIC)
        m = np.clip((s - dead) / (full - dead), 0, 1)
        m = m * m * (3 - 2 * m) * .5 + m * .5
        if band:                             # specks that belong to no shadow
            n_, lb, st, _ = cv2.connectedComponentsWithStats((m > .06).astype(np.uint8), connectivity=8)
            big = np.zeros(n_, np.float32)
            for q in range(1, n_):
                big[q] = 1 if st[q, cv2.CC_STAT_AREA] > 3500 else 0
            m *= cv2.GaussianBlur(cv2.dilate(big[lb], np.ones((9, 9))), (0, 0), 3)
        if band:
            up, dn = band
            m *= np.clip((yy - (feet[i] - up)) / 8, 0, 1) * np.clip(((feet[i] + dn) - yy) / 8, 0, 1)
        if band or code == 'E03':            # soles on the floor: a soft contact line under the lowest part of the person
            a = rd(os.path.join(ad, afs[min(i, len(afs) - 1)]))[..., 3].astype(np.float32) / 255
            y0 = int(raw[min(i, len(raw) - 1)])
            lo = np.zeros_like(a)                              # bottom edge of every sole, column by column (both shoes, also the one further back)
            for x in np.where((a[max(0, y0 - 22):y0 + 3] > .5).any(0))[0]:
                yb = int(np.where(a[:y0 + 3, x] > .5)[0].max())
                if yb >= y0 - 22:
                    lo[max(0, yb - 2):yb + 2, x] = 1
            c1 = np.roll(cv2.GaussianBlur(lo, (0, 0), 2.5, sigmaY=1.1), 2, axis=0)
            c2 = np.roll(cv2.GaussianBlur(lo, (0, 0), 8, sigmaY=2.6), 3, axis=0)
            c3 = np.roll(cv2.GaussianBlur(lo, (0, 0), 16, sigmaY=4.5), 4, axis=0)
            c = np.clip(c1 * .6 + c2 * 1.0 + c3 * 1.1, 0, 1)
            c[:max(0, y0 - 34)] = 0
            c = cv2.resize(c, (1920, 1080), interpolation=cv2.INTER_CUBIC)
            m = 1 - (1 - m) * (1 - np.clip(c, 0, 1) * (.8 if code == 'E04' else 1))
        m *= M
        k = cast(code, i)
        m = np.clip(cv2.resize(m, (W4, H4), interpolation=cv2.INTER_CUBIC), 0, 1)
        if k is not None:
            m = 1 - (1 - m) * (1 - k)
        if code in SOFT:
            m = cv2.GaussianBlur(m, (0, 0), SOFT[code] * m.shape[1] / 1920)
        m = lens(code, m)
        wr(os.path.join(OUT, code, 'SH_%s_%04d.png' % (code, i + 1)), np.clip(m * 255 + .5, 0, 255).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 9])
    print(code, len(fs), 'frames, feet', round(float(feet.min())), round(float(feet.max())))
# what a full shadow takes off the LogC code values of the plate (median over the mid tones, per shot because every shot has its own LUT)


def cube(p):
    n, rows = 0, []
    for l in open(p, encoding='utf-8', errors='ignore'):
        q = l.split()
        if not q:
            continue
        if q[0] == 'LUT_3D_SIZE':
            n = int(q[1])
        elif q[0][0].isdigit() or q[0][0] in '-.':
            rows.append([float(v) for v in q[:3]])
    return np.array(rows, np.float32).reshape(n, n, n, 3)


def ap(c, x):                             # trilinear, x: N,3 (R, G, B)
    n = c.shape[0]
    g = np.clip(x, 0, 1) * (n - 1)
    i0 = np.clip(np.floor(g).astype(int), 0, n - 2)
    w = g - i0
    o = 0
    for d in range(8):
        b = [(d >> q) & 1 for q in range(3)]
        ww = np.prod([np.where(b[q], w[:, q], 1 - w[:, q]) for q in range(3)], 0)
        o = o + ww[:, None] * c[i0[:, 2] + b[2], i0[:, 1] + b[1], i0[:, 0] + b[0]]
    return o


jf, jl = os.path.join(OUT, 'offsets.json'), os.path.join(OUT, 'levels.json')
off = json.load(open(jf)) if os.path.exists(jf) else {}
lev = json.load(open(jl)) if os.path.exists(jl) else {}
for code in sel:
    im = rd(os.path.join(root, 'gen', 'g3d', 'final', shots[code]['bg'] + '.png'))[..., :3][..., ::-1]
    x = cv2.resize(im.astype(np.float32) / 65535, (480, 270), interpolation=cv2.INTER_AREA)
    d = os.path.join(OUT, code)                       # where this shot really gets shadow
    cov = np.zeros((270, 480), np.float32)
    for f in sorted(os.listdir(d))[::4]:
        cov = np.maximum(cov, cv2.resize(rd(os.path.join(d, f)), (480, 270), interpolation=cv2.INTER_AREA).astype(np.float32) / 255)
    x, w = x.reshape(-1, 3), cov.reshape(-1)
    k = (x.min(1) > .04) & (x.max(1) < .995)
    x, w = x[k], w[k] + .004
    ful = FULL.get(code, FULL[code[0]])
    l = np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4) * np.array(ful, np.float32)
    y = np.where(l <= .0031308, l * 12.92, 1.055 * np.power(np.maximum(l, 1e-8), 1 / 2.4) - .055)
    c = cube(os.path.join(root, 'handoff', 'flareu-lut-logc', 'lut', 'by_shot', code + '_AI_Rec709_to_LogC.cube'))
    X, Y = ap(c, x.astype(np.float32)), ap(c, y.astype(np.float32))
    off[code] = [round(float(v), 5) for v in ((Y - X) * w[:, None]).sum(0) / w.sum()]
    lev[code] = []                                    # per channel: output black, output white, gamma of a Levels effect that does the same
    for q in range(3):
        best = None
        for g in np.arange(.5, 2.01, .02):
            A = np.stack([np.ones(len(x)), np.clip(X[:, q], 0, 1) ** (1 / g)], 1)
            sol = np.linalg.lstsq(A * np.sqrt(w)[:, None], Y[:, q] * np.sqrt(w), rcond=None)[0]
            ob = float(np.clip(sol[0], 0, .5)); ow = float(np.clip(sol[0] + sol[1], .2, 1))
            e = float((w * (ob + (ow - ob) * A[:, 1] - Y[:, q]) ** 2).sum() / w.sum())
            if best is None or e < best[0]:
                best = (e, ob, ow, float(g))
        lev[code].append([round(v, 5) for v in best[1:]])
    print(code, 'offset', off[code], 'levels', lev[code], 'rms', round(best[0] ** .5, 4), flush=True)
json.dump(off, open(jf, 'w'), indent=1)
json.dump(lev, open(jl, 'w'), indent=1)