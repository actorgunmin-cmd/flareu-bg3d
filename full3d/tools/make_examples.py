# Preview JPEGs of the finished plates for the repository (examples/): what After Effects shows under the performers with the default
# layer switches - the lens-blurred plate DOF_, the flower cluster FG_ (sharp, focus plane) and the blurred framing flowers DOFFR*_ on top.
# No performer footage is read, so the previews never contain people.
#   python -X utf8 -I tools/make_examples.py <project> <repo>/examples
import os, sys, glob
import numpy as np, cv2

root, out = sys.argv[1], sys.argv[2]
P = os.path.join(root, 'AF', 'BG_3D')
rd = lambda p: cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)
OVER = {'E04_E06_E07': ['FG_E04_E06_E07', 'DOFFRL_E04_E06_E07', 'DOFFRR_E04_E06_E07'], 'E08': ['FG_E08', 'DOFFR_E08']}


def over(a, b):
    al = b[..., 3:4].astype(np.float32) / 65535
    return a * (1 - al) + b[..., :3].astype(np.float32) * al


tiles = []
for p in sorted(glob.glob(os.path.join(P, 'DOF_*.png'))):
    st = os.path.basename(p)[4:-4]
    im = rd(p)[..., :3].astype(np.float32)
    for n in OVER.get(st, []):
        q = os.path.join(P, n + '.png')
        if os.path.exists(q):
            im = over(im, rd(q))
    im8 = np.clip(im / 257 + .5, 0, 255).astype(np.uint8)
    big = cv2.resize(im8, (1920, 1080), interpolation=cv2.INTER_AREA)
    cv2.imencode('.jpg', big, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tofile(os.path.join(out, 'BG_%s.jpg' % st))
    t = cv2.resize(big, (480, 270), interpolation=cv2.INTER_AREA)
    cv2.putText(t, st, (10, 258), cv2.FONT_HERSHEY_SIMPLEX, .6, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(t, st, (10, 258), cv2.FONT_HERSHEY_SIMPLEX, .6, (255, 255, 255), 1, cv2.LINE_AA)
    tiles.append(t)
    print('BG_%s.jpg' % st)
while len(tiles) % 4:
    tiles.append(np.zeros_like(tiles[0]))
grid = np.vstack([np.hstack(tiles[i:i + 4]) for i in range(0, len(tiles), 4)])
cv2.imencode('.jpg', grid, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tofile(os.path.join(out, 'overview.jpg'))
print('overview.jpg', grid.shape[1], 'x', grid.shape[0])
