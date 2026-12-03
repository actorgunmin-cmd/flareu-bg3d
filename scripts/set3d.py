# 3D set of every camera set-up, rendered with Cycles (final quality) and saved as .blend.
#  - the source picture lies on a real depth surface seen from the solved camera (about 1.3 M points)
#  - the stage block is modelled at its measured size where the shot needs it
#  - physically based depth of field, focused at the performer
# Run: blender -b --python set3d.py -- <project_dir> [samples=256] [plate,plate|*] [percent=100] [out_dir=gen/final]
import bpy, bmesh, sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from mathutils import Vector, Matrix
import bgcfg
from bgcfg import P

root, a = bgcfg.args()
c = bgcfg.load(root)
SMP = int(a[0]) if len(a) > 0 else 256
ONLY = a[1].split(",") if len(a) > 1 and a[1] != "*" else None
PCT = int(a[2]) if len(a) > 2 else 100
OUT = os.path.abspath(a[3]) if len(a) > 3 else P(root, "gen", "final")
SOL = c["_solve"]
V = SOL["views"] if SOL else {}
W, H = c["size"]


def lin(h):
    o = []
    for i in (1, 3, 5):
        x = int(h[i:i + 2], 16) / 255
        o.append(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4)
    return o + [1]


def new_mat(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    return m, m.node_tree


def pic_mat(name, path):
    """unlit: the light is already in the picture, so Cycles must not light it twice"""
    m, nt = new_mat(name)
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL':
            nt.nodes.remove(n)
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    em, ti, uv = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeTexCoord")
    ti.image = bpy.data.images.load(path, check_existing=True)
    ti.interpolation, ti.extension = 'Cubic', 'MIRROR'
    nt.links.new(uv.outputs["UV"], ti.inputs[0])
    nt.links.new(ti.outputs["Color"], em.inputs[0])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def card_mat(name, hexs):
    """lit, matte, slightly rough card / plaster for faces no picture covers"""
    m, nt = new_mat(name)
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs["Roughness"].default_value, b.inputs["Specular IOR Level"].default_value = 0.95, 0.05
    tc, n1, n2, bp, hs, mr = (nt.nodes.new("ShaderNode" + t) for t in ("TexCoord", "TexNoise", "TexNoise", "Bump", "HueSaturation", "MapRange"))
    n1.inputs["Scale"].default_value, n1.inputs["Detail"].default_value, n1.inputs["Roughness"].default_value = 16, 9, 0.7
    n2.inputs["Scale"].default_value, n2.inputs["Detail"].default_value = 3, 3
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = 0.55, 0.012
    hs.inputs["Color"].default_value = lin(hexs)
    mr.inputs[3].default_value, mr.inputs[4].default_value = 0.9, 1.08
    for q in (n1, n2):
        nt.links.new(tc.outputs["Object"], q.inputs["Vector"])
    nt.links.new(n2.outputs[0], mr.inputs[0])
    nt.links.new(mr.outputs[0], hs.inputs["Value"])
    nt.links.new(hs.outputs[0], b.inputs["Base Color"])
    nt.links.new(n1.outputs[0], bp.inputs["Height"])
    nt.links.new(bp.outputs[0], b.inputs["Normal"])
    return m


def cam_matrix(v):
    return Matrix.Translation(Vector(v["pos"])) @ Matrix.Rotation(v["yaw"] - math.pi / 2, 4, 'Z') @ Matrix.Rotation(math.pi / 2 + v["pitch"], 4, 'X')


def depth_surface(name, src, f, near):
    p = P(root, "work", "depth", src + ".npz")
    if os.path.exists(p):
        d = np.load(p)
        z, mk = d["depth"].astype(np.float64), d["mask"]
        far = np.percentile(z[mk], 99.5)
        z = np.where(mk, np.minimum(z, far), far)
        z = np.minimum(z * near / np.percentile(z[mk], 4), 90.0)
    else:
        print("no depth for", src, "- flat card")
        z = np.full((864, 1536), float(near) * 1.5)
    h, w = z.shape
    pad = 40                                   # a margin outside the frame, so depth of field never sees an edge
    z = np.pad(z, pad, mode="edge")
    hh, ww = z.shape
    uu, vv = np.meshgrid((np.arange(ww) - pad + 0.5) / w, (np.arange(hh) - pad + 0.5) / h)
    co = np.stack([(uu - 0.5) * W / f * z, -(vv - 0.5) * H / f * z, -z], axis=-1).reshape(-1, 3).astype(np.float32)
    idx = np.arange(hh * ww).reshape(hh, ww)
    q = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], axis=-1).reshape(-1, 4)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(co))
    me.vertices.foreach_set("co", co.ravel())
    me.loops.add(q.size)
    me.loops.foreach_set("vertex_index", q.ravel().astype(np.int32))
    me.polygons.add(len(q))
    me.polygons.foreach_set("loop_start", np.arange(0, q.size, 4, dtype=np.int32))
    try:
        me.polygons.foreach_set("loop_total", np.full(len(q), 4, dtype=np.int32))
    except Exception:
        pass
    me.update(calc_edges=True)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.stack([uu, 1 - vv], axis=-1).reshape(-1, 2)[q.ravel()].astype(np.float32).ravel())
    me.validate()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(pic_mat(name, P(root, "gen", "src", src + ".png")))
    return ob


def block(b):
    """measured stage block; faces seen from b.view carry b.picture projected from that camera (no picture = all lit card)"""
    A, B, HB, T, O = SOL["a"], SOL["b"], SOL["body_h"], SOL["cap_t"], SOL["overhang"]
    v = V[b["view"]]
    Mi, f, wall, well = cam_matrix(v).inverted(), v["f_px"], b.get("wall_m", 0.16), b.get("well_m", 0.8)
    quads = []
    ring = lambda o, z: [Vector((-o, -o, z)), Vector((A + o, -o, z)), Vector((A + o, B + o, z)), Vector((-o, B + o, z))]

    def wallq(r0, r1, mi):
        quads.extend((r0[i], r0[(i + 1) % 4], r1[(i + 1) % 4], r1[i], mi) for i in range(4))
    wallq(ring(0, 0), ring(0, HB), 0)
    wallq(ring(O, HB), ring(O, HB + T), 0)
    quads.append((*ring(O, HB), 0))
    wallq(ring(O, HB + T), ring(O - wall, HB + T), 1)
    wallq(ring(O - wall, HB + T), ring(O - wall, HB + T - well), 2)
    quads.append((*ring(O - wall, HB + T - well), 2))
    bm = bmesh.new()
    uvl, N = bm.loops.layers.uv.new("UVMap"), 48
    for p0, p1, p2, p3, mi in quads:
        mi = 1 if mi == 0 and not b.get("picture") else mi
        g = [[bm.verts.new((p0 * (1 - i / N) + p1 * (i / N)) * (1 - j / N) + (p3 * (1 - i / N) + p2 * (i / N)) * (j / N)) for j in range(N + 1)] for i in range(N + 1)]
        for i in range(N):
            for j in range(N):
                fc = bm.faces.new((g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]))
                fc.material_index = mi
                for lp in fc.loops:
                    x = Mi @ lp.vert.co
                    zz = max(-x.z, 0.05)
                    lp[uvl].uv = (0.5 + f * x.x / zz / W, 0.5 + f * x.y / zz / H)
    me = bpy.data.meshes.new("StageBlock")
    bm.to_mesh(me)
    bm.free()
    rim = card_mat("block_rim", b["rim"])
    for m in (pic_mat("block_picture", P(root, b["picture"])) if b.get("picture") else rim, rim, card_mat("block_inside", b["inside"])):
        me.materials.append(m)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("StageBlock", me))


os.makedirs(OUT, exist_ok=True)
os.makedirs(P(root, "work", "sets"), exist_ok=True)
for nm, S in c["plates"].items():
    if ONLY and nm not in ONLY:
        continue
    f = bgcfg.focal(c, S["f"])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("CAM_" + nm)
    cd.sensor_width, cd.sensor_fit, cd.lens, cd.clip_start, cd.clip_end = 36.0, 'HORIZONTAL', f * 36.0 / W, 0.02, 500
    cam = bpy.data.objects.new("CAM_" + nm, cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    b = S.get("block")
    view = S.get("camera") or (b["view"] if b else None)
    M = cam_matrix(V[view]) if view else Matrix.Translation((0, 0, 1.1)) @ Matrix.Rotation(math.pi / 2, 4, 'X')
    cam.matrix_world = M
    if "focus_m" in S:
        cd.dof.use_dof, cd.dof.focus_distance, cd.dof.aperture_fstop, cd.dof.aperture_blades = True, S["focus_m"], S["fstop"], 9
    ob = depth_surface("SET_" + nm, S["src"], f, S["near_m"])
    ob.matrix_world = M
    if b:
        block(b)
        ld = bpy.data.lights.new("KEY", 'SUN')
        ld.energy, ld.angle = b.get("sun_energy", 2.6), math.radians(6)
        lo = bpy.data.objects.new("KEY", ld)
        sc.collection.objects.link(lo)
        lo.rotation_mode = 'QUATERNION'
        lo.rotation_quaternion = (-Vector(b.get("sun_from", (0.5, -0.55, 0.65)))).to_track_quat('-Z', 'Y')
        sc.world, nt = (lambda w: (w, w.node_tree))(bpy.data.worlds.new("W"))
        if nt is None:
            sc.world.use_nodes = True
            nt = sc.world.node_tree
        bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
        bg.inputs[0].default_value, bg.inputs[1].default_value = (1, 0.97, 0.94, 1), 0.6
        ob.visible_shadow = ob.visible_diffuse = False
    r = sc.render
    r.engine = 'CYCLES'
    r.resolution_x, r.resolution_y, r.resolution_percentage, r.dither_intensity = W, H, PCT, 0.0
    sc.cycles.filter_width = 1.0               # default 1.5 softens 4K
    sc.cycles.samples = SMP if "focus_m" in S else max(32, SMP // 4)
    sc.cycles.use_adaptive_sampling = sc.cycles.use_denoising = False      # denoising smears the paper grain
    sc.cycles.max_bounces = 3
    sc.view_settings.view_transform = 'Standard'
    r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = 'PNG', 'RGB', '16'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type != 'CPU'
        sc.cycles.device = 'GPU'
    except Exception as e:
        print("GPU not available, CPU render:", e)
    r.filepath = os.path.join(OUT, nm + ".png")
    bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=P(root, "work", "sets", nm + ".blend"), compress=True)
    print("SET_OK", nm, "%.1fmm" % cd.lens)
