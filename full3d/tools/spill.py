# Green spill of the performers, measured and removed in camera-linear light. Functions only; used by spill_layer.py and the previews.
#   q = G / (R^.42 * B^.58): about 1 for white and lit skin, .85 for the pink vest, 1.3-1.6 for skin and hair that face the green floor,
#   1.4-2.2 for the cream trousers next to the green block, 3.5-4.2 for the screen itself.
# The limit is not a fixed number: per shot it is the q at which skin and cream look like skin and cream through the LUT and the shot match of the comp.
# Cloth that really is green or mint (hat of the 2nd performer, rosette, collar) sits in the zones of spill_zones.json and only loses the green of the light.
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lc import *

ZF = os.path.join(ROOT, 'tools', 'spill_zones.json')
ZONES = json.load(open(ZF, encoding='utf-8')) if os.path.exists(ZF) else {}
OPT = dict(rest=.05, lum=.6, amb=1.22, pink=.75, skin=.33, cream=.42)
WIDE = ('E01', 'E03', 'E04', 'E06', 'E07', 'E08', 'G01', 'G05', 'G08', 'H01')


def sstep(x, a, b):
    t = ((x - a) / (b - a)).clamp(0, 1)
    return t * t * (3 - 2 * t)


def rb0(code):
    return 1.05 if code[0] == 'E' else 3.0


def qmap(L, s=1.6):
    B = blur(L.clamp_min(0), s).clamp_min(2e-4)
    return B[:, 1:2] / (B[:, :1] ** .42 * B[:, 2:] ** .58), B[:, :1] / B[:, 2:]


_L = {}


def limits(code):
    """(q of cream, q of skin): where the display green sits between blue and red as it does on cream cloth and on skin"""
    if code not in _L:
        out = []
        for rb, pos in ((rb0(code), OPT['cream']), (rb0(code) * 1.36, OPT['skin'])):
            v = []
            for lev in (.08, .2, .4):
                q = torch.linspace(.85, 1.5, 66, device=DEV)
                B = lev / rb ** .5; R = B * rb
                x = torch.stack([torch.full_like(q, R), q * R ** .42 * B ** .58, torch.full_like(q, B)], 0)[None, :, :, None]
                d = disp(tolog(x), code)[0, :, :, 0]
                # cream under white light: red and blue are almost equal, there the green simply may not exceed the mean of both
                span = (d[0] - d[2])
                tgt = torch.where(span > .05, d[2] + pos * span, (d[0] + d[2]) / 2)
                v.append(q[((d[1] - tgt).abs()).argmin()].item())
            out.append(float(np.median(v)))
        _L[code] = out
    return _L[code]


def zone(code, n, al):
    """soft masks of cloth that keeps its own green (hat, mint) and of the pink vest where the floor makes it look like skin"""
    M = {k: np.zeros((H // 4, W // 4), np.float32) for k in ('hat', 'mint', 'pink')}
    for z in ZONES.get(code, {}).get('keep', []):
        if 'top' in z:                  # follows the top of the figure inside an x range
            x0, x1 = z['top']
            ys = torch.nonzero((al[0, 0, :, x0:x1] > .5).sum(1) > 6)
            if len(ys) == 0:
                continue
            y = int(ys[0])
            p = np.array([x0, y - 30, x1, y - 30, x1, y + z['h'], x0, y + z['h']], float)
        else:
            k = z['k']
            if len(k) == 1 or n <= k[0][0]:
                p = np.array(k[0][1], float)
            elif n >= k[-1][0]:
                p = np.array(k[-1][1], float)
            else:
                i = max(j for j in range(len(k)) if k[j][0] <= n)
                t = (n - k[i][0]) / (k[i + 1][0] - k[i][0])
                p = np.array(k[i][1], float) * (1 - t) + np.array(k[i + 1][1], float) * t
        m = np.zeros((H // 4, W // 4), np.float32)
        cv2.fillPoly(m, [np.round(p.reshape(-1, 2) / 4).astype(np.int32)], z.get('a', 1.0), cv2.LINE_AA)
        M[z['kind']] = np.maximum(M[z['kind']], cv2.GaussianBlur(m, (0, 0), 14 if z['kind'] == 'pink' else 5))
    up = lambda m: TF.interpolate(torch.from_numpy(m)[None, None].to(DEV), size=(H, W), mode='bilinear', align_corners=False)
    return up(M['hat']), up(M['mint']), up(M['pink'])


def despill(F, al, code, n):
    """F: 1,3,H,W LogC, straight colour of the key -> LogC without spill"""
    o = dict(OPT); o.update(ZONES.get(code, {}).get('opt', {}))
    L = tolin(F)
    q, rb = qmap(L)
    rn = rb / rb0(code)
    lc_, ls_ = limits(code)
    lim = lc_ + (ls_ - lc_) * sstep(rn, 1.08, 1.3)
    t = torch.where(q > lim, lim + (q - lim) * o['rest'], q)
    k = ((q - (lim - .06)) / .12).clamp(0, 1)                       # soft start
    t = torch.minimum(q, t * k + q * (1 - k))
    # pink cloth that the green floor turned beige: back to the pink of the same cloth next to it
    s = 18 if code in WIDE else 70
    q3, _ = qmap(L, 4)
    sure = ((rn > 1.14) & (rn < 1.75) & (q3 < (ls_ - .12)) & (al > .9)).float()
    skin = ((rn > 1.2) & (q3 > ls_ + .06) & (al > .9)).float()
    ps, pk = blur(sure, s), blur(skin, s)
    pp = sstep(ps / (ps + 1.6 * pk + .02), .45, .75) * sstep(rn, 1.1, 1.22) * (1 - sstep(rn, 1.7, 2.1)) * (1 - sstep(q, ls_ + .12, ls_ + .35))
    qp = ls_ - .16
    zh, zm, zp = zone(code, n, al)
    pp = torch.maximum(pp * o['pink'], .55 * zp * sstep(rn, 1.1, 1.22) * (1 - sstep(rn, 1.7, 2.1)))
    t = t - pp * (t - qp).clamp_min(0)
    # cloth that is green by itself
    yl = blur(F.mean(1, keepdim=True), 4)            # hair and eyes inside a zone are never cloth
    zh, zm = zh * sstep(yl, .28, .36), zm * sstep(yl, .34, .41)
    P = zm * sstep(q, lc_ + .14, lc_ + .34) * (1 - sstep(rn, 1.12, 1.3))
    t1 = torch.minimum(q, lc_ * (1 + (q / lc_ / o['amb'] - 1).clamp_min(0) * .75))
    t = t * (1 - P) + torch.maximum(t, t1) * P
    N = torch.cat([L[:, :1], L[:, 1:2] * (t / q), L[:, 2:]], 1)
    Yv = torch.tensor([.2919, .8237, -.1156], device=DEV).view(1, 3, 1, 1)       # luminance of ARRI wide gamut
    # review 12-04 (user: the two hats in one colour): the mint hat of the 1st performer takes the cream of the 2nd performer's hat,
    # measured on that hat (gen/grain/hat2.py): q and (R/B)/rb0 of the cream. Same luminance per pixel, so folds, print and shading stay.
    # Mint cloth: rn .83-.92 and q 1.5-1.9; cream rn 1.0-1.2, skin and orange hair rn > 1.3 - those stay out of the mask.
    hq, hr = o.get('hat_q', 1.19 if code[0] == 'H' else 1.15), o.get('hat_rn', 1.10 if code[0] == 'H' else 1.15)
    Ph = zh * sstep(q, 1.1, 1.3) * (1 - sstep(rn, 1.05, 1.2))
    if float(Ph.max()) > 0:
        rbc = rb0(code) * hr
        Y0 = (L * Yv).sum(1, keepdim=True).clamp_min(0)
        Rc = Y0 / (.2919 + .8237 * hq * rbc ** -.58 - .1156 / rbc)
        Nc = torch.cat([Rc, hq * Rc * rbc ** -.58, Rc / rbc], 1)
        N = N * (1 - Ph) + Nc * Ph
        P = torch.maximum(P, Ph)
    y0, y1 = blur((L * Yv).sum(1, keepdim=True), 1.6).clamp_min(1e-4), blur((N * Yv).sum(1, keepdim=True), 1.6).clamp_min(1e-4)
    N = N * (y0 / y1).clamp(1, 2.2) ** o['lum']
    return tolog(N), q, P
