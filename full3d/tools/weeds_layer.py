# Review 12-04 evening (user: "put the weeds on their own layer that can be switched off; I want to see it without weeds too").
# Each garden plate is rendered with and without the weeds (garden3d.py, FLU_WEEDS=0). The weeds layer is the plate WITH weeds, cut out
# where the two renders differ (the blades, their shadows and the green light they throw on the floor right next to them), so
#   plate without weeds + weeds layer = plate with weeds   (exactly inside the cut-out, within render noise at its soft rim).
#   python -X utf8 tools/weeds_layer.py <v7 dir> <stem> [...]  -> WS_<stem>.png (sharp), WD_<stem>.png (depth of field), WF_<stem>.png (front cluster)
import os, sys, numpy as np, cv2

rd = lambda p: cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)


def wr(p, im):
    cv2.imencode('.png', im)[1].tofile(p)


def layer(pa, pb, po):
    A, B = rd(pa), rd(pb)
    af, bf = A.astype(np.float32) / 65535, B.astype(np.float32) / 65535
    if A.shape[2] == 4:                                      # transparent plate: compare premultiplied colour and alpha
        d = np.abs(np.concatenate([af[..., :3] * af[..., 3:], af[..., 3:]], 2) - np.concatenate([bf[..., :3] * bf[..., 3:], bf[..., 3:]], 2)).max(2)
    else:
        d = np.abs(af - bf).max(2)
    db = cv2.GaussianBlur(d, (0, 0), 2.0)                    # render noise is single pixels; blades, shadows and their light are not
    m = (db > 1.5 / 255).astype(np.uint8)
    n, lab, stt, _ = cv2.connectedComponentsWithStats(m, 8)
    mx = np.zeros(n, np.float32)
    np.maximum.at(mx, lab.ravel(), db.ravel())
    keep = ((stt[:, 4] >= 30) | (mx > 6 / 255)).astype(np.uint8)       # drop specks that are only noise (small and faint)
    keep[0] = 0
    m = keep[lab]
    m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))
    al = np.clip(cv2.GaussianBlur(m.astype(np.float32), (0, 0), 3.0) * 1.6, 0, 1)     # 1 over every pixel that differs, soft rim outside
    if A.shape[2] == 4:
        out = A.copy()
        out[..., 3] = np.clip(af[..., 3] * al * 65535 + .5, 0, 65535).astype(np.uint16)
    else:
        out = np.dstack([A, np.clip(al * 65535 + .5, 0, 65535).astype(np.uint16)])
    wr(po, out)
    # proof: without weeds + layer against the render with weeds
    if A.shape[2] == 3:
        comp = af * al[..., None] + bf * (1 - al[..., None])
        e = np.abs(comp - af).max(2)
        print(os.path.basename(po), 'layer covers %.2f %% of the frame; with weeds rebuilt to max %.2f / 255 (p99.99 %.2f), plates differ by up to %.1f / 255'
              % (100 * float((al > .01).mean()), e.max() * 255, np.percentile(e, 99.99) * 255, d.max() * 255))
    else:
        print(os.path.basename(po), 'layer covers %.2f %% of the frame' % (100 * float((out[..., 3] > 600).mean())))


D = sys.argv[1]
for st in sys.argv[2:]:
    for a, b, o in (('BG_', 'BGnw_', 'WS_'), ('DOF_', 'DOFnw_', 'WD_'), ('FG_', 'FGnw_', 'WF_')):
        pa, pb = os.path.join(D, a + st + '.png'), os.path.join(D, b + st + '.png')
        if os.path.exists(pa) and os.path.exists(pb):
            layer(pa, pb, os.path.join(D, o + st + '.png'))
