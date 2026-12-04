# Movie of the spill correction for the layer SPILL | <shot> (Linear Light over the key, alpha matte = KEY FIX).
#   python -X utf8 tools/spill_layer.py [shot ...]   -> AF/CorridorKey2_SPILL_LL/FlareU_A-<shot>_SPILL.mov
# pixel = 127/255 + (despilled - key) / 2 in LogC. Linear Light of After Effects (16 bpc) adds 2 * (pixel - 127/255) - measured in the comp,
# a pixel of exactly .5 brightens by 1/255. So layer opacity = amount of the correction, eye = on/off.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spill import *
# new folder name each time: After Effects caches movies by path (12-04: hat colour -> LL2; 12-04 late: E04 E06 E07 from the filled key -> LL3)
OUT = os.path.join(ROOT, 'AF', os.environ.get('FLU_SPILL_DIR', 'CorridorKey2_SPILL_LL2'))
MID = 127 / 255
os.makedirs(OUT, exist_ok=True)
C709 = ['-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709']
for code in (sys.argv[1:] or sorted(SHOTS)):
    dst = os.path.join(OUT, os.path.basename(fix(code)).replace('_KEY_FIX', '_SPILL'))
    w = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-s', '%dx%d' % (W, H), '-r', '24000/1001'] + C709 + ['-i', '-', '-c:v', 'prores_ks', '-profile:v', '4444xq', '-pix_fmt', 'yuv444p12le',
                          '-qscale:v', '1', '-bits_per_mb', '8000', '-vendor', 'apl0'] + C709 + ['-movflags', '+write_colr', dst], stdin=subprocess.PIPE, bufsize=W * H * 6)
    k, mx = 0, 0.
    with torch.no_grad():
        for n, x in frames(fix(code), True):
            a, F = x[:, 3:], x[:, :3]
            D, q, P = despill(F, a, code, n)
            d = (D - F).clamp(-.45, .45) * (a > 0).float()
            # smooth continuation outside the matte, so that nothing rings into the edge
            wt = (a > .02).float()
            o = blur(d * wt, 3) / blur(wt, 3).clamp_min(1e-3) * (blur(wt, 3) > 1e-3).float()
            d = d * wt + o * (1 - wt)
            w.stdin.write(((MID + d / 2)[0].permute(1, 2, 0) * 65535 + .5).clamp(0, 65535).cpu().numpy().astype(np.uint16).tobytes())
            k += 1
    w.stdin.close(); w.wait()
    print(code, k, 'frames ->', os.path.basename(dst), flush=True)
