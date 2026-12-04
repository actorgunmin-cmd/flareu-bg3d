# what is under these picture points?  blender -b x.blend --python tools/pick.py -- W H x,y x,y ...
import bpy, sys, math
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
W, H = float(a[0]), float(a[1])
sc = bpy.context.scene
import os; _n = os.path.splitext(os.path.basename(bpy.data.filepath))[0].split("_")[-1]; cam = next(o for o in bpy.data.objects if o.type == "CAMERA" and _n in o.name)
dg = bpy.context.evaluated_depsgraph_get()
f = cam.data.lens / 36 * W
for t in a[2:]:
    x, y = map(float, t.split(","))
    d = cam.matrix_world.to_3x3() @ Vector(((x - W / 2) / f, -(y - H / 2) / f, -1)).normalized()
    o = cam.matrix_world.translation.copy()
    out = []
    for _ in range(3):
        ok, loc, n, i, ob, m = sc.ray_cast(dg, o, d)
        if not ok:
            break
        out.append("%s@%.2f" % (ob.name, (loc - cam.matrix_world.translation).length) + ("(hidden)" if ob.hide_render else ""))
        o = loc + d * 0.002
    print("PICK", t, " | ".join(out))
