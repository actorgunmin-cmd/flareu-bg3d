# Camera solve from the green stage block (box + slab). Measurements are in scene.json > block.
# Block space: origin = near bottom corner of the body, +x along the face on screen right, +y along the face on screen left, z up.
# Run:  python solve_block.py <project_dir>      -> work/block_solve.json
import math, json, os
import numpy as np
import bgcfg

root, _ = bgcfg.args()
c = bgcfg.load(root)
W, H = c["size"]
B = c["block"]
HT, F0 = B["height_m"], B.get("prior_f_px", 4300.0)
VIEWS, LATER = B["views"], B.get("views_fixed_dims", {})


def pts3(d):
    a, b, hb, o = d
    return dict(BC=(0, 0, 0), BR=(a, 0, 0), BL=(0, b, 0), KC=(-o, -o, hb), KR=(a + o, -o, hb), KL=(-o, b + o, hb),
                TC=(-o, -o, HT), TR=(a + o, -o, HT), TL=(-o, b + o, HT), TF=(a + o, b + o, HT))


def project(cam, P):
    cx, cy, cz, yaw, pitch, f = cam
    F = np.array([math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), math.sin(pitch)])
    R = np.array([math.sin(yaw), -math.cos(yaw), 0.0])
    U = np.cross(R, F)
    v = np.asarray(P, float) - np.array([cx, cy, cz])
    z = v @ F
    return W / 2 + f * (v @ R) / z, H / 2 - f * (v @ U) / z


def residual(x, views, dims=None):
    r, d, off = [], (x[:4] if dims is None else dims), (4 if dims is None else 0)
    P = pts3(d)
    for i, (nm, m) in enumerate(views.items()):
        cam = x[off + 6 * i: off + 6 * i + 6]
        for k, (u, v) in m.items():
            pu, pv = project(cam, P[k])
            r += [pu - u, pv - v]
        r.append((cam[5] - F0) * 0.01)          # weak prior on the lens
    return np.array(r)


def lm(x0, fn, it=400):
    x, lam = np.array(x0, float), 1e-2
    r = fn(x)
    for _ in range(it):
        J = np.zeros((len(r), len(x)))
        for j in range(len(x)):
            h = 1e-5 * max(1.0, abs(x[j]))
            xp = x.copy()
            xp[j] += h
            J[:, j] = (fn(xp) - r) / h
        A, g = J.T @ J, J.T @ r
        while True:
            try:
                dx = np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-9), -g)
            except np.linalg.LinAlgError:
                lam *= 10
                continue
            r2 = fn(x + dx)
            if r2 @ r2 < r @ r:
                x, r, lam = x + dx, r2, max(lam / 3, 1e-9)
                break
            lam *= 4
            if lam > 1e12:
                return x, r
    return x, r


x, _ = lm([0.9 * HT, 0.9 * HT, 0.79 * HT, 0.07 * HT] + [-3.2 * HT, -3.2 * HT, HT, math.radians(45), math.radians(-3), F0] * len(VIEWS),
          lambda v: residual(v, VIEWS))
dims = x[:4]
out = dict(H_total=HT, a=dims[0], b=dims[1], body_h=dims[2], cap_t=HT - dims[2], overhang=dims[3], views={})
print("BLOCK %.3f x %.3f m, body %.3f, slab %.3f, overhang %.3f" % (dims[0], dims[1], dims[2], HT - dims[2], dims[3]))


def report(nm, cam, m):
    e = [math.hypot(*(np.array(project(cam, pts3(dims)[k])) - np.array(v))) for k, v in m.items()]
    rms = float(np.sqrt(np.mean(np.square(e))))
    print("%-5s lens %.1fmm  height %.2fm  dist %.2fm  pitch %+.2f  rms %.1fpx  max %.1fpx%s" % (
        nm, cam[5] * 36 / W, cam[2], math.hypot(cam[0], cam[1]), math.degrees(cam[4]), rms, max(e), "" if rms < 8 else "   <-- CHECK"))
    out["views"][nm] = dict(pos=[float(v) for v in cam[:3]], yaw=float(cam[3]), pitch=float(cam[4]), f_px=float(cam[5]), rms_px=rms)


for i, (nm, m) in enumerate(VIEWS.items()):
    report(nm, x[4 + 6 * i: 10 + 6 * i], m)
for nm, m in LATER.items():
    best = None
    for f0 in (2500.0, 4300.0, 7000.0):
        xc, rc = lm([-2 * HT, -2 * HT, 1.6 * HT, math.radians(45), math.radians(-12), f0], lambda v: residual(v, {nm: m}, dims))
        if best is None or rc @ rc < best[1] @ best[1]:
            best = (xc, rc)
    report(nm, best[0], m)

# two-shots where only the far rim is visible: far corner + points on its two edges, lens taken from another view
for nm, m in B.get("far_rim_views", {}).items():
    f, P = out["views"][m["lens_from"]]["f_px"], pts3(dims)
    pj = lambda q, k: np.array(project(list(q) + [f], P[k]))

    def ds(p, q0, q1):
        d = q1 - q0
        return float((np.array(p) - q0) @ (np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-9)))

    def rs(q):
        a, l, r = pj(q, "TF"), pj(q, "TL"), pj(q, "TR")
        return np.array(list(a - np.array(m["apex"])) + [ds(p, a, l) for p in m["left"]] + [ds(p, a, r) for p in m["right"]] + [(q[2] - m["height_m"]) * 30])
    best = None
    for d0 in (2.5, 3.5, 4.5):
        for p0 in (0, 8):
            q, r = lm([-d0 * .72, -d0 * .68, m["height_m"], math.radians(43), math.radians(p0)], rs, 300)
            if best is None or r @ r < best[1] @ best[1]:
                best = (q, r)
    q, r = best
    out["views"][nm] = dict(pos=[float(v) for v in q[:3]], yaw=float(q[3]), pitch=float(q[4]), f_px=float(f), rms_px=float(np.sqrt(np.mean(r[:-1] ** 2))))
    print("%-5s (far rim) pos %s rms %.1fpx, height is an assumption" % (nm, np.round(q[:3], 2), out["views"][nm]["rms_px"]))
os.makedirs(os.path.join(root, "work"), exist_ok=True)
json.dump(out, open(os.path.join(root, "work", "block_solve.json"), "w"), indent=1)
