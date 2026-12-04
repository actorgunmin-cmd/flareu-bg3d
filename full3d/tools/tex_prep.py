# AI surface scans -> seamless, evenly lit detail maps (linear, mean 0.4, 16 bit) + height maps.  python -I tools/tex_prep.py <project>
import sys, os
import numpy as np, cv2
root = sys.argv[1]
src, dst = os.path.join(root, "gen", "ai2"), os.path.join(root, "gen", "tex")
os.makedirs(dst, exist_ok=True)
names = sys.argv[2:] or ["plaster", "roof", "floor", "brick", "stone", "lav"]
R = lambda p: cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)


def lin(a):
    return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)


def seamless(a, f=.18):
    """cross-fade the borders with the opposite side so the tile repeats without a visible joint"""
    for ax in (0, 1):
        n = a.shape[ax]
        m = int(n * f)
        b = np.moveaxis(a, ax, 0)
        core = b[:n - m].copy()
        w = np.linspace(0, 1, m)[:, None, None]
        w = w * w * (3 - 2 * w)
        core[:m] = b[:m] * w + b[n - m:] * (1 - w)
        a = np.moveaxis(core, 0, ax)
    return a


for nm in names:
    p = os.path.join(src, "t_%s.png" % nm)
    if not os.path.exists(p):
        print("missing", nm)
        continue
    a = lin(R(p).astype(np.float32) / 255)
    n = a.shape[0]; e = int(n * .07); a = a[e:n - e, e:n - e]          # scan edges off
    a = cv2.resize(a, (3072, 3072), interpolation=cv2.INTER_AREA)
    low = cv2.GaussianBlur(a, (0, 0), 420, borderType=cv2.BORDER_REFLECT)
    a = a / np.maximum(low, 1e-3) * a.reshape(-1, 3).mean(0)          # even light over the whole scan
    a = seamless(a).astype(np.float32)
    a = cv2.resize(a, (2048, 2048), interpolation=cv2.INTER_AREA)
    m = a.reshape(-1, 3).mean(0)
    t = a / m                                                         # relative colour, mean 1
    cv2.imencode(".png", (np.clip(t * .4, 0, 1) * 65535).astype(np.uint16))[1].tofile(os.path.join(dst, nm + "_d.png"))
    g = t.mean(2)
    h = g - cv2.GaussianBlur(g, (0, 0), 60, borderType=cv2.BORDER_REFLECT)
    h = np.clip(.5 + h / (6 * h.std()), 0, 1)
    cv2.imencode(".png", (h * 65535).astype(np.uint16))[1].tofile(os.path.join(dst, nm + "_h.png"))
    print(nm, "mean linear rgb", m[::-1].round(3), "std", round(float(g.std()), 3))
