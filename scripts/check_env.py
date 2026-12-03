# What is available on this machine. Installs and downloads nothing.  python check_env.py
import importlib.util as u, os, shutil, sys, glob

ok = lambda b: "OK  " if b else "MISS"
print("python", sys.version.split()[0])
for m, why in (("numpy", "all"), ("cv2", "plates, QC"), ("scipy", "block picture"), ("torch", "masks, depth (GPU)"), ("torchvision", "person masks"),
               ("utils3d", "MoGe")):
    print(ok(u.find_spec(m)), m, "-", why)
bl = os.environ.get("BLENDER") or shutil.which("blender")
if not bl:
    hits = glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Programs\Blender Foundation\*\blender.exe")) + glob.glob(r"C:\Program Files\Blender Foundation\*\blender.exe")
    bl = hits[-1] if hits else None
print(ok(bl), "Blender 5.x -", bl or "set BLENDER=<path to blender.exe>")
ae = sorted(glob.glob(r"C:\Program Files\Adobe\Adobe After Effects *\Support Files\AfterFX.exe"))
print(ok(ae), "After Effects -", ae[-1] if ae else "")
print(ok(os.environ.get("MOGE_REPO") and os.path.isdir(os.environ["MOGE_REPO"])), "MOGE_REPO (folder that contains the `moge` package)")
print(ok(os.environ.get("MOGE_WEIGHTS") and os.path.isfile(os.environ["MOGE_WEIGHTS"])), "MOGE_WEIGHTS (model.pt)")
w = os.path.expanduser("~/.cache/torch/hub/checkpoints/maskrcnn_resnet50_fpn_v2_coco-73cbd019.pth")
print(ok(os.path.exists(w)), "Mask R-CNN weights (else: draw polygons in scene.json > sets > person_polygons)")
