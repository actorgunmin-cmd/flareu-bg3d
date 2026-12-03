# Flat 4K source picture for every camera set-up + foreground mattes, from scene.json.   python plates_src.py <project_dir>
#  1. each generated set picture is registered to its reference and gets the reference's own light back (low frequencies only)
#  2. the other angles are re-framed from those pictures (a = pixel in the set picture, b = where it must land in the plate, scale)
#  3. props that must sit in front of the performer are matted out of the same picture
import os
import numpy as np, cv2
import bgcfg
from bgcfg import P, imread, imwrite

root, _ = bgcfg.args()
c = bgcfg.load(root)
W, H = c["size"]
R = lambda p: imread(P(root, p)).astype(np.float32)


def save(name, a, alpha=None):
    a = np.clip(a, 0, 255).astype(np.uint8)
    imwrite(P(root, "gen", "src", name + ".png"), a if alpha is None else np.dstack([a, np.clip(alpha * 255, 0, 255).astype(np.uint8)]))


def register(src, dst, name):
    k = 0.25
    g = lambda x: cv2.GaussianBlur(cv2.resize(cv2.cvtColor(np.clip(x, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY), None, fx=k, fy=k,
                                              interpolation=cv2.INTER_AREA), (0, 0), 1.2)
    M = np.eye(3, dtype=np.float32)
    try:
        cc, M = cv2.findTransformECC(g(dst), g(src), M, cv2.MOTION_HOMOGRAPHY, (3, 200, 1e-6), None, 5)
    except cv2.error:
        print("  ", name, "registration failed, used as is  <-- CHECK")
        return src
    Sc = np.diag([1 / k, 1 / k, 1]).astype(np.float32)
    M4 = Sc @ M @ np.linalg.inv(Sc)
    q = M4 @ np.array([[0, 0, 1], [W, 0, 1], [0, H, 1], [W, H, 1]], np.float32).T
    sh = np.abs(q[:2] / q[2] - np.array([[0, W, 0, W], [0, 0, H, H]])).max()
    print("   %s  match %.3f  corner shift %.1fpx%s" % (name, cc, sh, "   <-- CHECK (regenerate?)" if sh > 40 else ""))
    return cv2.warpPerspective(src, M4, (W, H), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)


def relight(ai, ref, hole, sig=14):
    hole = (hole > 0).astype(np.uint8)
    w = 1 - cv2.GaussianBlur(hole.astype(np.float32), (0, 0), 6)
    w[cv2.dilate(hole, np.ones((31, 31))) > 0] = 0
    k = 0.25
    z = lambda x: cv2.resize(x, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    d, ws = z(ref - ai), z(w)
    bl = lambda s: (cv2.GaussianBlur(d * ws[..., None], (0, 0), s * k), cv2.GaussianBlur(ws, (0, 0), s * k)[..., None])
    (num, den), (num2, den2) = bl(sig), bl(90)
    t = np.clip(den / 0.35, 0, 1)
    lf = num / np.maximum(den, 1e-3) * t + num2 / np.maximum(den2, 1e-3) * (1 - t) * np.clip(den2 / 0.05, 0, 1)
    # next to a removed performer the two pictures show different things: do not trust the difference there
    near = cv2.resize(cv2.GaussianBlur(cv2.dilate(hole, np.ones((161, 161))).astype(np.float32), (0, 0), 40), (lf.shape[1], lf.shape[0]),
                      interpolation=cv2.INTER_AREA)[..., None]
    soft = np.clip(cv2.GaussianBlur(num2 / np.maximum(den2, 1e-3), (0, 0), 30), -8, 8)
    lf = np.clip(lf, -26, 26) * (1 - near) + soft * near
    return ai + cv2.resize(lf, (W, H), interpolation=cv2.INTER_CUBIC)


sharpen = lambda a, amt=0.35, s=1.6: a + amt * (a - cv2.GaussianBlur(a, (0, 0), s))


def reframe(src, m):
    (xa, ya), (xb, yb), s = m["a"], m["b"], m["scale"]
    return cv2.warpAffine(src, np.float32([[s, 0, xb - s * xa], [0, s, yb - s * ya]]), (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)


pics = {}
for nm, s in c["sets"].items():
    print(nm)
    ref = cv2.resize(R(s["reference"]), (W, H), interpolation=cv2.INTER_CUBIC)
    hole = cv2.resize(imread(P(root, "ref", "hole_%s.png" % nm), 0), (W, H)) > 60
    a = sharpen(relight(register(R(s["full"]), ref, "full"), ref, hole))
    pics[nm + ":full"] = a
    e = np.abs(cv2.GaussianBlur(a, (0, 0), 4) - cv2.GaussianBlur(ref, (0, 0), 4)).mean(axis=2)[~hole].mean()
    print("   difference to the reference outside the performers: %.2f / 255%s" % (e, "" if e < 2 else "   <-- CHECK"))
    if s.get("empty"):
        b = register(R(s["empty"]), a, "empty")
        d = np.abs(cv2.GaussianBlur(b, (0, 0), 8) - cv2.GaussianBlur(a, (0, 0), 8)).max(axis=2)
        pics[nm + ":empty"] = sharpen(relight(b, a, cv2.dilate((d > 22).astype(np.uint8), np.ones((61, 61)))))
        save(nm + "_empty", pics[nm + ":empty"])


def pic(key):
    if key not in pics:
        pics[key] = R(key[5:])          # "file:relative/path.png"
    return pics[key]


masks = {}
for f in c.get("foreground", []):
    full, bg = pic(f["set"] + ":full"), pic(f["set"] + ":empty")
    yy, xx = np.mgrid[0:H, 0:W]
    hsv = cv2.cvtColor(np.clip(full, 0, 255).astype(np.uint8), cv2.COLOR_BGR2HSV)
    diff = np.abs(cv2.GaussianBlur(full, (0, 0), 2) - cv2.GaussianBlur(bg, (0, 0), 2)).max(axis=2)
    box = lambda r: (xx >= r[0]) & (yy >= r[1]) & (xx < r[2]) & (yy < r[3])

    def hue(rs):
        m = np.zeros((H, W), bool)
        for h0, h1, s0, s1, v0 in rs:
            hm = (hsv[..., 0] >= h0) & (hsv[..., 0] <= h1) if h0 <= h1 else (hsv[..., 0] >= h0) | (hsv[..., 0] <= h1)
            m |= hm & (hsv[..., 1] >= s0) & (hsv[..., 1] <= s1) & (hsv[..., 2] >= v0)
        return m
    clu = np.zeros((H, W), bool)
    keep = np.zeros((H, W), np.uint8)
    for z in f.get("sharp", []):
        clu |= box(z["rect"])
        keep |= (box(z["rect"]) & ~hue(z["not_colours"]) & (diff > z.get("min_diff", 16))).astype(np.uint8)
    keep = cv2.morphologyEx(cv2.morphologyEx(keep, cv2.MORPH_CLOSE, np.ones((9, 9))), cv2.MORPH_OPEN, np.ones((5, 5)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(keep)
    for i in range(1, n):
        if st[i, 4] <= 4000:
            keep[lab == i] = 0
    n, lab, st, _ = cv2.connectedComponentsWithStats(1 - keep)
    for i in range(1, n):
        if st[i, 4] < 350:
            keep[lab == i] = 1
    for poly in f.get("add_polygons", []):
        cv2.fillPoly(keep, [np.array(poly, np.int32)], 1)
    sharp = cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 1.3)
    soft = np.zeros((H, W), np.uint8)
    if f.get("soft"):
        q = f["soft"]
        dp = P(root, "work", "depth", q["depth"] + ".npz")
        m = np.zeros((H, W), bool)
        if os.path.exists(dp):
            d = cv2.resize(np.load(dp)["depth"], (W, H))
            m = d < np.median(d[box(q["depth_ref_rect"])]) * q["depth_ratio"]
        z = np.zeros((H, W), bool)
        for r in q["diff_zones"]:
            z |= box(r)
        m |= (diff > 40) & z & ~clu & ~hue(q["not_colours"])
        z[:] = False
        for r in q["zones"]:
            z |= box(r)
        soft = cv2.morphologyEx(cv2.morphologyEx((m & z).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((25, 25))), cv2.MORPH_OPEN, np.ones((25, 25)))
    sf = cv2.GaussianBlur(soft.astype(np.float32), (0, 0), 11)
    masks[f["name"]] = soft
    save(f["name"], full, np.maximum(sharp, sf))
    for v in f.get("variants", []):          # e.g. without the blurred flowers that would cover the performer
        save(v["name"], full, np.maximum(sharp, sf * box(v["soft_only_in"])))

for s in c["sources"]:
    a = pic(s["from"]).copy()
    if a.shape[:2] != (H, W) and "map" not in s:
        a = cv2.resize(a, (W, H), interpolation=cv2.INTER_CUBIC)
    if "erase_soft" in s:                    # take the foreground away again in the background plate of that shot
        e = s["erase_soft"]
        yy, xx = np.mgrid[0:H, 0:W]
        r = e["rect"]
        w = masks[e["foreground"]] * ((xx >= r[0]) & (yy >= r[1]) & (xx < r[2]) & (yy < r[3]))
        w = cv2.GaussianBlur(cv2.dilate(w.astype(np.uint8), np.ones((71, 71))).astype(np.float32), (0, 0), 14)[..., None]
        a = a * (1 - w) + pic(e["use"]) * w
    for sh in s.get("shadows", []):          # soft contact shadow on the floor
        m = np.zeros((H, W), np.float32)
        cv2.fillPoly(m, [np.array(sh["polygon"], np.int32)], 1)
        a = a * (1 - cv2.GaussianBlur(m, (0, 0), sh["blur"])[..., None] * sh["strength"] * np.array(sh.get("tint_bgr", [1, 1, 1])))
    if "map" in s:
        a = reframe(a, s["map"])
    if "sharpen" in s:
        a = sharpen(a, *s["sharpen"])
    save(s["name"], a)
print("sources written to gen/src")
