# Shared helpers. A project folder holds scene.json (see templates/scene.json); every path in it is relative to that folder.
import os, sys, json


def args():
    """project dir + remaining arguments, for normal python and for `blender ... -- args`"""
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if not a:
        sys.exit("usage: <script> <project_dir> [...]")
    return os.path.abspath(a[0]), a[1:]


def load(root):
    with open(os.path.join(root, "scene.json"), encoding="utf-8") as f:
        c = json.load(f)
    p = os.path.join(root, "work", "block_solve.json")
    c["_solve"] = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None
    return c


def P(root, *p):
    return os.path.join(root, *p)


def imread(path, flags=1):
    import numpy as np, cv2
    if not os.path.exists(path):
        sys.exit("missing file: " + path)
    return cv2.imdecode(np.fromfile(path, np.uint8), flags)          # unicode paths (Korean folders) on Windows


def imwrite(path, a):
    import cv2
    os.makedirs(os.path.dirname(path), exist_ok=True)
    cv2.imencode(".png", a, [cv2.IMWRITE_PNG_COMPRESSION, 3])[1].tofile(path)


def focal(c, v):
    """number = focal length in plate pixels, or "view:NAME" = the solved camera of that name"""
    return c["_solve"]["views"][v[5:]]["f_px"] if isinstance(v, str) else float(v)
