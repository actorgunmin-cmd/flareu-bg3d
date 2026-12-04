# Cleans the outline of the keyed performers for the new set plates and writes a second key next to the original one.
#   python -X utf8 -I tools/key_fix.py <project_dir> [shot ...] [--frames 12,13 --dbg <dir>]
# Why the outline picked up the background (measured on the fast frames):
#  1. the comp blends in LogC. Half-transparent motion blur mixes far too much of the background in (a = .5 acts like about .25 for a pale costume
#     over a saturated flower). Here the weight of a scene-linear mix is computed (luminance) and baked into the alpha.
#  2. the fill still carries green from the screen inside motion blur -> held to the green balance of the nearest solid part of the same person.
#  0. the keyer wrote its fill at a low data rate and lost 10-25 % of the fine detail and grain of the plate -> inside solid parts the camera original is used.
#  3. matte white point: solid parts sit at .93-.98 and let the background through -> closed; the faint tail below .02 is cut.
# Output: AF/CorridorKey2_KEY_FINAL/<same name>_FIX.mov  (ProRes 4444, straight alpha, same frames). The original key is not touched.
# After Effects locks these files and caches their index by path: a new run needs a folder name AE has never seen (change it here and KD in ae_layers.jsx).
import sys, os, json, glob, subprocess
import numpy as np, cv2

FF = os.environ.get("FFMPEG", "ffmpeg")      # ffmpeg (set FFMPEG when it is not on PATH)
args = sys.argv[1:]
dbg = frames = None
if '--dbg' in args:
    i = args.index('--dbg'); dbg = args[i + 1]; del args[i:i + 2]
if '--frames' in args:
    i = args.index('--frames'); frames = [int(v) for v in args[i + 1].split(',')]; del args[i:i + 2]
root, sel = args[0], args[1:]
W, H = 3840, 2160
USE_T = False
try:
    import torch
    USE_T = torch.cuda.is_available() and not os.environ.get('KF_CPU')
except Exception:
    pass
import torch
import torch.nn.functional as TF
DEV = 'cuda' if USE_T else 'cpu'
LUT = os.path.join(root, 'handoff', 'flareu-lut-logc', 'lut', 'by_shot')
SHOTS = json.load(open(os.path.join(root, 'project.json'), encoding='utf-8'))['shots']
rd = lambda p: cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)


def cube(p):
    n, rows = 0, []
    for l in open(p, encoding='utf-8', errors='ignore'):
        s = l.split()
        if not s:
            continue
        if s[0] == 'LUT_3D_SIZE':
            n = int(s[1])
        elif s[0][0].isdigit() or s[0][0] in '-.':
            rows.append([float(v) for v in s[:3]])
    return torch.tensor(np.array(rows, np.float32).reshape(n, n, n, 3)).permute(3, 0, 1, 2)[None]      # C,B,G,R


def lut(c, x):      # x: 1,3,H,W in 0-1
    g = x.permute(0, 2, 3, 1)[:, None] * 2 - 1
    return TF.grid_sample(c.to(x.device), g, mode='bilinear', padding_mode='border', align_corners=True)[:, :, 0]


def tolin(x):       # ARRI LogC3 EI 800
    return (torch.pow(10.0, (x - .385537) / .2471896) - .052272) / 5.555556


def tolog(x):
    return .2471896 * torch.log10((5.555556 * x + .052272).clamp_min(1e-5)) + .385537


def gk(s):
    r = int(3 * s + .5)
    k = torch.exp(-.5 * (torch.arange(-r, r + 1, dtype=torch.float32, device=DEV) / s) ** 2)
    return k / k.sum(), r


def blur(x, s):
    d = 1
    while s / d > 7:
        d *= 2
    y = TF.avg_pool2d(x, d) if d > 1 else x
    k, r = gk(s / d)
    c = y.shape[1]
    y = TF.conv2d(TF.pad(y, (r, r, 0, 0), mode='replicate'), k.view(1, 1, 1, -1).expand(c, 1, 1, -1), groups=c)
    y = TF.conv2d(TF.pad(y, (0, 0, r, r), mode='replicate'), k.view(1, 1, -1, 1).expand(c, 1, -1, 1), groups=c)
    return TF.interpolate(y, size=x.shape[2:], mode='bilinear', align_corners=False) if d > 1 else y


def erode(x, r):
    while r > 0:
        q = min(r, 7)
        x = -TF.max_pool2d(-x, 2 * q + 1, 1, q)
        r -= q
    return x


def plate(code):
    b = SHOTS[code]['bg']
    d = os.path.join(root, 'AF', 'BG_3D')
    p = os.path.join(d, b.replace('BG_', 'DOF_') + '.png')
    p = p if os.path.exists(p) else os.path.join(d, b + '.png')
    im = rd(p)[..., :3][..., ::-1].astype(np.float32) / 65535
    x = torch.from_numpy(im.copy()).permute(2, 0, 1)[None].to(DEV)
    return lut(cube(os.path.join(LUT, code + '_AI_Rec709_to_LogC.cube')), x), os.path.basename(p)


_oj = os.path.join(root, 'AF', 'BG_3D', 'shadow', 'offsets.json')
OFF = json.load(open(_oj)) if os.path.exists(_oj) else {}


def process(K, B, sh, code, extra=None):
    """K: 1,4,H,W key (LogC straight + alpha), B: plate in LogC, sh: 1,1,H,W shadow matte or None -> fixed key"""
    F, a = K[:, :3], K[:, 3:]
    Bl = tolin(B)
    if sh is not None:
        B = B + sh * torch.tensor(OFF.get(code, (0, 0, 0)), device=DEV, dtype=torch.float32).view(1, 3, 1, 1)      # same as the shadow layer in the comp
        Bl = tolin(B)
    # 3. matte levels, closed inside
    a = ((a - .018) / (.955 - .018)).clamp(0, 1)
    hole = erode(-erode(-(a > .93).float(), 14), 14)      # small holes inside solid parts only
    a = torch.maximum(a, blur(erode(hole, 3), 2) * (a > .3).float() * ((a - .3) / .4).clamp(0, 1))
    a = 1 - (1 - a).pow(1.2)        # half-transparent motion blur a little denser (the keyer lets too much of the plate through it)
    # 2. green of the fill
    Fl = tolin(F).clamp_min(1e-4)
    avg = (Fl[:, :1] + Fl[:, 2:]) * .5
    ratio = (Fl[:, 1:2] / avg).clamp(.3, 3)
    solid = erode((a > .985).float() * (1 if extra is None else (extra < .05).float()), 5)
    num = den = 0
    for s, w in ((10, 1.0), (30, .05), (90, .002)):
        num = num + w * blur(solid * ratio, s)
        den = den + w * blur(solid, s)
    ref = torch.where(den > 1e-6, num / den.clamp_min(1e-6), torch.ones_like(den))
    conf = (den / 1e-4).clamp(0, 1)
    lim = (ref * 1.02) * conf + 1.0 * (1 - conf)
    lim = lim.clamp(.86, 1.6)
    dark = ((.07 - avg) / .05).clamp(0, 1)                # hair: black has no green of its own
    lim = lim * (1 - dark) + lim.clamp(max=1.0) * dark
    band = 1 - blur(solid, 3)                            # (cloth that was added back in front of the green block carries the bounce of the block as well)
    tgt = torch.minimum(ratio, lim)
    r2 = ratio + (tgt - ratio) * band.clamp(0, 1)
    G = r2 * avg
    lum0 = (Fl * torch.tensor([.2126, .7152, .0722], device=DEV).view(1, 3, 1, 1)).sum(1, keepdim=True)
    Fn = torch.cat([Fl[:, :1], G, Fl[:, 2:]], 1)
    lum1 = (Fn * torch.tensor([.2126, .7152, .0722], device=DEV).view(1, 3, 1, 1)).sum(1, keepdim=True)
    Fn = Fn * (lum0 / lum1.clamp_min(1e-5)).clamp(1, 1.6) ** .7
    # 1. weight of the linear-light mix, as ONE alpha for all three channels (a mix per channel tints the edge where the plate is brighter in one
    #    channel only, e.g. blue sky behind hair or a pale hat). Only ever raised: a dark edge on a bright plate keeps the LogC weight, which already
    #    leaves less of the background. The colour stays the cleaned performer colour, so nothing of the plate is written into the key.
    Yv = torch.tensor([.2126, .7152, .0722], device=DEV).view(1, 3, 1, 1)
    YF, YB = (Fn * Yv).sum(1, keepdim=True).clamp_min(1e-4), (Bl * Yv).sum(1, keepdim=True).clamp_min(1e-4)
    Fg = tolog(Fn)
    lF, lB = tolog(YF), tolog(YB)
    d = lF - lB
    a2 = (tolog(a * YF + (1 - a) * YB) - lB) / torch.where(d.abs() < .02, torch.full_like(d, .02), d)
    a2 = torch.where(d > .02, a2, a)
    a2 = torch.minimum(torch.maximum(a2, a), 1 - (1 - a) * .25).clamp(0, 1)
    a2 = torch.where(a <= 0, torch.zeros_like(a), torch.where(a >= .999, torch.ones_like(a), a2))
    F2 = Fg
    return torch.cat([F2.clamp(0, 1), a2], 1), a


def main():
    for code in (sel or sorted(SHOTS)):
        src = glob.glob(os.path.join(root, 'AF', 'CorridorKey2_KEY', 'FlareU_A-%s*_KEY.mov' % code))[0]
        B, pn = plate(code)
        sd = os.path.join(root, 'AF', 'BG_3D', 'shadow', code)
        dst = os.path.join(root, 'AF', 'CorridorKey2_KEY_FINAL', os.path.basename(src).replace('_KEY.mov', '_KEY_FIX.mov'))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        rdp = subprocess.Popen([FF, '-v', 'error', '-i', src, '-f', 'rawvideo', '-pix_fmt', 'rgba64le', '-'], stdout=subprocess.PIPE, bufsize=W * H * 8)
        wr = None
        if not dbg:
            wr = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba64le', '-s', '%dx%d' % (W, H), '-r', '24000/1001', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-i', '-',
                                   '-c:v', 'prores_ks', '-profile:v', '4444xq', '-pix_fmt', 'yuva444p12le', '-alpha_bits', '16', '-qscale:v', '1', '-bits_per_mb', '8000', '-vendor', 'apl0', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-movflags', '+write_colr', dst], stdin=subprocess.PIPE, bufsize=W * H * 8)
        pd, sr = os.path.join(root, 'gen', 'matte_patch', code), None
        if True:
            so = glob.glob(os.path.join(root, 'AF', '원본', 'FlareU_A-%s*.mov' % code))[0]
            sr = subprocess.Popen([FF, '-v', 'error', '-i', so, '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-'], stdout=subprocess.PIPE, bufsize=W * H * 6)
        n = 0
        with torch.no_grad():
            while True:
                buf = rdp.stdout.read(W * H * 8)
                if len(buf) < W * H * 8:
                    break
                sbuf = sr.stdout.read(W * H * 6) if sr else None
                if frames is None or n in frames:
                    K = torch.from_numpy(np.frombuffer(buf, np.uint16).reshape(H, W, 4).astype(np.float32) / 65535).to(DEV).permute(2, 0, 1)[None]
                    wp = None
                    S_ = torch.from_numpy(np.frombuffer(sbuf, np.uint16).reshape(H, W, 3).astype(np.float32) / 65535).to(DEV).permute(2, 0, 1)[None]
                    ws = blur(erode((K[:, 3:] > .985).float(), 4), 1.5)
                    K = torch.cat([K[:, :3] * (1 - ws) + S_ * ws, K[:, 3:]], 1)
                    pp = os.path.join(pd, 'p_%04d.png' % n)
                    if sr and os.path.exists(pp):           # cloth the keyer lost in front of the green block (tools/matte_patch.py)
                        P = torch.from_numpy(rd(pp).astype(np.float32) / 255).to(DEV)[None, None]
                        wp = ((P - K[:, 3:]) / P.clamp_min(1e-3)).clamp(0, 1) * (P > 0).float()
                        wp = torch.maximum(wp, (K[:, 3:] < .05).float() * (blur((P > .02).float(), 2) > .02).float())
                        K = torch.cat([K[:, :3] * (1 - wp) + S_ * wp, torch.maximum(K[:, 3:], P)], 1)
                    sp = os.path.join(sd, 'SH_%s_%04d.png' % (code, n + 1))
                    sh = None
                    if os.path.exists(sp):
                        sh = torch.from_numpy(rd(sp).astype(np.float32) / 255)[None, None].to(DEV)
                        sh = TF.interpolate(sh, size=(H, W), mode='bilinear', align_corners=False)
                    O, _ = process(K, B, sh, code, wp)
                    out = (O[0].permute(1, 2, 0) * 65535 + .5).clamp(0, 65535).cpu().numpy().astype(np.uint16)
                    if dbg:
                        np.save(os.path.join(dbg, 'kf_%s_%04d.npy' % (code, n)), out)
                    else:
                        wr.stdin.write(out.tobytes())
                n += 1
        rdp.stdout.close(); rdp.wait()
        if wr:
            wr.stdin.close(); wr.wait()
        print(code, n, 'frames', pn, '->', os.path.basename(dst), flush=True)


main()
