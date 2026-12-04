# colour of the cream hat (2nd performer) and of the mint hat (1st): rn = (R/B)/rb0 and q in camera linear, raw and despilled
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # tools/
from spill import *
L = [('H01', 40, (1950, 780, 2100, 870), (1760, 700, 1840, 800)), ('G01', 25, (2120, 610, 2280, 840), None), ('G06', 10, (1500, 250, 2000, 500), None),
     ('G02', 21, (2000, 100, 2300, 500), None), ('G05', 25, None, (1700, 760, 1900, 900)), ('G03', 25, None, (1300, 50, 2000, 500)), ('H02', 60, None, (900, 100, 1500, 500))]
for c, n, b2, b1 in L:
    x = frame(fix(c), True, n); a = x[:, 3:]; K = x[:, :3]; D, q, P = despill(K, a, c, n)
    for nm, b in (('cream hat2', b2), ('mint hat1', b1)):
        if not b:
            continue
        x0, y0, x1, y1 = b
        for tag, X in (('raw', K), ('desp', D)):
            Lr = tolin(X)[0, :, y0:y1, x0:x1].reshape(3, -1)
            al = a[0, 0, y0:y1, x0:x1].reshape(-1)
            Y = (Lr * torch.tensor([.2919, .8237, -.1156], device=DEV)[:, None]).sum(0)
            m = (al > .97) & (Y > torch.quantile(Y[al > .97], .5))
            R, G, B = [Lr[i][m] for i in range(3)]
            qq = G / (R ** .42 * B ** .58); rn = R / B / rb0(c)
            dp = disp(X, c)[0, :, y0:y1, x0:x1].reshape(3, -1)[:, m].median(1).values
            print(c, n, nm, tag, 'px', int(m.sum()), 'q %.2f' % qq.median().item(), 'rn %.2f' % rn.median().item(), 'Y %.3f' % Y[m].median().item(), 'display', [round(v * 255) for v in dp.tolist()], 'lim', [round(v, 2) for v in limits(c)])
