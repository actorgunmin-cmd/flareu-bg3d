# Finds the parts of the trousers that the keyer threw away in front of the green block (G01, G05, G08: the cloth in shade has nearly the colour of the
# block). The camera is locked, so the empty block from G08 serves as a clean plate: a block pixel can only be the clean plate, lit or in shadow;
# whatever is neither is cloth.   -> gen/matte_patch/<shot>/p_####.png (8 bit, 1920x1080 crop of the full frame, added to the matte by key_fix.py)
#   python -X utf8 -I tools/matte_patch.py <project_dir> [shot ...] [--frames 12,13]
import sys, os, glob, subprocess
import numpy as np, cv2
FF = os.environ.get("FFMPEG", "ffmpeg")      # ffmpeg (set FFMPEG when it is not on PATH)
a = sys.argv[1:]
fr = None
if '--frames' in a:
    i = a.index('--frames'); fr = [int(v) for v in a[i + 1].split(',')]; del a[i:i + 2]
root, sel = a[0], a[1:] or ['G01', 'G05', 'G08']
W, H = 3840, 2160
X0, Y0, X1, Y1 = 1800, 1120, 2740, 1760          # where legs hang in front of the block
OUT = os.path.join(root, 'gen', 'matte_patch')
tolin = lambda x: np.maximum((np.power(10.0, (x - .385537) / .2471896) - .052272) / 5.555556, 1e-4)


def stream(p, fmt, ch, vf=None):
    r = subprocess.Popen([FF, '-v', 'error', '-i', p, '-vf', 'crop=%d:%d:%d:%d' % (X1 - X0, Y1 - Y0, X0, Y0), '-f', 'rawvideo', '-pix_fmt', fmt, '-'], stdout=subprocess.PIPE, bufsize=1 << 24)
    n = (X1 - X0) * (Y1 - Y0) * ch * 2
    while True:
        b = r.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint16).reshape(Y1 - Y0, X1 - X0, ch).astype(np.float32) / 65535
    r.stdout.close(); r.wait()


src = lambda c: glob.glob(os.path.join(root, 'AF', '원본', 'FlareU_A-%s*.mov' % c))[0]
key = lambda c: glob.glob(os.path.join(root, 'AF', 'CorridorKey2_KEY', 'FlareU_A-%s*_KEY.mov' % c))[0]


def wr(p, im):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    cv2.imencode('.png', im)[1].tofile(p)


# clean plate from the end of G08 (nobody in front of the block)
S = list(stream(src('G08'), 'rgb48le', 3))
CL = cv2.GaussianBlur(np.median(np.stack(S[84:98]), 0).astype(np.float32), (0, 0), 1.2)
Lc = tolin(CL)
del S
# the faces of the block (crop coordinates); everything else is keyed well already
BM = np.zeros(CL.shape[:2], np.uint8)
cv2.fillPoly(BM, [np.array([(0, 176), (90, 172), (110, 152), (660, 126), (660, 284), (604, 296), (604, 640), (0, 640)])], 1)
BM = cv2.GaussianBlur(cv2.dilate(BM, np.ones((7, 7))).astype(np.float32), (0, 0), 2.5)
# log ratio of a block in full shadow, measured on the shadow the performer throws on it in G05
for q, s in enumerate(stream(src('G05'), 'rgb48le', 3)):
    if q == 25:
        s = tolin(cv2.GaussianBlur(s, (0, 0), 1.5))
        pts = [(1950 + 60 * 800 // 960 - X0, 1150 + 260 * 450 // 540 - Y0), (1950 + 370 * 800 // 960 - X0, 1150 + 262 * 450 // 540 - Y0), (1950 + 30 * 800 // 960 - X0, 1150 + 300 * 450 // 540 - Y0)]
        A = np.median(np.concatenate([(s[y - 6:y + 6, x - 6:x + 6] / Lc[y - 6:y + 6, x - 6:x + 6]).reshape(-1, 3) for x, y in pts]), 0)
        break
print('full shadow keeps', A.round(3))
path = [np.log(v + (1 - v) * A) for v in np.linspace(1.06, 0, 18)] + [np.log(A) + np.log(o) for o in np.linspace(.9, .18, 14)]
path = np.array(path, np.float32)


def resid(s):
    lr = np.log(tolin(cv2.GaussianBlur(s, (0, 0), 1.6)) / Lc)
    best = np.full(lr.shape[:2], 9., np.float32)
    for k in range(len(path) - 1):
        p, d = path[k], path[k + 1] - path[k]
        t = np.clip(((lr - p) @ d) / float(d @ d), 0, 1)
        best = np.minimum(best, np.linalg.norm(lr - p - t[..., None] * d, axis=2))
    return best


for code in sel:
    n = 0
    for q, (s, k) in enumerate(zip(stream(src(code), 'rgb48le', 3), stream(key(code), 'rgba64le', 4))):
        n += 1
        if fr is not None and q not in fr:
            continue
        al = k[..., 3]
        r = cv2.GaussianBlur(resid(s), (0, 0), 2.0)
        dk = cv2.GaussianBlur(np.clip((.345 - s[..., 1]) / .05, 0, 1), (0, 0), 3)          # deep shadow is noisier
        m = np.clip((r - .155 - .20 * dk) / .06, 0, 1) * (BM > .5)
        near = cv2.dilate((al > .5).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (151, 151)))
        b = ((np.maximum(m, al) > .5) & (near > 0)).astype(np.uint8)
        b = cv2.morphologyEx(b, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
        b = cv2.morphologyEx(b, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
        # only pieces grown on to the existing matte, no islands; small holes closed
        _, lb, st, _ = cv2.connectedComponentsWithStats(b, connectivity=4)
        keep = np.zeros(st.shape[0], bool)
        for c in range(1, st.shape[0]):
            keep[c] = st[c, cv2.CC_STAT_AREA] > 20000
        b = keep[lb].astype(np.uint8)
        _, lb, st, _ = cv2.connectedComponentsWithStats(1 - b, connectivity=4)
        for c in range(1, st.shape[0]):
            if st[c, cv2.CC_STAT_AREA] < 2500 and r[lb == c].mean() > .14:
                b[lb == c] = 1
        sm = cv2.GaussianBlur(b.astype(np.float32), (0, 0), 4.0)           # smooth cloth edge
        sm = cv2.GaussianBlur((sm > .5).astype(np.float32), (0, 0), 1.6)
        # inside the region of interest only, faded out towards its border
        yy, xx = np.mgrid[0:b.shape[0], 0:b.shape[1]].astype(np.float32)
        fade = np.clip(np.minimum.reduce([xx, b.shape[1] - 1 - xx, yy, b.shape[0] - 1 - yy]) / 24, 0, 1)
        out = np.zeros((H, W), np.uint8)
        out[Y0:Y1, X0:X1] = (np.clip(sm * fade * BM, 0, 1) * 255 + .5).astype(np.uint8)
        wr(os.path.join(OUT, code, 'p_%04d.png' % q), out)
        if fr is not None:
            wr(os.path.join(OUT, code, 'dbg_%04d.png' % q), np.hstack([(np.clip((s - .1) * 1.6, 0, 1)[..., ::-1] * 255).astype(np.uint8), np.repeat((al * 255).astype(np.uint8)[..., None], 3, 2),
                                                                      np.repeat((np.clip(r, 0, 1) * 255).astype(np.uint8)[..., None], 3, 2), np.repeat(out[Y0:Y1, X0:X1, None], 3, 2)]))
    print(code, n, flush=True)
