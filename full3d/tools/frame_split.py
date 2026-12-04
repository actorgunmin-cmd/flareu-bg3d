# 12-04 evening (user): the framing flowers in front of the concept camera (E04 E06 E07) on two layers, left and right, so the right ones can be
# switched off on their own (E08, the next cut, has no right flowers). The two groups never share a column of the frame (gap at x 1360-2506),
# so the plates are cut at x = 1920: FRL_/FRR_ (sharp) and DOFFRL_/DOFFRR_ (lens), next to the untouched FR_/DOFFR_.
#   python -X utf8 tools/frame_split.py [part ...]      (default E04_E06_E07)
import os, sys, numpy as np, cv2
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # <project>/tools/frame_split.py
P = os.path.join(ROOT, 'AF', 'BG_3D')
rd = lambda p: cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)
X = 1920
for part in sys.argv[1:] or ['E04_E06_E07']:
    for k in ('FR_', 'DOFFR_'):
        a = rd(os.path.join(P, k + part + '.png'))
        occ = (a[..., 3] > 0).any(0)
        assert not occ[X - 40:X + 40].any(), 'pieces cross the cut line'
        for side, sl in (('L', np.s_[:, X:]), ('R', np.s_[:, :X])):
            b = a.copy()
            b[sl] = 0
            cv2.imencode('.png', b)[1].tofile(os.path.join(P, k[:-1] + side + '_' + part + '.png'))
            print(k[:-1] + side + '_' + part, 'alpha px', int((b[..., 3] > 0).sum()))
