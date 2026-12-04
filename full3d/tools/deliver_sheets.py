# Review material from frames saved by tools/ae_frames.jsx (final AE comp, full resolution).
#   python -X utf8 -I tools/deliver_sheets.py <project_dir> style      ae_check/style/after_*.png  -> AF/BG_3D/_확인용_스타일프레임
#   python -X utf8 -I tools/deliver_sheets.py <project_dir> seq        ae_check/seq_before + seq_after -> AF/BG_3D/_확인용_수정전후
#   python -X utf8 -I tools/deliver_sheets.py <project_dir> seq <before dir> <after dir> <output folder name>      (same, other folders)
#   python -X utf8 -I tools/deliver_sheets.py <project_dir> cg         ae_check/cg_style_before + cg_style_after -> AF/BG_3D/_확인용_컬러그레인전후
#        same frame with SPILL, COLOR and GRAIN off / on: whole frame, the performer at 100 %, a piece of the set at 200 % (grain)
import sys, os, glob, shutil, subprocess
import numpy as np, cv2
root, mode = sys.argv[1:3]
FF = os.environ.get("FFMPEG", "ffmpeg")      # ffmpeg (set FFMPEG when it is not on PATH)
rd = lambda p: cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)


def wr(p, im, q=93):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    ext = os.path.splitext(p)[1]
    cv2.imencode(ext, im, [cv2.IMWRITE_JPEG_QUALITY, q] if ext == '.jpg' else [])[1].tofile(p)


def label(im, t, s=1.0):
    cv2.putText(im, t, (14, int(38 * s)), 0, s, (0, 0, 0), int(5 * s) + 1, cv2.LINE_AA)
    cv2.putText(im, t, (14, int(38 * s)), 0, s, (255, 255, 255), int(2 * s), cv2.LINE_AA)
    return im


def grid(T, n):
    while len(T) % n:
        T.append(np.zeros_like(T[0]))
    return np.vstack([np.hstack(T[i:i + n]) for i in range(0, len(T), n)])


def ref(name, w):
    im = rd(os.path.join(root, 'ref', name))
    return cv2.resize(im, (w, round(im.shape[0] * w / im.shape[1])), interpolation=cv2.INTER_AREA)


if mode == 'style':
    src = os.path.join(root, 'ae_check', 'style')
    dst = os.path.join(root, 'AF', 'BG_3D', '_확인용_스타일프레임')
    shutil.rmtree(dst, ignore_errors=True)
    os.makedirs(dst)
    G = {}
    for p in sorted(glob.glob(src + '/after_*.png')):
        _, code, fr = os.path.splitext(os.path.basename(p))[0].split('_')
        shutil.copyfile(p, os.path.join(dst, '%s_f%s.png' % (code, fr)))
        G.setdefault(code[0], []).append((code, p))
    for g, rn in (('E', 'ref.png'), ('G', 'sunset.png'), ('H', 'town.png')):
        T = [label(cv2.resize(rd(p), (1280, 720), interpolation=cv2.INTER_AREA), c) for c, p in G.get(g, [])]
        if not T:
            continue
        n = 3 if len(T) > 2 else 2
        W = 1280 * n
        r = ref(rn, min(W, 2200))
        top = np.zeros((r.shape[0], W, 3), np.uint8)
        x = (W - r.shape[1]) // 2
        top[:, x:x + r.shape[1]] = label(r, 'REFERENCE', 1.4)
        wr(os.path.join(dst, '_비교_%s_레퍼런스.jpg' % {'E': 'E_종이꽃언덕', 'G': 'G_바다마을', 'H': 'H_연필마을'}[g]), np.vstack([top, grid(T, n)]))
        print(g, len(T), 'frames')
elif mode == 'cg':
    b, a = os.path.join(root, 'ae_check', 'cg_style_before'), os.path.join(root, 'ae_check', 'cg_style_after')
    dst = os.path.join(root, 'AF', 'BG_3D', '_확인용_컬러그레인전후')
    shutil.rmtree(dst, ignore_errors=True)
    for p in sorted(glob.glob(a + '/after_*.png')):
        _, code, fr = os.path.splitext(os.path.basename(p))[0].split('_')
        A, B = rd(p), rd(os.path.join(b, os.path.basename(p)))
        mv = glob.glob(os.path.join(root, 'AF', 'CorridorKey2_KEY', 'FlareU_A-%s*_KEY.mov' % code))[0]
        al = subprocess.run([FF, '-v', 'error', '-i', mv, '-vf', 'select=eq(n\\,%d),alphaextract' % int(fr), '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True).stdout
        al = np.frombuffer(al, np.uint8).reshape(2160, 3840).astype(np.float32) / 255
        ys, xs = np.nonzero(al > .5)
        w, h = 1280, 960
        if len(ys):            # the upper part of the figure: face, hair, hat edge
            top = ys.min(); band = (ys > top + .15 * (ys.max() - top)) & (ys < top + .35 * (ys.max() - top)); cx = int(np.median(xs[band])) if band.any() else int(np.median(xs))
            x, y = int(np.clip(cx - w // 2, 0, 3840 - w)), int(np.clip(top + .22 * (ys.max() - top) - 200, 0, 2160 - h))
        else:
            x, y = 1280, 600
        # a quiet piece of the set far from the figure, shown at 200 %
        far = cv2.blur((al > .01).astype(np.float32), (301, 301))
        g = cv2.resize(far, (48, 27), interpolation=cv2.INTER_AREA); gy, gx = np.unravel_index(np.argmin(g + np.abs(np.indices(g.shape)[0] - 12) * 2e-3), g.shape)
        sx, sy = int(np.clip(gx * 80 - 160, 0, 3840 - 320)), int(np.clip(gy * 80 - 120, 0, 2160 - 240))
        z = lambda I: cv2.resize(I[sy:sy + 240, sx:sx + 320], (640, 480), interpolation=cv2.INTER_NEAREST)
        full = np.hstack([label(cv2.resize(B, (1920, 1080), interpolation=cv2.INTER_AREA), 'BEFORE %s f%d (SPILL / COLOR / GRAIN off)' % (code, int(fr))),
                          label(cv2.resize(A, (1920, 1080), interpolation=cv2.INTER_AREA), 'AFTER %s f%d' % (code, int(fr)))])
        crop = np.hstack([label(B[y:y + h, x:x + w].copy(), 'BEFORE 100%'), label(A[y:y + h, x:x + w].copy(), 'AFTER 100%'),
                          np.vstack([label(z(B), 'set 200% before', .7), label(z(A), 'set 200% after', .7)])])
        crop = cv2.copyMakeBorder(crop, 0, 0, 0, 3840 - crop.shape[1], cv2.BORDER_CONSTANT)
        wr(os.path.join(dst, '%s_f%s_전후.jpg' % (code, fr)), np.vstack([full, crop]), 94)
        print(code, fr, 'crop', x, y, 'set', sx, sy, flush=True)
else:
    b, a = os.path.join(root, 'ae_check', 'seq_before'), os.path.join(root, 'ae_check', 'seq_after')
    dst = os.path.join(root, 'AF', 'BG_3D', '_확인용_수정전후')
    if len(sys.argv) > 5:
        b, a, dst = os.path.join(root, 'ae_check', sys.argv[3]), os.path.join(root, 'ae_check', sys.argv[4]), os.path.join(root, 'AF', 'BG_3D', sys.argv[5])
    shutil.rmtree(dst, ignore_errors=True)
    S = {}
    for p in sorted(glob.glob(b + '/before_*.png')):
        _, code, fr = os.path.splitext(os.path.basename(p))[0].split('_')
        S.setdefault(code, []).append(int(fr))
    for code, L in S.items():
        B = [rd('%s/before_%s_%04d.png' % (b, code, f)) for f in L]
        A = [rd('%s/after_%s_%04d.png' % (a, code, f)) for f in L]
        # window = where the half transparent outline of the key is largest over these frames
        m = np.zeros((270, 480), np.float32)
        mv = glob.glob(os.path.join(root, 'AF', 'CorridorKey2_KEY', 'FlareU_A-%s*_KEY.mov' % code))[0]
        al = subprocess.run([FF, '-v', 'error', '-i', mv, '-vf', 'select=between(n\\,%d\\,%d),alphaextract,scale=1920:1080' % (L[0], L[-1]), '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True).stdout
        al = np.frombuffer(al, np.uint8).reshape(-1, 1080, 1920).astype(np.float32) / 255
        for q in al:
            m += cv2.resize(((q > .06) & (q < .9)).astype(np.float32), (480, 270), interpolation=cv2.INTER_AREA)
        s = cv2.blur(m, (120, 90), borderType=cv2.BORDER_CONSTANT)
        cy, cx = np.unravel_index(s.argmax(), s.shape)
        w, h = 960, 720
        x, y = int(np.clip(cx * 8 - w // 2, 0, 3840 - w)), int(np.clip(cy * 8 - h // 2, 0, 2160 - h))
        for f, p, q in zip(L, B, A):
            wr('%s/%s/전_%s_f%04d.png' % (dst, code, code, f), p)
            wr('%s/%s/후_%s_f%04d.png' % (dst, code, code, f), q)
        pick = list(range(len(L)))[:8]
        T = [label(B[i][y:y + h, x:x + w].copy(), 'BEFORE %s f%d' % (code, L[i])) for i in pick[:4]] + [label(A[i][y:y + h, x:x + w].copy(), 'AFTER %s f%d' % (code, L[i])) for i in pick[:4]]
        T += [label(B[i][y:y + h, x:x + w].copy(), 'BEFORE %s f%d' % (code, L[i])) for i in pick[4:8]] + [np.zeros((h, w, 3), np.uint8)] * (4 - len(pick[4:8]))
        T += [label(A[i][y:y + h, x:x + w].copy(), 'AFTER %s f%d' % (code, L[i])) for i in pick[4:8]] + [np.zeros((h, w, 3), np.uint8)] * (4 - len(pick[4:8]))
        wr('%s/_%s_전후_원본픽셀.jpg' % (dst, code), grid(T, 4))
        # looped side by side clip, 8 fps, native pixels
        mp = '%s/_%s_전후.mp4' % (dst, code)
        pr = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', '1920x720', '-r', '8', '-i', '-', '-c:v', 'libx264', '-crf', '14', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', mp], stdin=subprocess.PIPE)
        for _ in range(6):
            for i in range(len(L)):
                pr.stdin.write(np.hstack([label(B[i][y:y + h, x:x + w].copy(), 'BEFORE f%d' % L[i]), label(A[i][y:y + h, x:x + w].copy(), 'AFTER f%d' % L[i])]).tobytes())
        pr.stdin.close(); pr.wait()
        print(code, len(L), 'window', x, y, flush=True)
