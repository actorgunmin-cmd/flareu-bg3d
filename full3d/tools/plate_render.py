# Renders one camera of a saved set: sharp plate, plate with the lens depth of field, depth map. Adds the ground growth of that set first.
#   blender -b out/sets/<SET>.blend --python tools/plate_render.py -- <project> <outdir> <plate> <camera> <focus m> <f-number> <percent> <samples> [BG,DOF,Z]
import bpy, sys, os, math, random
a = sys.argv[sys.argv.index("--") + 1:]
ROOT, OUTD, NAME, CAM, ZF, N, PCT, SMP = a[0], a[1], a[2], a[3], float(a[4]), float(a[5]), int(a[6]), int(a[7])
WHAT = (a[8] if len(a) > 8 else "BG,DOF,Z").split(",")
sys.path.insert(0, os.path.join(ROOT, "tools"))
from mathutils import Vector, Matrix
import pc
from pc import PAPER, render, depth_map, coll
import ground as G

sc = bpy.context.scene
pc.C.sc = sc
pc.C.col = {c.name: c for c in bpy.data.collections}
cam = bpy.data.objects["CAM_" + CAM]
random.seed(5)
new0 = set(o.name for o in bpy.data.objects)
SUNSET = NAME.startswith("BG_G")
if SUNSET:
    PAPER.update(clamp=3.0, light_tree=False)
    for o in bpy.data.collections["50_BLOCK"].objects:
        o.hide_render = CAM != "G08"
else:
    PAPER.update(fibre=.55, tooth=1.0, mottle=.8, scale=1.0, spec=.08, clamp=2.5, light_tree=False)


def fallen(x, y, rx, ry, n, co, rnd, cols, size, shape="leaf"):
    """loose leaves that have dropped on the floor: each lies flat, slightly curled"""
    import bmesh
    for i in range(n):
        p, r = G._in(rnd, x, y, rx, ry, 0, 0, 1)
        L = rnd.uniform(*size)
        bm = bmesh.new()
        prof = (lambda t: 0.0 if t >= 1 or t <= 0 else math.sin(math.pi * t ** .8) ** .9)
        pc.blade_mesh(bm, Matrix.Rotation(rnd.uniform(-.18, .18), 4, 'X') @ Matrix.Rotation(rnd.uniform(-.2, .2), 4, 'Y'), L, L * rnd.uniform(.5, .66), prof, rows=18, cols=3, crease=.16, curl=.12)
        hx = rnd.choice(cols)
        o = pc.obj("FallenLeaf", bm, co, [pc.paper(hx, thin=.1), pc.paper(pc.mixhex(hx, "#ffffff", .15))], loc=Vector((0, 0, 0)))
        o.location = (p.x, p.y, .006)
        o.rotation_euler = (0, 0, rnd.uniform(0, 6.3))
        pc.solid(o, .0012)


if NAME == "BG_H01":            # every plant of the plaza grows out of a little soil
    co = coll("60_PLANTS")
    SOIL = dict(top="#b3917d", mid="#9c7c6b", crumb=("#8b6d60", "#c4a695", "#7c6156", "#a98a7a"))
    GR = ("#8f9078", "#a3a288", "#7f8069", "#97987e")
    G.SOIL.update(SOIL)
    bases = {}
    for o in list(bpy.data.objects):
        if o.type == 'CURVE' and "_stem0" in o.name and o.name.split("_")[0][:4] in ("Vine", "Hero"):
            sp_ = o.data.splines[0]
            pts = sp_.bezier_points if sp_.type == 'BEZIER' else sp_.points
            q = o.matrix_world @ pts[0].co.to_3d()
            if q.z < .2:
                bases[o.name] = q
            if .004 < q.z < .12 and not o.name.startswith("VineHR"):          # the stem reaches down into the soil
                dz = -.015 - q.z
                pts[0].co.z += dz
                if sp_.type == 'BEZIER':
                    pts[0].handle_left.z += dz
                    pts[0].handle_right.z += dz
    for i, (n, q) in enumerate(sorted(bases.items())):
        rnd = random.Random(900 + i)
        far = min(1.5, max(1.0, q.y / 5.0))
        rx = rnd.uniform(.14, .20) * far
        z0 = .0 if not n.startswith("VineHR") else q.z - .012
        G.bed("HSoil_" + n, q.x + rnd.uniform(-.02, .02), q.y - .02, rx, rx * rnd.uniform(.42, .55), co, 910 + i, h=.016 * far, grass=5, blades=(3, 5), gh=(.03 * far, .085 * far), crumb=34, soil=SOIL,
              cols=GR if not n.startswith(("HeroB", "HeroA")) else ("#d9bba5", "#c9ad97", "#a3a288"), z0=z0, second=rnd.random() < .6, size=(.004 * far, .011 * far))
        fallen(q.x, q.y - .05, rx * 1.5, rx * .9, rnd.choice((0, 1, 2)), co, rnd, GR, (.035, .06))
    # corner of the block and foot of the walls: a few blades. The first three were placed at the reference-sized block (near floor
    # corner K0); they follow the block that is in the set now (its near corner found from the cap: centre - half sizes)
    cp_ = next(o for o in bpy.data.objects if o.name.startswith("Block_cap"))
    R_ = cp_.matrix_world.to_3x3()
    u_, v_ = R_ @ Vector((1, 0, 0)), R_ @ Vector((0, 1, 0))
    hx_ = max(p.co.x for p in cp_.data.vertices) - .09896
    hy_ = max(p.co.y for p in cp_.data.vertices) - .09896
    Kn_ = cp_.matrix_world.translation - u_ * hx_ - v_ * hy_
    dK_ = (Kn_.x + .0059, Kn_.y - 3.5318)
    print("BLOCK corner", round(Kn_.x, 3), round(Kn_.y, 3), "beds moved by", tuple(round(c, 3) for c in dK_))
    for i, (x, y, w) in enumerate(((-.63, 4.36, .10), (.30, 3.80, .08), (.82, 4.05, .09), (-2.62, 5.52, .12), (-1.75, 6.3, .12), (2.30, 8.9, .16), (2.92, 5.2, .10))):
        if i < 3:
            x, y = x + dK_[0], y + dK_[1]
        rnd = random.Random(950 + i)
        G.bed("HLoose_%d" % i, x, y, w, w * .5, co, 960 + i, h=.008, grass=3, blades=(3, 4), gh=(.03, .07), crumb=14, soil=SOIL, cols=GR, second=False)
    G.floor_dust(bpy.data.objects["Floor"], "#9d7f70", .5)
    for o in bpy.data.objects:
        if o.name not in new0 and o.type == 'MESH':
            for n in (("LL_right", "LL_notfloor") if o.location.x > 2.9 and o.location.y < 9 else ("LL_left", "LL_notfloor")):
                bpy.data.collections[n].objects.link(o)
if NAME == "BG_G01_G05_G08":    # the roof terrace: dropped leaves and petals under the ivy, grit and small growth in the cracks and at the pots
    co = coll("60_PLANTS")
    SOIL = dict(top="#a97a5c", mid="#8c6148", crumb=("#8c6148", "#b98a68", "#6f4c3a", "#c79a78"))
    GR = ("#6d7a3e", "#7f8a48", "#5d6a38", "#8a9450")
    G.SOIL.update(SOIL)
    rnd = random.Random(31)
    for x, y, rx, ry, n in ((1.75, 4.10, .34, .30, 13), (1.72, 3.30, .22, .36, 8), (-2.95, 5.20, .30, .18, 9), (-2.45, 5.30, .30, .16, 5), (.95, 4.6, .5, .4, 3)):
        fallen(x, y, rx, ry, n, co, rnd, ("#57632f", "#6a7438", "#7d7a3a", "#8d5a3a"), (.035, .07))
    for x, y, rx, ry, n in ((1.78, 3.95, .34, .30, 8), (-2.9, 5.15, .34, .20, 6)):
        G.petals(x, y, rx, ry, n, co, rnd, ("#d98a86", "#e7a49a", "#c97478"), size=(.028, .045))
    for i, (x, y, w, g) in enumerate(((-3.42, 5.40, .16, 4), (-3.10, 5.62, .13, 4), (-2.72, 5.95, .16, 4), (1.80, 4.22, .18, 5), (1.76, 3.42, .14, 4), (-2.35, 6.18, .14, 3))):
        G.bed("TGrit_%d" % i, x, y, w, w * .5, co, 970 + i, h=.008, grass=g, blades=(3, 5), gh=(.03, .08), crumb=24, soil=SOIL, cols=GR, second=False, size=(.004, .010))
    for o in [o for o in bpy.data.objects if o.name.startswith("Crack")]:
        vs = [o.matrix_world @ v.co for v in o.data.vertices]
        for k in (.18, .46, .74):
            q = vs[int(k * (len(vs) - 1))]
            G.tuft(Vector((q.x, q.y, 0)), rnd.randint(3, 4), .025, .06, co, rnd, GR)
            G.crumbs("CrackGrit", q.x, q.y, .10, .05, 10, co, rnd, r0=0, h=.0, size=(.003, .008), cols=SOIL["crumb"])
    G.floor_dust(bpy.data.objects["Floor"], "#a06a4c", .42)
    for o in bpy.data.objects:
        if o.name not in new0 and o.type == 'MESH':
            for n in ("LL_main", "LL_key_blockers"):
                bpy.data.collections[n].objects.link(o)
bpy.context.view_layer.update()
d = cam.data.dof
d.focus_object, d.focus_distance, d.aperture_fstop = None, ZF, N
d.aperture_blades = 0
if "BG" in WHAT:
    os.environ["FLU_DOF"] = "0"
    render(os.path.join(OUTD, NAME + ".png"), cam, PCT, SMP)
if "DOF" in WHAT:
    os.environ["FLU_DOF"] = "1"
    render(os.path.join(OUTD, NAME.replace("BG_", "DOF_") + ".png"), cam, PCT, SMP)
if "Z" in WHAT:
    depth_map(os.path.join(OUTD, NAME.replace("BG_", "Z_") + ".png"), cam, ZF, PCT)