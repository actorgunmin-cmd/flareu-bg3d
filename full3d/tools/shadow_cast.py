# Shadows the performers throw on the set, along the set's own key light: for every set pixel (depth map -> 3D point) a ray towards the light is
# traced through the performer's keyed silhouette, standing as a card at the performer's distance. Penumbra grows with the distance.
#   python -X utf8 -I tools/shadow_cast.py <project> [shot ...]   -> gen/shadow_cast/<shot>/c_####.png (960x540, white = shadow) and gen/shadow_cast/<shot>_a/ (alpha)
import sys, os, json, glob, subprocess, math
import numpy as np, cv2
root = sys.argv[1]
FF = os.environ.get("FFMPEG", "ffmpeg")      # ffmpeg (set FFMPEG when it is not on PATH)
W, H = 960, 540
E_L, G_L, H_L = (.7953, -.3787, .4734), (.865, .3148, .3907), (.824, -.273, .4964)


def R(az, p):           # camera axes (right, up, forward) from azimuth / pitch in degrees
    a, p = math.radians(az), math.radians(p)
    f = np.array([math.cos(a) * math.cos(p), math.sin(a) * math.cos(p), math.sin(p)])
    r = np.array([math.sin(a), -math.cos(a), 0.0])
    return r, np.cross(r, f), f


def M3(m):              # from a Blender camera matrix (rows)
    m = np.array(m)
    return m[:, 0], m[:, 1], -m[:, 2]


E04 = dict(pos=(0, 0, 1.81), ax=M3([[1, 0, 0], [0, .042748, -.999086], [0, .999086, .042748]]), f=1857.8 * 3840 / 1672)
E01 = dict(pos=(-4.37983, 3.46595, .64837), ax=M3([[.965892, -.022503, -.257965], [-.258945, -.083938, -.962238], [0, .996217, -.086902]]), f=51.470550537 / 36 * 3840)
E02 = dict(pos=(-3.31757, 6.98356, 1.04372), ax=M3([[.967562, -.024322, -.25146], [-.252634, -.093153, -.963067], [0, .995355, -.096276]]), f=51.084049 / 36 * 3840)
E05 = dict(pos=(1.40257, 2.85962, 1.3), ax=M3([[.994522, -.018869, -.102811], [-.104528, -.17953, -.978183], [0, .983571, -.180519]]), f=2923)
E09 = dict(pos=(1.40257, 2.85962, 1.3), ax=M3([[1, 0, 0], [0, -.180519, -.983571], [0, .983571, -.180519]]), f=2923)
E10 = dict(pos=(1.46141, 5.441, 1.62), ax=M3([[.961262, -.165883, .220134], [.275637, .578502, -.767698], [0, .798636, .601815]]), f=7200)
G08 = dict(pos=(0, 0, 1.12923), ax=M3([[1, 0, 0], [0, -.035941, -.999354], [0, .999354, -.035941]]), f=2923.2)
H01 = dict(pos=(0, 0, 1.1047), ax=M3([[1, 0, 0], [0, -.047818, -.998856], [0, .998856, -.047818]]), f=2827.3)
#       camera, light, lit map, focus of the depth map, distance ('floor' = from the feet), lit white, block mask that keeps the measured shadow
CFG = {'E01': (E01, E_L, 'E01', 6.7, 6.7, .22, None), 'E02': (E02, E_L, 'E02', 3.4, 3.4, .22, 'E02'), 'E03': (E01, E_L, 'E01', 6.7, 'floor', .22, 'E01'),
       'E04': (E04, E_L, 'E04', 7.4, 'floor', .22, None), 'E06': (E04, E_L, 'E04', 7.4, 'floor', .22, None), 'E07': (E04, E_L, 'E04', 7.4, 'floor', .22, None), 'E08': (E04, E_L, 'E04', 7.4, 'floor', .22, None),
       'E05': (E05, E_L, 'E05', 4.0, 3.80, .20, None), 'E09': (E09, E_L, 'E09', 4.2, 3.82, .20, None), 'E12': (E09, E_L, 'E09', 4.2, 3.82, .20, None), 'E10': (E10, E_L, 'E10', .85, 'face', .22, None),
       'G01': (G08, G_L, 'G08', 4.5, 4.45, .14, 'G08'), 'G05': (G08, G_L, 'G08', 4.5, 4.45, .14, 'G08'), 'G08': (G08, G_L, 'G08', 4.5, 4.45, .14, 'G08'), 'H01': (H01, H_L, 'H01', 4.5, 4.45, .2, 'H01')}
SOFT = dict(E=1.5, G=1.1, H=1.8)        # half angle of the penumbra, degrees
SH = json.load(open(os.path.join(root, 'project.json'), encoding='utf-8'))['shots']
rd = lambda p: cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)


def wr(p, im):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    cv2.imencode('.png', im)[1].tofile(p)


def alphas(code):
    src = glob.glob(os.path.join(root, 'AF', 'CorridorKey2_KEY', 'FlareU_A-%s*_KEY.mov' % code))[0]
    raw = subprocess.run([FF, '-v', 'error', '-i', src, '-vf', 'extractplanes=a,scale=%d:%d:flags=area' % (W, H), '-pix_fmt', 'gray16le', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE).stdout
    a = np.frombuffer(raw, np.uint16).reshape(-1, H, W).astype(np.float32) / 65535
    return np.clip((a - .02) / .93, 0, 1)


for code in (sys.argv[2:] or list(CFG)):
    cam, L, litn, zf, dist, lw, blk = CFG[code]
    L = np.array(L) / np.linalg.norm(L)
    r, u, f = cam['ax']
    pos = np.array(cam['pos'], float)
    k = cam['f'] / 4.0
    z16 = rd(os.path.join(root, 'gen', 'g3d', 'v5', SH[code]['bg'].replace('BG_', 'Z_') + '.png'))
    z16 = z16 if z16.ndim == 2 else z16[..., 0]
    z16 = cv2.resize(z16, (W, H), interpolation=cv2.INTER_NEAREST).astype(np.float64) / 65535
    z = .5 * zf / np.maximum(1 - z16, 1e-4)
    xx, yy = np.meshgrid((np.arange(W) + .5 - W / 2) / k, (H / 2 - np.arange(H) - .5) / k)
    P = pos + z[..., None] * (f + xx[..., None] * r + yy[..., None] * u)
    lit = rd(os.path.join(root, 'gen', 'shadow', 'lit_%s.png' % litn))
    lit = lit if lit.ndim == 2 else lit[..., 0]
    lit = np.clip(cv2.resize(lit, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32) / 65535 / lw, 0, 1)
    keep = np.ones((H, W), np.float32)
    if blk:
        m = rd(os.path.join(root, 'gen', 'shadow', 'mask_%s_block.png' % blk))[..., 3].astype(np.float32) / 255
        keep = 1 - cv2.resize(m, (W, H), interpolation=cv2.INTER_AREA)
    A = alphas(code)
    n = len(A)
    feet = []
    for a in A:
        rows = np.where((a > .5).sum(1) > 3)[0]
        feet.append(float(rows.max()) if len(rows) else np.nan)
    feet = np.array(feet)
    fh = np.array([f[0], f[1], 0.0])
    fh /= np.linalg.norm(fh)
    wr_n, peak = 0, 0.0
    D_hist = []
    for i in range(n):
        a = A[i]
        if a.max() < .3:
            c = np.zeros((H, W), np.float32)
        else:
            if dist == 'floor':
                lo = np.nanmax(feet[max(0, i - 4):i + 5]) if np.isfinite(feet[max(0, i - 4):i + 5]).any() else 400
                d_ = f + ((H / 2 - lo - .5) / k) * u
                D = pos[2] / max(1e-3, -d_[2]) * float(d_.dot(fh)) if d_[2] < -1e-3 else 8.0
                if code == 'E03':
                    D = min(D, 6.7)
                D = float(np.clip(D, 2.5, 11.0))
                D_hist.append(D)
                D = float(np.mean(D_hist[-5:]))
            else:
                D = dist
            if dist == 'face':
                nrm, p0 = f, pos + f * .95
            else:
                nrm, p0 = fh, pos + fh * D
            den = float(L.dot(nrm))
            t = ((p0 - P) @ nrm) / den
            Q = P + t[..., None] * L - pos
            zc = Q @ f
            ok = (t > .02) & (zc > .05)
            zc = np.where(ok, zc, 1)
            mx = np.where(ok, (Q @ r) / zc * k + W / 2 - .5, -1e4).astype(np.float32)
            my = np.where(ok, H / 2 - .5 - (Q @ u) / zc * k, -1e4).astype(np.float32)
            sg = np.clip(t * math.tan(math.radians(SOFT[code[0]])) * k / zc, .6, 60)
            sg = np.where(ok, sg, .6)
            # the body goes on below the frame: repeat the last row
            pad = 200
            ap = np.pad(a, ((pad, pad), (pad, pad)))
            ap[pad + H:, :] = ap[pad + H - 1, :]
            lv = [0.0, 1.5, 3.0, 6.0, 12.0, 24.0, 48.0]
            c = np.zeros((H, W), np.float32)
            st = []
            for s in lv:
                b = cv2.GaussianBlur(ap, (0, 0), s) if s else ap
                st.append(cv2.remap(b, mx + pad, my + pad, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0))
            sgf = np.interp(sg, lv, np.arange(len(lv)))
            j = np.clip(np.floor(sgf).astype(int), 0, len(lv) - 2)
            w = (sgf - j).astype(np.float32)
            st = np.stack(st)
            c = np.take_along_axis(st, j[None], 0)[0] * (1 - w) + np.take_along_axis(st, j[None] + 1, 0)[0] * w
            c *= np.clip(t / .12, 0, 1).astype(np.float32) * ok
            c *= np.clip(1.15 - t / 14.0, 0, 1).astype(np.float32)
        if dist == 'face':          # hands just above the floor, seen from above: the thrown shadow lands outside the picture, what is left is the soft dimming next to them
            b = cv2.GaussianBlur(np.pad(a, ((200, 200), (200, 200)), mode='edge'), (0, 0), 42)
            c = np.maximum(c, .55 * cv2.warpAffine(b, np.float32([[1, 0, -46], [0, 1, 26]]), (W + 400, H + 400))[200:200 + H, 200:200 + W])
        c = c * lit * keep
        peak = max(peak, float((c * (1 - a)).max()))
        wr(os.path.join(root, 'gen', 'shadow_cast', code, 'c_%04d.png' % (i + 1)), np.clip(c * 255 + .5, 0, 255).astype(np.uint8))
        wr(os.path.join(root, 'gen', 'shadow_cast', code + '_a', 'a_%04d.png' % (i + 1)), np.clip(a * 255 + .5, 0, 255).astype(np.uint8))
    print(code, n, 'frames, visible peak', round(peak, 2), 'D', (round(min(D_hist), 2), round(max(D_hist), 2)) if D_hist else dist, flush=True)