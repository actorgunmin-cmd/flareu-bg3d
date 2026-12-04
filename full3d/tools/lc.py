# Shared helpers: frames of the plates, the display transform of the comp (Lumetri ALEXA LUT -> Levels shot match) and the LogC curves.
import os, glob, json, subprocess, csv
import numpy as np, cv2, torch
import torch.nn.functional as TF
FF = os.environ.get("FFMPEG", "ffmpeg")      # ffmpeg (set FFMPEG when it is not on PATH)
FWD = os.environ.get("ALEXA_LUT", r"C:\Program Files\Adobe\Adobe After Effects 2027\Support Files\Lumetri\LUTs\Technical\ALEXA_Default_LogC2Rec709.cube")
W, H = 3840, 2160
DEV = 'cuda' if torch.cuda.is_available() else 'cpu'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = json.load(open(os.path.join(ROOT, 'project.json'), encoding='utf-8'))['shots']
GAM = {r['shot']: [float(r['red']), float(r['green']), float(r['blue'])] for r in csv.DictReader(open(os.environ.get('FLAREU_GAMMA', os.path.join(ROOT, 'handoff', 'flareu-lut-logc', 'lut', 'flareu-shot-gamma.csv')), encoding='utf-8-sig'))}
rd = lambda p: cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)
src = lambda c: glob.glob(os.path.join(ROOT, 'AF', '원본', 'FlareU_A-%s*.mov' % c))[0]
key = lambda c: glob.glob(os.path.join(ROOT, 'AF', 'CorridorKey2_KEY', 'FlareU_A-%s*_KEY.mov' % c))[0]
# cleaned key; E04 E06 E07 have a second pass (tools/key_holdfill.py: performer filled in behind the real paper flower) in KEY_FINAL2
fix = lambda c: (glob.glob(os.path.join(ROOT, 'AF', 'CorridorKey2_KEY_FINAL2', 'FlareU_A-%s*_KEY_FIX.mov' % c)) or glob.glob(os.path.join(ROOT, 'AF', 'CorridorKey2_KEY_FINAL', 'FlareU_A-%s*_KEY_FIX.mov' % c)))[0]


def frames(path, alpha, want=None):
    """yields (index, 1,C,H,W float tensor 0-1 on DEV)"""
    c = 4 if alpha else 3
    p = subprocess.Popen([FF, '-v', 'error', '-i', path, '-f', 'rawvideo', '-pix_fmt', 'rgba64le' if alpha else 'rgb48le', '-'], stdout=subprocess.PIPE, bufsize=W * H * c * 2, stderr=subprocess.DEVNULL)
    n, last = 0, max(want) if want else 1 << 30
    while n <= last:
        b = p.stdout.read(W * H * c * 2)
        if len(b) < W * H * c * 2:
            break
        if want is None or n in want:
            yield n, torch.from_numpy(np.frombuffer(b, np.uint16).astype(np.float32).reshape(H, W, c)).to(DEV).permute(2, 0, 1)[None] / 65535
        n += 1
    p.kill(); p.stdout.close(); p.wait()


def frame(path, alpha, n):
    """one frame (all plates are intra-only, so seeking is exact)"""
    c = 4 if alpha else 3
    t = max(0, (n - .5) * 1001 / 24000)
    b = subprocess.run([FF, '-v', 'error', '-ss', '%.6f' % t, '-i', path, '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgba64le' if alpha else 'rgb48le', '-'], capture_output=True).stdout
    return torch.from_numpy(np.frombuffer(b, np.uint16).astype(np.float32).reshape(H, W, c)).to(DEV).permute(2, 0, 1)[None] / 65535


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
    return torch.tensor(np.array(rows, np.float32).reshape(n, n, n, 3)).permute(3, 0, 1, 2)[None].to(DEV)


def lut(c, x):
    g = x.clamp(0, 1).permute(0, 2, 3, 1)[:, None] * 2 - 1
    return TF.grid_sample(c, g, mode='bilinear', padding_mode='border', align_corners=True)[:, :, 0]


_F = {}


def disp(x, code):
    """LogC -> what the comp shows (Rec.709 + shot match)"""
    if 'f' not in _F:
        _F['f'] = cube(FWD)
    g = torch.tensor(GAM[code], device=DEV).view(1, 3, 1, 1)
    return lut(_F['f'], x).clamp(0, 1).pow(1 / g)


def tologc(x, code):
    """display -> LogC (the LUT of the shot, as used for the set plates)"""
    k = 'i' + code
    if k not in _F:
        _F[k] = cube(os.path.join(ROOT, 'handoff', 'flareu-lut-logc', 'lut', 'by_shot', code + '_AI_Rec709_to_LogC.cube'))
    return lut(_F[k], x)


def plate(code, kind='DOF_'):
    b = SHOTS[code]['bg']
    im = rd(os.path.join(ROOT, 'AF', 'BG_3D', b.replace('BG_', kind) + '.png'))[..., :3][..., ::-1].astype(np.float32) / 65535
    return torch.from_numpy(im.copy()).permute(2, 0, 1)[None].to(DEV)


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
        q = min(r, 7); x = -TF.max_pool2d(-x, 2 * q + 1, 1, q); r -= q
    return x


def dilate(x, r):
    return -erode(-x, r)


def tolin(x):
    return (torch.pow(10.0, (x - .385537) / .2471896) - .052272) / 5.555556


def tolog(x):
    return .2471896 * torch.log10((5.555556 * x + .052272).clamp_min(1e-5)) + .385537


def save(p, x, q=94):
    """1,3,H,W or H,W,3 0-1 -> jpg/png"""
    if torch.is_tensor(x):
        x = x[0].permute(1, 2, 0).cpu().numpy()
    im = (np.clip(x, 0, 1) * 255 + .5).astype(np.uint8)[..., ::-1]
    ext = os.path.splitext(p)[1]
    cv2.imencode(ext, im, [cv2.IMWRITE_JPEG_QUALITY, q] if ext == '.jpg' else [])[1].tofile(p)
