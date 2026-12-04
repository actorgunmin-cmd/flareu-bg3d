# Reads the camera grain from the untouched LogC plates: only on the performers (inside the key), on flat and still 32x32 blocks, per brightness.
#   python -X utf8 -I tools/grain_measure.py <project_dir> [shot ...]   -> gen/grain/<shot>.npz (one row per block and frame pair)
# d = frame(t+1) - frame(t): everything that does not change (skin, weave, paper) cancels, what is left is grain. var(d)/2 = grain variance when
# neighbouring frames are independent; cov(d_t, d_t+1) / var tells whether they are (-0.5 = fully independent).
import sys, os, json, glob, subprocess
import numpy as np, torch
import torch.nn.functional as TF
FF = os.environ.get("FFMPEG", "ffmpeg")      # ffmpeg (set FFMPEG when it is not on PATH)
root, sel = sys.argv[1], sys.argv[2:]
W, H, N = 3840, 2160, 32
DEV = 'cuda'
SHOTS = json.load(open(os.path.join(root, 'project.json'), encoding='utf-8'))['shots']
OUT = os.path.join(root, 'gen', 'grain'); os.makedirs(OUT, exist_ok=True)
LAGS = [(0, 1), (0, 2), (0, 3), (0, 4), (1, 0), (2, 0), (3, 0), (4, 0), (1, 1), (2, 2), (0, 6), (6, 0)]


def gk(s):
    r = int(3 * s + .5)
    k = torch.exp(-.5 * (torch.arange(-r, r + 1, dtype=torch.float32, device=DEV) / s) ** 2)
    return k / k.sum(), r


def blur(x, s):
    k, r = gk(s); c = x.shape[1]
    y = TF.conv2d(TF.pad(x, (r, r, 0, 0), mode='replicate'), k.view(1, 1, 1, -1).expand(c, 1, 1, -1), groups=c)
    return TF.conv2d(TF.pad(y, (0, 0, r, r), mode='replicate'), k.view(1, 1, -1, 1).expand(c, 1, -1, 1), groups=c)


def blk(x):
    return TF.avg_pool2d(x, N)


def rows(fr, al, tag, res):
    """fr: list of 3 consecutive frames 1,3,H,W ; al: list of 3 alphas"""
    inside = torch.ones(1, 1, H, W, device=DEV)
    for a in al:
        inside = inside * a
    solid = blk(inside)[0, 0] > .9999
    if solid.sum() < 4:
        return
    d1, d2 = fr[1] - fr[0], fr[2] - fr[1]
    h1, h2 = d1 - blur(d1, 5), d2 - blur(d2, 5)
    b0 = blur(fr[0], 2)
    m = blk(b0); sd = (blk(b0 * b0) - m * m).clamp_min(0).sqrt()          # structure inside the block
    lo1, lo2 = blk(blur(d1, 5).abs()), blk(blur(d2, 5).abs())              # movement / light change
    v1 = blk(h1 * h1); v2 = blk(h2 * h2); c12 = blk(h1 * h2)
    cRG, cGB, cRB = blk(h1[:, :1] * h1[:, 1:2]), blk(h1[:, 1:2] * h1[:, 2:]), blk(h1[:, :1] * h1[:, 2:])
    raw = [m[0], sd[0], lo1[0], lo2[0], v1[0], v2[0], c12[0], torch.cat([cRG, cGB, cRB], 1)[0]]
    ac = []
    for dy, dx in LAGS:
        s = torch.roll(h1, (-dy, -dx), (2, 3))
        ac.append(blk(h1 * s)[0])
    X = torch.cat(raw + ac, 0)[:, solid].T.cpu().numpy().astype(np.float32)
    res.append(X)


for code in (sel or sorted(SHOTS)):
    src = glob.glob(os.path.join(root, 'AF', '원본', 'FlareU_A-%s*.mov' % code))[0]
    key = glob.glob(os.path.join(root, 'AF', 'CorridorKey2_KEY', 'FlareU_A-%s*_KEY.mov' % code))[0]
    ps = subprocess.Popen([FF, '-v', 'error', '-i', src, '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-'], stdout=subprocess.PIPE, bufsize=W * H * 6)
    pk = subprocess.Popen([FF, '-v', 'error', '-i', key, '-f', 'rawvideo', '-pix_fmt', 'rgba64le', '-'], stdout=subprocess.PIPE, bufsize=W * H * 8)
    S, K, A, n = [], [], [], 0
    rs, rk, rg = [], [], []
    with torch.no_grad():
        while True:
            a, b = ps.stdout.read(W * H * 6), pk.stdout.read(W * H * 8)
            if len(a) < W * H * 6 or len(b) < W * H * 8:
                break
            s = torch.from_numpy(np.frombuffer(a, np.uint16).astype(np.float32).reshape(H, W, 3)).to(DEV).permute(2, 0, 1)[None] / 65535
            k = torch.from_numpy(np.frombuffer(b, np.uint16).astype(np.float32).reshape(H, W, 4)).to(DEV).permute(2, 0, 1)[None] / 65535
            S.append(s); K.append(k[:, :3]); A.append(k[:, 3:]); n += 1
            S, K, A = S[-3:], K[-3:], A[-3:]
            if len(S) == 3:
                ins = [(x > .98).float() for x in A]
                rows(S, ins, 's', rs); rows(K, ins, 'k', rk)
                if n % 6 == 0:
                    rows(S, [(x < .005).float() for x in A], 'g', rg)
    ps.stdout.close(); pk.stdout.close()
    cat = lambda r: np.concatenate(r) if r else np.zeros((0, 60), np.float32)
    np.savez(os.path.join(OUT, code + '.npz'), s=cat(rs), k=cat(rk), g=cat(rg))
    print(code, n, len(cat(rs)), len(cat(rg)), flush=True)
