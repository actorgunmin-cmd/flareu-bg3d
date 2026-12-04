# Puts the measured stage block into the saved H01 town set (the same change as the CAMN == "H01" branch in town3d.py,
# review 12-04) without rebuilding the rest of the town: materials, collections and ray visibility of the old block are kept.
#   blender -b out/sets/TOWN_full3d_H01.blend --python tools/town_h01_block.py -- <project>
# Why: the reference-sized block (1.22 x 1.28 m, near corner at floor_pt(1197, 1322)) stood .64 m nearer than the real one, so the
# performers' cut line floated over its top and they seemed to come out of the outside of the block. The measured block
# (project.json "block", corner b2s(0, 0)) with its rim fitted to the cut line of the performers in the key (gen/grain/rimfit.py:
# .22 m on the left face side, .14 m on the right face side, top 4 mm higher; the hole then stays within +-2 px of the cut line).
import bpy, bmesh, sys, os, math, json, random
from mathutils import Vector, Matrix
a = sys.argv[sys.argv.index("--") + 1:]
ROOT = a[0]
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pc
from pc import *

C.W, C.H, C.F, C.P = 2400, 1350, 2827.3 * .625, math.radians(2.7408)       # = setup() of town3d.py, without clearing the file
C.POS = Vector((0, 0, 1.1047))
C.FW = Vector((0, math.cos(C.P), math.sin(C.P)))
C.UP = Vector((0, -math.sin(C.P), math.cos(C.P)))
C.RT = Vector((1, 0, 0))
C.sc = bpy.context.scene
C.col = {c.name: c for c in bpy.data.collections}
PAPER.update(fibre=.55, tooth=1.0, mottle=.8, scale=1.0, spec=.08, clamp=2.5, light_tree=False)

pr = json.load(open(os.path.join(ROOT, "project.json"), encoding="utf-8"))
bk, cH = pr["block"], pr["cameras"]["H01"]
rot = math.pi / 2 - cH["yaw"]


def b2s(x, y):
    dx, dy = x - cH["pos"][0], y - cH["pos"][1]
    return Vector((math.cos(rot) * dx - math.sin(rot) * dy, math.sin(rot) * dx + math.cos(rot) * dy, 0))


class VP:                               # as in town3d.py
    def __init__(s, A, B):
        s.A = Vector((A.x, A.y, 0))
        d = Vector((B.x - A.x, B.y - A.y, 0))
        s.L = d.length
        s.u = d.normalized()
        s.n = Vector((s.u.y, -s.u.x, 0))
        if s.n.dot(C.POS - s.A) < 0:
            s.n = -s.n

    def hit(s, x, y, out=0.0):
        r = ray(x, y)
        t = (s.A + s.n * out - C.POS).dot(s.n) / r.dot(s.n)
        return C.POS + r * t

    def uz(s, x, y, out=0.0):
        p = s.hit(x, y, out)
        return (p - s.A).dot(s.u), p.z

    def P(s, u, z, o=0.0):
        return s.A + s.u * u + s.n * o + UPZ * z


def wcard(name, vp, pts, o0, o1, mat, co, bev=.003):
    q = [vp.uz(*p, out=(o0 + o1) / 2) for p in pts]
    bm = bmesh.new()
    f = [bm.verts.new(vp.P(u, z, o1)) for u, z in q]
    b = [bm.verts.new(vp.P(u, z, o0)) for u, z in q]
    bm.faces.new(f)
    bm.faces.new(list(reversed(b)))
    for i in range(len(q)):
        j = (i + 1) % len(q)
        bm.faces.new((f[i], b[i], b[j], f[j]))
    ob = obj(name, bm, co, [mat])
    if bev:
        bevel(ob, bev, 3, 45)
    return ob


old = {}
for o in list(bpy.data.objects):
    if o.name.startswith(("Block_", "Banner")):
        old[o.name] = dict(mats=[s_.material for s_ in o.material_slots], cols=[c.name for c in o.users_collection],
                           vis=(o.visible_camera, o.visible_shadow, o.visible_diffuse, o.visible_glossy, o.visible_transmission, o.hide_render))
        bpy.data.objects.remove(o, do_unlink=True)
print("OLD BLOCK", len(old), sorted(old)[:4])
HERO = bpy.data.collections["70_HERO"]
CAPT = .100
K, BA, BB = b2s(0, 0), bk["a"], bk["b"]
random.seed(5)
brick_box("Block", K, math.degrees(rot), BA, BB, 1.0 - CAPT, (.50, .18, .006, .004), "#e2cab6", "#8f7664", (CAPT + .004, bk["overhang"], (.22, .14, .14), .42, "#d8bfab"), HERO, inner="#a58c78")
fr = VP(K, K + Vector((math.cos(rot), math.sin(rot), 0)) * BA)
wcard("Banner", fr, [(1328, 868), (1442, 864), (1446, 1092), (1392, 1018), (1332, 1107)], .006, .020, paper("#cb827c", emboss=.12), HERO, .003)
bn_ = bpy.data.objects["Banner"]                     # hangs from under the cap (as in town3d.hang_banner, review 12-04 evening)
bpy.context.view_layer.update()
bn_.location.z += (1.0 - CAPT) + .010 - max((bn_.matrix_world @ v.co).z for v in bn_.data.vertices)
ref = old.get("Block_core")
for o in list(bpy.data.objects):
    if not o.name.startswith(("Block_", "Banner")):
        continue
    r = old.get(o.name, ref)
    if o.name not in old:
        print("NEW PIECE (light links copied from Block_core)", o.name)
    elif len(r["mats"]) == len(o.material_slots):
        for s_, m in zip(o.material_slots, r["mats"]):
            s_.material = m
    for cn in r["cols"]:
        if cn not in [c.name for c in o.users_collection]:
            bpy.data.collections[cn].objects.link(o)
    o.visible_camera, o.visible_shadow, o.visible_diffuse, o.visible_glossy, o.visible_transmission, o.hide_render = r["vis"]
print("H01 BLOCK measured corner", tuple(round(c, 3) for c in K), "size", round(BA, 3), round(BB, 3), "rim .22/.14, top 1.004")
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath, compress=True)
print("SAVED", bpy.data.filepath)
