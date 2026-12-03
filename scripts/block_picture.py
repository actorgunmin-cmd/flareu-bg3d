# Fits a generated picture of the block exactly onto the solved block (corner to corner per face) and fills the surroundings
# with the nearest face colour, so no background can bleed in at the edges.   python block_picture.py <project_dir>
# scene.json > block_pictures: raw picture, output, view it was drawn for, its own measured corners (same names as the solve)
import math
import numpy as np, cv2
from scipy import ndimage
import bgcfg
from bgcfg import P, imread, imwrite

root, _ = bgcfg.args()
c = bgcfg.load(root)
W, H = c["size"]
S = c["_solve"]
A, B, HB, T, O = S["a"], S["b"], S["body_h"], S["cap_t"], S["overhang"]
PTS = dict(BL=(0, B, 0), BC=(0, 0, 0), BR=(A, 0, 0), bl=(0, B, HB), bc=(0, 0, HB), br=(A, 0, HB), KL=(-O, B + O, HB), KC=(-O, -O, HB),
           KR=(A + O, -O, HB), TL=(-O, B + O, HB + T), TC=(-O, -O, HB + T), TR=(A + O, -O, HB + T))
for q in c.get("block_pictures", []):
    v = S["views"][q["view"]]
    y, p = v["yaw"], v["pitch"]
    F = np.array([math.cos(y) * math.cos(p), math.sin(y) * math.cos(p), math.sin(p)])
    Rt = np.array([math.sin(y), -math.cos(y), 0])
    U = np.cross(Rt, F)

    def pr(X):
        d = np.array(X, float) - np.array(v["pos"])
        return W / 2 + v["f_px"] * (d @ Rt) / (d @ F), H / 2 - v["f_px"] * (d @ U) / (d @ F)
    G = {k: pr(X) for k, X in PTS.items()}
    a = imread(P(root, q["raw"])).astype(np.float32)
    if q.get("slab_tint_bgr"):              # pull the near-white slab to the reference's cream
        h = cv2.cvtColor(a.astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.float32)
        w = cv2.GaussianBlur(np.clip((60 - h[..., 1]) / 30, 0, 1) * np.clip((h[..., 2] - 120) / 40, 0, 1), (0, 0), 3)[..., None]
        a = a * (1 - w) + a * np.array(q["slab_tint_bgr"]) * w
    out, known = np.zeros_like(a), np.zeros((H, W), np.uint8)
    for face in (("bl", "bc", "BC", "BL"), ("bc", "br", "BR", "BC"), ("TL", "TC", "KC", "KL"), ("TC", "TR", "KR", "KC")):
        M = cv2.getPerspectiveTransform(np.float32([q["corners"][k] for k in face]), np.float32([G[k] for k in face]))
        wi = cv2.warpPerspective(a, M, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
        m = np.zeros((H, W), np.uint8)
        cv2.fillConvexPoly(m, np.int32(np.round([G[k] for k in face])), 1)
        out[m > 0] = wi[m > 0]
        known |= m
    idx = ndimage.distance_transform_edt(known == 0, return_distances=False, return_indices=True)
    imwrite(P(root, q["out"]), np.clip(out[idx[0], idx[1]], 0, 255).astype(np.uint8))
    print(q["out"], {k: [round(t) for t in G[k]] for k in ("BL", "BC", "BR", "TC")})
