# Numbers that decide pass / fail, so that every artist checks the same thing.   python qc.py <project_dir>
#  1  does the background keep its colour inside every shot (first / middle / last proof frame)
#  2  same-angle shots: After Effects output against the reference still
#  3  look numbers of the finished plates against look_targets in scene.json
import os, glob
import numpy as np, cv2
import bgcfg
from bgcfg import P, imread

root, _ = bgcfg.args()
c = bgcfg.load(root)
d = P(root, "work", "ae_check")
fr = lambda s, k: cv2.resize(imread(os.path.join(d, "%s_%s.png" % (s, k))), (1920, 1080), interpolation=cv2.INTER_AREA).astype(np.float32)
shots = sorted({os.path.basename(f)[:-6] for f in glob.glob(os.path.join(d, "*_a.png"))})
print("1. colour inside each shot")
for s in shots:
    A, B, C = fr(s, "a"), fr(s, "b"), fr(s, "c")
    v = []
    for fx, fy in ((.03, .05), (.97, .05), (.03, .5), (.97, .5), (.5, .04), (.25, .05), (.75, .05), (.03, .93), (.97, .93)):
        y, x = max(int(fy * 1080) - 10, 0), max(int(fx * 1920) - 10, 0)
        m = [q[y:y + 20, x:x + 20].reshape(-1, 3).mean(axis=0) for q in (A, B, C)]
        v.append(max(np.abs(m[0] - m[1]).max(), np.abs(m[1] - m[2]).max(), np.abs(m[0] - m[2]).max()))
    w = sorted(v)[3]          # the four steadiest of nine patches are background; moving performers disturb the rest
    print("   %s  %.1f/255  %s" % (s, w, "OK" if w < 2 else "LOOK AT THE FRAMES (performer covering the patches, or a real jump)"))
print("2. against the reference")
for s, st in c.get("qc", {}).get("same_angle", {}).items():
    if s not in shots:
        continue
    f = cv2.resize(imread(P(root, c["sets"][st]["reference"])), (1920, 1080), interpolation=cv2.INTER_AREA).astype(np.float32)
    x0, y0, x1, y1 = c["qc"].get("ignore_rect", [0.29, 0.23, 0.73, 0.89])
    m = np.ones((1080, 1920), bool)
    m[int(y0 * 1080):int(y1 * 1080), int(x0 * 1920):int(x1 * 1920)] = False
    g = lambda q: cv2.GaussianBlur(q, (0, 0), 5)
    e = np.abs(g(fr(s, "c")) - g(f)).mean(axis=2)[m].mean()
    print("   %s  %.1f/255  %s" % (s, e, "OK" if e < 3 else "CHECK"))
print("3. look of the plates (L* 1/50/99 %, mean chroma, fine detail)")
for nm in c["plates"]:
    p = P(root, c["ae"]["plates_dir"], nm + ".png")
    if not os.path.exists(p):
        continue
    a = imread(p)
    lab = cv2.cvtColor(cv2.resize(a, (1920, 1080), interpolation=cv2.INTER_AREA).astype(np.float32) / 255, cv2.COLOR_BGR2Lab)
    L, C = lab[..., 0], np.hypot(lab[..., 1], lab[..., 2])
    g = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY).astype(np.float32)
    st = [np.percentile(L, 1), np.percentile(L, 50), np.percentile(L, 99), C.mean(), np.abs(g - cv2.GaussianBlur(g, (0, 0), 2)).mean()]
    t = c.get("look_targets", {}).get(c["plates"][nm].get("set", ""))
    bad = [n for n, x, r in zip(("black", "mid", "white", "chroma"), st, (t["L_p1"], t["L_p50"], t["L_p99"], t["chroma"])) if not r[0] <= x <= r[1]] if t else []
    print("   %-16s %5.1f %5.1f %5.1f  %5.1f  %4.2f  %s" % (nm, *st, "OK" if not bad else "outside target: " + ", ".join(bad)))
