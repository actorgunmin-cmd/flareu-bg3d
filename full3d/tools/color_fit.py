# Colour match of the performers to the light of the set, as values for the layer COLOR | <shot> (Levels per channel + Channel Mixer, in LogC).
#   python -X utf8 tools/color_fit.py [shot ...]   -> tools/color.json
# 1. despilled pixels of five frames, 2. how they should look in the comp (T below: colour temperature, saturation, exposure, shadows),
# 3. the Levels values that give this look through the comp's LUT and shot match.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spill import *
JS = os.path.join(ROOT, 'tools', 'color.json')
#            cream R/B  skin gets  saturation  skin L50  L50 gain  black  shadow R/B gain
GOAL = {'E': dict(cream=1.11, sat=1.24, skin=.60, gain=1.05, black=.16, sh=.97),
        'G': dict(cream=1.42, sat=1.10, skin=.49, gain=1.04, black=.13, sh=1.0),
        'H': dict(cream=1.34, sat=1.10, skin=.53, gain=1.10, black=.16, sh=1.0)}
OVR = {}
Yd = torch.tensor([.2126, .7152, .0722], device=DEV)
Yl = torch.tensor([.30, .59, .11], device=DEV)


def apply(x, p, full=None):
    """x N,3 LogC ; p dict g(3) ob(3) ow(3) ib sat  -> LogC, the same arithmetic as the two effects"""
    v = ((x - p['ib']) / (1 - p['ib'])).clamp(0, 1)
    v = v.clamp_min(1e-5) ** (1 / p['g'])
    v = p['ob'] + v * (p['ow'] - p['ob'])
    return v + (p['sat'] - 1) * (v - (v * Yl).sum(-1, keepdim=True))


def asimg(x):
    return x.T[None, :, :, None]


def fromjs(j):
    return {k: torch.tensor(v, dtype=torch.float32, device=DEV) for k, v in j.items() if k in ('g', 'ob', 'ow', 'ib', 'sat')}


def grade(F, code, C):
    """1,3,H,W"""
    if code not in C:
        return F
    s = F.shape
    return apply(F[0].reshape(3, -1).T, fromjs(C[code])).T.reshape(s).clamp(0, 1)


def count(path):
    return int(subprocess.run([FF.replace('ffmpeg.exe', 'ffprobe.exe'), '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=nb_frames', '-of', 'csv=p=0', path], capture_output=True, text=True).stdout.strip().strip(','))


def sample(code):
    X, nf = [], count(fix(code))
    for n in sorted(set(int(nf * f) for f in (.12, .3, .5, .7, .88))):
        x = frame(fix(code), True, n); a = x[:, 3:]
        if (a > .5).sum() < 20000:
            continue
        D, q, P = despill(x[:, :3], a, code, n)
        w = (erode((a > .99).float(), 6))
        d4, w4 = F4(D * w), F4(w)
        m = w4[0, 0] > .999
        v = d4[0][:, m].T
        L = tolin(d4); q2, rb = qmap(L, 1); rn = rb / rb0(code)
        X.append(torch.cat([v, q2[0, 0][m][:, None], rn[0, 0][m][:, None]], 1)[::max(1, len(v) // 40000)])
    return torch.cat(X)


def F4(x):
    return TF.avg_pool2d(x, 4)


def fit(code):
    o = dict(GOAL[code[0]]); o.update(OVR.get(code, {}))
    X = sample(code); x, q, rn = X[:, :3], X[:, 3], X[:, 4]
    lc_, ls_ = limits(code)
    d = disp(asimg(x), code)[0, :, :, 0].T
    Y = (d * Yd).sum(1)
    cream = (rn < 1.1) & (q > lc_ - .12) & (Y > .35)
    skin = (rn > 1.22) & (rn < 1.7) & (q > ls_ - .05) & (Y > .2)
    med = lambda v, m: v[m].median(0).values
    c0 = med(d, cream) if cream.sum() > 300 else None
    s0 = med(d, skin) if skin.sum() > 300 else None
    L1, L50 = Y.quantile(.01).item(), Y.median().item()
    rb_c = (c0[0] / c0[2]).item() if c0 is not None else {'E': 1.06, 'G': 1.27, 'H': 1.24}[code[0]]
    w = float(np.clip((o['cream'] / rb_c), 1.0, 1.15))
    sk = (s0 @ Yd).item() if s0 is not None else L50
    tgt = min(.5 * o['skin'] + .5 * sk * o['gain'] ** 1.6, sk * 1.16)
    gam = np.log(max(tgt, sk * 1.0)) / np.log(sk)
    black = min(L1, max(o['black'], L1 - .07))
    # the look
    t = d.clamp(1e-4, 1)
    y = (t * Yd).sum(1, keepdim=True).clamp(1e-4, .9999)
    y1 = y ** gam
    y1 = y1 + (black - L1 ** gam) * ((1 - y1).clamp(0, 1) / (1 - L1)) ** 4
    t = t * (y1 / y)
    hs = torch.tensor([w ** .5, 1.0, w ** -.5], device=DEV)
    ss = torch.tensor([(w * o['sh']) ** .5, 1.0, (w * o['sh']) ** -.5], device=DEV)
    m = ((y1 - .2) / .35).clamp(0, 1)
    hl = ((y1 - .8) / .2).clamp(0, 1) * .4                          # highlights keep more of their white
    t = t * (ss * (1 - m) + hs * m) * (1 - hl) + t * hl
    y2 = (t * Yd).sum(1, keepdim=True)
    t = t * (y1 / y2)
    y2 = (t * Yd).sum(1, keepdim=True)
    t = y2 + (t - y2) * o['sat']
    t = torch.where(t > .88, .88 + .12 * torch.tanh((t - .88) / .12 * .9), t).clamp(0, 1)
    # Levels values
    v = torch.tensor([0.] * 12 + [.1, .05, .05], device=DEV, requires_grad=True)
    def par(v):
        return dict(g=1 + v[12] + v[0:3], ib=(v[13] + v[3:6] * .5).clamp(0, .2), ow=1 + v[6:9] * .5, ob=v[9:12].clamp(0, .1), sat=1 + v[14])
    opt = torch.optim.Adam([v], lr=.01)
    idx = torch.randperm(len(x), device=DEV)
    W_ = torch.ones(len(x), 1, device=DEV) + 2 * skin[:, None].float() + 10 * ((.42 - y1) / .15).clamp(0, 1)
    for i in range(700):
        j = idx[(i * 6000) % max(1, len(x) - 6000):][:6000]
        r = disp(asimg(apply(x[j], par(v)).clamp(0, 1)), code)[0, :, :, 0].T
        loss = (TF.smooth_l1_loss(r, t[j], beta=.02, reduction='none') * W_[j]).mean() + .02 * (v[0:12] ** 2).sum()
        opt.zero_grad(); loss.backward(); opt.step()
        if i == 450:
            for gr in opt.param_groups:
                gr['lr'] = .002
    with torch.no_grad():
        p = par(v)
        r = disp(asimg(apply(x, p).clamp(0, 1)), code)[0, :, :, 0].T
        yr = (r * Yd).sum(1)
        f = lambda u: (u * 255).round().int().tolist()
        print(code, 'fit err %.4f' % (r - t).abs().mean().item(), '| L1/50/99 %.2f %.2f %.2f -> %.2f %.2f %.2f' % (L1, L50, Y.quantile(.99), yr.quantile(.01), yr.median(), yr.quantile(.99)),
              '| cream', f(c0) if c0 is not None else '-', '->', f(med(r, cream)) if c0 is not None else '-', '| skin', f(s0) if s0 is not None else '-', '->', f(med(r, skin)) if s0 is not None else '-',
              '| g', [round(a, 3) for a in p['g'].tolist()], 'ob', [round(a, 3) for a in p['ob'].tolist()], 'ow', [round(a, 3) for a in p['ow'].tolist()], 'ib', [round(a, 3) for a in p['ib'].tolist()], 'sat %.3f' % p['sat'], flush=True)
        return {k: [round(a, 5) for a in u.tolist()] if u.dim() else round(u.item(), 5) for k, u in p.items()}


if __name__ == '__main__':
    J = json.load(open(JS, encoding='utf-8')) if os.path.exists(JS) else {}
    for code in (sys.argv[1:] or sorted(SHOTS)):
        J[code] = fit(code)
        json.dump(J, open(JS, 'w', encoding='utf-8'), indent=1)
