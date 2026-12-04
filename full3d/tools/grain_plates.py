# Background grain measured on the performers (tools/grain_measure.py), made again for the set.
#   python -X utf8 tools/grain_plates.py [loops] [mattes]
# AF/BG_3D/grain/GRAIN_E_v2.mov, GRAIN_GH_v2.mov : 48 independent frames, 127/255 (neutral of Linear Light in After Effects at 16 bpc) + 2 px grain with the measured spectrum and the measured correlation of R, G and B.
# AF/BG_3D/grain/GM_<shot>.png                    : 16 bit, how strong the grain is at the brightness of the plate (measured curve); GMF_ = for the pieces in front.
# In After Effects: Linear Light over the set, luma matte GM. Opacity 50 % = the measured strength, 100 % = twice.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lc import *
from scipy.optimize import least_squares
OUT = os.path.join(ROOT, 'AF', 'BG_3D', 'grain'); os.makedirs(OUT, exist_ok=True)
SMAX, NF = .005, 48
GAIN = 1.15        # checked in the comp: set grain / performer grain in the same display brightness was .87 at 1.0
#        LogC brightness -> sigma of green (x1000), median of flat still blocks inside the matte
CURVE = {'E': ([.17, .23, .29, .35, .41, .47, .53, .59, .65, .71, .80], [5.0, 4.6, 3.96, 3.27, 2.55, 2.40, 1.93, 1.36, 1.06, .94, .88]),
         'GH': ([.17, .23, .29, .35, .41, .47, .53, .59, .65, .71, .80], [5.0, 4.6, 3.96, 3.20, 2.62, 2.49, 2.35, 1.75, 1.45, 1.25, 1.1])}
# the encoder of the loop takes about 5 % of the strength and adds a little correlation: compensated here (checked on the encoded file)
#        sigma R, G, B relative to green; correlation RG, GB, RB; autocorrelation lag 1 and 2 of R, G, B
LOOK = {'E': ((1.02, 1, 1.05), (.81, .72, .67), ((.47, -.02), (.44, -.05), (.51, .04))),
        'GH': ((.96, 1, 1.32), (.71, .52, .53), ((.48, -.01), (.50, -.02), (.62, .16)))}


def taps(l1, l2):
    def k(v):
        return np.array([v[2], v[1], v[0], 1, v[0], v[1], v[2]])
    def f(v):
        a = np.correlate(k(v), k(v), 'full'); a = a / a[6]
        return [a[7] - l1, a[8] - l2, .3 * a[9]]
    v = k(least_squares(f, [.3, 0, 0]).x)
    return torch.tensor(v / np.sqrt((v ** 2).sum()), dtype=torch.float32, device=DEV)


def loop(g):
    sc, (rg, gb, rb), ac = LOOK[g]
    K = [taps(*a) for a in ac]
    ov = lambda a, b: float((K[a] * K[b]).sum()) ** 2
    C = np.array([[1, rg / ov(0, 1), rb / ov(0, 2)], [rg / ov(0, 1), 1, gb / ov(1, 2)], [rb / ov(0, 2), gb / ov(1, 2), 1]])
    L = torch.tensor(np.linalg.cholesky(C), dtype=torch.float32, device=DEV)
    gen = torch.Generator(device=DEV); gen.manual_seed({'E': 11, 'GH': 29}[g])
    for _ in range(NF):
        z = torch.randn(3, H + 6, W + 6, device=DEV, generator=gen)
        z = torch.einsum('ij,jhw->ihw', L, z)
        out = []
        for c in range(3):
            y = TF.conv2d(z[c][None, None], K[c].view(1, 1, 1, 7)); y = TF.conv2d(y, K[c].view(1, 1, 7, 1))
            out.append(y[0, 0] * sc[c])
        yield torch.stack(out)


if 'mattes' not in sys.argv[1:]:
    for g in LOOK:
        C709 = ['-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709']
        p = os.path.join(OUT, 'GRAIN_%s_v2.mov' % g)
        w = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-s', '%dx%d' % (W, H), '-r', '24000/1001'] + C709 + ['-i', '-', '-c:v', 'prores_ks', '-profile:v', '4444xq', '-pix_fmt', 'yuv444p12le',
                              '-qscale:v', '1', '-bits_per_mb', '8000', '-vendor', 'apl0'] + C709 + ['-movflags', '+write_colr', p], stdin=subprocess.PIPE, bufsize=W * H * 6)
        st = []
        for z in loop(g):
            w.stdin.write(((127 / 255 + z * SMAX * 1.055).permute(1, 2, 0) * 65535 + .5).clamp(0, 65535).cpu().numpy().astype(np.uint16).tobytes())
        w.stdin.close(); w.wait()
        x = [v[0] - 127 / 255 for _, v in frames(p, False, {3, 4})]
        a = x[0]; s = a.std((1, 2)); c = np.corrcoef(a[:, ::3, ::3].reshape(3, -1).cpu().numpy())
        print(g, 'sigma x1000', (s * 1000).cpu().numpy().round(3), 'mean', a.mean((1, 2)).cpu().numpy().round(6), 'corr', c[0, 1].round(2), c[1, 2].round(2), c[0, 2].round(2),
              'lag1', [(a[i, :, 1:] * a[i, :, :-1]).mean().item() / s[i].item() ** 2 for i in range(3)], 'next frame', (x[0] * x[1]).mean().item() / s.mean().item() ** 2, os.path.getsize(p) >> 20, 'MB', flush=True)
if 'loops' not in sys.argv[1:]:
    Yw = torch.tensor([.2126, .7152, .0722], device=DEV).view(1, 3, 1, 1)
    def sig(code, rgb):
        y = blur((tologc(rgb, code) * Yw).sum(1, keepdim=True), 1.2)[0, 0].cpu().numpy()
        xs, ys = CURVE['E' if code[0] == 'E' else 'GH']
        return np.interp(y, xs, np.array(ys) * GAIN / 1000 / SMAX)
    def wr(p, m):
        cv2.imencode('.png', (np.clip(m, 0, 1) * 65535 + .5).astype(np.uint16))[1].tofile(p)
    for code in sorted(SHOTS):
        m = sig(code, plate(code)); wr(os.path.join(OUT, 'GM_%s.png' % code), m)
        part, A, C = SHOTS[code]['bg'].replace('BG_', ''), None, None
        for k in ('FG_', 'DOFFR_'):
            p = os.path.join(ROOT, 'AF', 'BG_3D', k + part + '.png')
            if os.path.exists(p):
                im = torch.from_numpy(rd(p)[..., [2, 1, 0, 3]].astype(np.float32) / 65535).permute(2, 0, 1)[None].to(DEV)
                a = im[:, 3:]
                A, C = (a, im[:, :3]) if A is None else (a + A * (1 - a), im[:, :3] * a + C * (1 - a))
        if A is not None:
            wr(os.path.join(OUT, 'GMF_%s.png' % code), sig(code, C) * A[0, 0].cpu().numpy())
        print(code, 'sigma x1000 in the plate: %.2f .. %.2f' % tuple(np.percentile(m, [5, 95]) * SMAX * 1000), 'front' if A is not None else '', flush=True)
