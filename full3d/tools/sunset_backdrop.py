# Wide backdrop from the sky/sea picture: covers -900..3000 x -360..1420 of the 2400x1350 reference space.
# The middle 2400x1350 is the picture itself; outside it is continued by mirroring (seen only at the edges of the close-ups).
import sys, os
import numpy as np, cv2
root = sys.argv[1]
a = cv2.imdecode(np.fromfile(os.path.join(root, "gen", "ai2", "sunset_sky2.png"), np.uint8), cv2.IMREAD_COLOR)
K = 1.6                      # backdrop pixels per reference pixel (= the 4K plate)
a = cv2.resize(a, (int(2400 * K), int(1350 * K)), interpolation=cv2.INTER_AREA if a.shape[1] > 3840 else cv2.INTER_LANCZOS4)
# quiet the fine AI grain in the smooth parts, keep edges
f = a.astype(np.float32)
g = cv2.bilateralFilter(f, 9, 10, 5)
d = cv2.GaussianBlur(np.abs(f - cv2.GaussianBlur(f, (0, 0), 6)).mean(2), (0, 0), 12)
w = np.clip((d - 1.2) / 3.0, 0, 1)[..., None]
f = f * w + g * (1 - w)
# outward: smooth mirror with a growing horizontal blur so nothing reads as a reflection
L, R, T, B = int(900 * K), int(600 * K), int(360 * K), int(70 * K)
o = cv2.copyMakeBorder(f, T, B, L, R, cv2.BORDER_REFLECT_101)
# the close-up that looks up higher: the sky part stretched upwards instead of mirrored (rows 0..440 -> -150..440)
top_, cut = int(150 * K), int(440 * K)
sk = cv2.resize(f[:cut], (f.shape[1], cut + top_), interpolation=cv2.INTER_CUBIC)
f2 = np.concatenate([sk, f[cut:]], 0)
o2 = cv2.copyMakeBorder(f2, T - top_, B, L, R, cv2.BORDER_REFLECT_101)
o2 = np.clip(o2 * 257 + np.random.default_rng(2).normal(0, 90, o2.shape), 0, 65535).astype(np.uint16)
cv2.imencode(".png", o2)[1].tofile(os.path.join(root, "gen", "tex", "sunset_backdrop_tall.png"))
# dither against banding, 16 bit
rng = np.random.default_rng(1)
o = np.clip(o * 257 + rng.normal(0, 90, o.shape), 0, 65535).astype(np.uint16)
cv2.imencode(".png", o)[1].tofile(os.path.join(root, "gen", "tex", "sunset_backdrop.png"))
print(o.shape)
