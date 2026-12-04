# H01: lowest key pixel per column (all frames) against the near rim of the CG cap hole, for a few wall widths
import os
import subprocess, numpy as np, glob, math, sys
sys.argv = [sys.argv[0]]
exec(open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), 'capproj.py'), encoding='utf-8').read().split("K=floor_pt(1197,1322)")[0])
FF = os.environ.get("FFMPEG", "ffmpeg")      # ffmpeg (set FFMPEG when it is not on PATH)
mv = glob.glob('AF/CorridorKey2_KEY_FINAL/*H01*')[0]
raw = subprocess.run([FF, '-v', 'error', '-i', mv, '-vf', 'alphaextract', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True).stdout
A = np.frombuffer(raw, np.uint8).reshape(-1, 2160, 3840)
low = np.full(3840, -1)
for a in A:
    m = a[1100:1400] > 64
    has = m.any(0)
    yb = 1100 + 299 - np.argmax(m[::-1], 0)
    low = np.where(has, np.maximum(low, yb), low)
xs = np.nonzero(low > 0)[0]
print('key columns', xs.min(), xs.max(), 'lowest y', low.max())
Km = b2s(0, 0)
for wall in (.20, .14, .10):
    c = cap(Km, math.degrees(rot), bk['a'], bk['b'], bk['overhang'], 1.0, wall)
    inn, out = c['inner'], c['outer']
    def edge(poly, x):   # near (lower on screen) edge y at column x: max y over the polygon's edges crossing x
        ys = []
        for i in range(4):
            (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % 4]
            if min(x0, x1) <= x <= max(x0, x1) and x1 != x0:
                ys.append(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
        return max(ys) if ys else None
    bad = [(x, int(low[x]), round(edge(inn, x), 1)) for x in xs[::20] if edge(inn, x) is None or low[x] > edge(inn, x)]
    print('wall', wall, 'inner x', round(min(p[0] for p in inn)), round(max(p[0] for p in inn)), 'columns below the hole rim:', len(bad), bad[:8])
# gap per key column between the body's cut line and the inner near edge of the rim (+ = hole visible under the body, - = body over the rim)
print('--- gap = inner near edge y - lowest key y (px, 4K)')
cols = xs[(low[xs] >= low.max() - 3)]          # columns where the body reaches the rim (not the arms raised above it)
for wall in (.14, .20, .26, .32):
    for dz in (0, .004, .008):
        c = cap(Km, math.degrees(rot), bk['a'], bk['b'], bk['overhang'], 1.0 + dz, wall)
        inn = c['inner']
        def edge(poly, x):
            ys = []
            for i in range(4):
                (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % 4]
                if min(x0, x1) <= x <= max(x0, x1) and x1 != x0:
                    ys.append(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
            return max(ys) if ys else np.nan
        g = np.array([edge(inn, x) - low[x] for x in cols])
        print('wall %.2f top +%.3f  columns %d  gap median %.1f  max %.1f  min %.1f' % (wall, dz, len(cols), np.nanmedian(g), np.nanmax(g), np.nanmin(g)))
print('--- by x, wall .20 top +.004 / wall .14 top +.004')
for wall in (.20, .14):
    c = cap(Km, math.degrees(rot), bk['a'], bk['b'], bk['overhang'], 1.004, wall)
    inn = c['inner']
    print('inner corners', ' '.join('(%.0f,%.1f)' % tuple(p) for p in inn))
    row = []
    for x0 in range(1540, 2290, 50):
        cc = cols[(cols >= x0) & (cols < x0 + 50)]
        if len(cc):
            g = [max(y0 + (y1 - y0) * (x - xa) / (x1 - xa) for (xa, y0), (x1, y1) in zip(inn, inn[1:] + inn[:1]) if min(xa, x1) <= x <= max(xa, x1) and x1 != xa) - low[x] for x in cc]
            row.append('%d:%+.1f(%d)' % (x0, np.mean(g), int(np.mean(low[cc]))))
    print(wall, ' '.join(row))
print('--- per-side rim: left face side wl, right face side wr (m), top raised dz')
def inner_corners(K, ang, sx, sy, ov, z, wl, wr, wf=.14):
    a_ = math.radians(ang); u = np.array([math.cos(a_), math.sin(a_), 0]); v = np.array([-math.sin(a_), math.cos(a_), 0])
    cen = K + u * sx / 2 + v * sy / 2
    X, Y = sx / 2 + ov, sy / 2 + ov
    loc = [(-(X - wl), -(Y - wr)), (X - wf, -(Y - wr)), (X - wf, Y - wf), (-(X - wl), Y - wf)]
    return [proj(cen + u * p + v * q + np.array([0, 0, z])) for p, q in loc]
def gaps(inn):
    out = []
    for x in cols:
        ys = [y0 + (y1 - y0) * (x - xa) / (x1 - xa) for (xa, y0), (x1, y1) in zip(inn, inn[1:] + inn[:1]) if min(xa, x1) <= x <= max(xa, x1) and x1 != xa]
        out.append(max(ys) - low[x] if ys else np.nan)
    return np.array(out)
best = []
for wl in np.arange(.08, .36, .02):
    for wr in np.arange(.04, .30, .02):
        for dz in (0, .002, .004, .006):
            g = gaps(inner_corners(Km, math.degrees(rot), bk['a'], bk['b'], bk['overhang'], 1.0 + dz, wl, wr))
            best.append((np.nanmean(np.clip(g, 0, None) * 1.0 + np.clip(-g, 0, None) * 1.5), np.nanmax(g), np.nanmin(g), round(wl, 2), round(wr, 2), dz))
best.sort()
for b in best[:6]:
    print('score %.2f  max +%.1f  min %.1f  wl %.2f wr %.2f dz %.3f' % b)
