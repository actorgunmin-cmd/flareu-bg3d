# Review 12-04 evening (user: "more background blur, but not on the performer and not on what is near the camera").
# The garden plates are rendered twice with the lens: DOFb_ = aperture opened (FLU_DOFK, about twice the blur circle), DOFo_ = the old lens,
# only on the rows that hold something nearer than the focus plane (FLU_BORDER). Behind the focus plane the new lens is used, in front of
# it the old one; the switch follows the depth map (Z_: .5 = focus distance) and is pulled back a little round near pieces so their
# out-of-focus edge keeps the old size.
#   python -X utf8 tools/dof_mix.py <v7 dir> <stem> [<stem> ...]   -> DOF_<stem>.png and DOFnw_<stem>.png (without weeds)
import os, sys, numpy as np, cv2

rd = lambda p: cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)


def wr(p, im):
    cv2.imencode('.png', im)[1].tofile(p)


def sstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


D = sys.argv[1]
for st in sys.argv[2:]:
    z = rd(os.path.join(D, 'Z_%s.png' % st)).astype(np.float32) / 65535
    zm = cv2.erode(z, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41)))          # near pieces win over 20 px round them
    w = sstep(cv2.GaussianBlur(zm, (0, 0), 6), .50, .535)                             # 1 = new lens (behind the focus plane)
    for a, b, o in (('DOFb_', 'DOFo_', 'DOF_'), ('DOFbnw_', 'DOFonw_', 'DOFnw_')):
        if not os.path.exists(os.path.join(D, a + st + '.png')):      # no plate without weeds (12-04 evening: no weeds at all any more)
            continue
        big = rd(os.path.join(D, a + st + '.png'))
        po = os.path.join(D, b + st + '.png')
        if not os.path.exists(po):                     # nothing in front of the focus plane: the new lens everywhere
            wr(os.path.join(D, o + st + '.png'), big)
            print(o + st, 'new lens only')
            continue
        old = rd(po)
        rows = np.nonzero(old.reshape(old.shape[0], -1).max(1) > 0)[0]
        r0 = rows.min()
        bad = float((1 - w[:r0]).max()) if r0 > 0 else 0.0
        if bad > 1e-3:
            print('WARNING', o + st, 'old lens needed above its border row', r0, bad)
        ww = w[..., None]
        out = big.astype(np.float32) * ww + old.astype(np.float32) * (1 - ww)
        wr(os.path.join(D, o + st + '.png'), np.clip(out + .5, 0, 65535).astype(np.uint16))
        print(o + st, 'old lens on %.1f %% of the frame (rows from %d)' % (100 * float((1 - w).mean()), r0))
