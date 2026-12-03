# Real depth for every source picture with a local MoGe checkout.   python depth.py <project_dir> [name,name]
# Needs MOGE_REPO (folder containing the `moge` package) and MOGE_WEIGHTS (model.pt). Without depth, set3d.py falls back to a flat card.
import os, sys, math
sys.path.insert(0, os.environ.get("MOGE_REPO", ""))
import numpy as np, cv2, torch
import bgcfg
from bgcfg import P, imread

root, rest = bgcfg.args()
c = bgcfg.load(root)
W, H = c["size"]
only = rest[0].split(",") if rest else None
net = None
for mod in ("moge.model.v2", "moge.model.v1"):
    try:
        net = __import__(mod, fromlist=["MoGeModel"]).MoGeModel.from_pretrained(os.environ["MOGE_WEIGHTS"]).cuda().eval()
        break
    except Exception as e:
        print(mod, "failed:", str(e)[:140])
if net is None:
    sys.exit("MoGe not available - set MOGE_REPO / MOGE_WEIGHTS")
jobs = {}
for nm, p in c["plates"].items():
    jobs[p["src"]] = (P(root, "gen", "src", p["src"] + ".png"), bgcfg.focal(c, p["f"]))
for f in c.get("foreground", []):
    if f.get("soft"):
        jobs[f["soft"]["depth"]] = (P(root, c["sets"][f["set"]]["full"]), bgcfg.focal(c, f["soft"]["f"]))
os.makedirs(P(root, "work", "depth"), exist_ok=True)
for nm, (path, f) in jobs.items():
    if (only and nm not in only) or not os.path.exists(path):
        continue
    im = cv2.resize(imread(path)[..., ::-1], (1536, 1536 * H // W), interpolation=cv2.INTER_AREA)
    with torch.no_grad():
        o = net.infer(torch.from_numpy(im.copy()).permute(2, 0, 1).float().cuda() / 255, fov_x=2 * math.degrees(math.atan(W / 2 / f)))
    d, m = o["depth"].cpu().numpy(), o["mask"].cpu().numpy()
    np.savez_compressed(P(root, "work", "depth", nm + ".npz"), depth=d.astype(np.float32), mask=m)
    print("%-18s valid %.2f  depth %.2f..%.2f" % (nm, m.mean(), *np.percentile(d[m], (1, 99))))
