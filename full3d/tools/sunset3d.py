# Sunset roof terrace, fully modelled (single bricks, worn stone slab, plaster houses, tiles, ivy, roses, cypresses).
# Only the sky / sea / far islands are a picture (backdrop), and the surface scans used inside the materials are AI made.
# blender -b --python tools/sunset3d.py -- <project> <out.png> [pct] [samples] [cam G08|G02|G03] [only-tag]
# Reference pixel space: 2400x1350 (the reference still = the G08 plate at 1:1).
import bpy, bmesh, sys, os, math, random, json
import numpy as np
from mathutils import Vector, Matrix, noise as mnoise
a = sys.argv[sys.argv.index("--") + 1:]
ROOT, OUT = a[0], a[1]
PCT, SMP = int(a[2]) if len(a) > 2 else 50, int(a[3]) if len(a) > 3 else 64
CAMN = a[4] if len(a) > 4 else "G08"
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pc
from pc import *

setup(2400, 1350, 2923.2 * .625, 1.12923, 2.05973)
random.seed(11)
SKY, FAR, MID, TERR, BLOCK, PLANT = (coll(n) for n in ("10_SKY", "20_FAR", "30_MID", "40_TERRACE", "50_BLOCK", "60_PLANTS"))
PAPER.update(clamp=3.0, light_tree=False)
TEX = os.path.join(ROOT, "gen", "tex")
HAZE, HAZED = "#e39a83", 150.0


def atz(x, y, z):
    d = ray(x, y)
    return C.POS + d * ((z - C.POS.z) / d.z)


def P3(p):
    return p if isinstance(p, Vector) else at(*p)


# ------------------------------------------------------------------ materials
_img = {}


def img(n):
    if n not in _img:
        i = bpy.data.images.load(os.path.join(TEX, n + ".png"))
        i.colorspace_settings.name = 'Non-Color'
        _img[n] = i
    return _img[n]


class NT:
    """tiny helper to write shader maths"""
    def __init__(s, m):
        s.nt = m.node_tree
        s.N, s.L = s.nt.nodes.new, s.nt.links.new

    def put(s, sock, v):
        if v is None:
            return
        if isinstance(v, (int, float, tuple, list)):
            sock.default_value = v
        else:
            s.L(v, sock)

    def op(s, o, x, y=None, z=None, clamp=False):
        n = s.N("ShaderNodeMath")
        n.operation, n.use_clamp = o, clamp
        for i, q in enumerate((x, y, z)):
            s.put(n.inputs[i], q)
        return n.outputs[0]

    def mix(s, f, c1, c2, mode='MIX'):
        n = s.N("ShaderNodeMix")
        n.data_type, n.blend_type = 'RGBA', mode
        s.put(n.inputs[0], f)
        s.put(n.inputs[6], c1)
        s.put(n.inputs[7], c2)
        return n.outputs[2]

    def noise(s, vec, scale, detail=3, rough=.55, dist=0.0):
        n = s.N("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = scale, detail, rough
        n.inputs["Distortion"].default_value = dist
        s.L(vec, n.inputs["Vector"])
        return n.outputs[0]

    def ramp(s, x, lo, hi):
        n = s.N("ShaderNodeMapRange")
        n.interpolation_type = 'SMOOTHSTEP'
        s.put(n.inputs[0], x)
        n.inputs[1].default_value, n.inputs[2].default_value = lo, hi
        return n.outputs[0]


def rgba(h):
    return tuple(lin(h)) + (1.0,)


def start(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    t = NT(m)
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    out = next(n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL')
    return m, t, b, out


def finish(m, t, sh, out, haze=1.0):
    """air between the camera and far things"""
    if haze > 0:
        cd = t.N("ShaderNodeCameraData")
        f = t.op('SUBTRACT', 1.0, t.op('POWER', math.e, t.op('MULTIPLY', t.op('MAXIMUM', t.op('SUBTRACT', cd.outputs["View Distance"], 7.0), 0.0), -haze / HAZED)))
        em = t.N("ShaderNodeEmission")
        em.inputs[0].default_value = rgba(HAZE)
        em.inputs[1].default_value = 1.0
        mx = t.N("ShaderNodeMixShader")
        t.L(f, mx.inputs[0])
        t.L(sh, mx.inputs[1])
        t.L(em.outputs[0], mx.inputs[2])
        sh = mx.outputs[0]
    t.L(sh, out.inputs["Surface"])


def scan(t, name, vec, size, seed=0.0):
    mp = t.N("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / size,) * 3
    mp.inputs["Location"].default_value = (seed, seed * .7, seed * 1.3)
    t.L(vec, mp.inputs[0])
    o = []
    for k in ("_d", "_h"):
        n = t.N("ShaderNodeTexImage")
        n.image, n.projection, n.projection_blend, n.interpolation = img(name + k), 'BOX', .35, 'Cubic'
        t.L(mp.outputs[0], n.inputs[0])
        o.append(n.outputs[0])
    return o


_mats = {}


def mat(tex, hexs, size=1.0, bump=1.0, rough=.9, spec=.18, var=.16, sat=1.0, edge=.25, haze=1.0, patch=None, dirt=0.0, det=.6):
    """plaster / clay / stone. colour = hexs on average, detail from the surface scan. patch=(tex,hexs,threshold,scale) = second coat showing through"""
    k = (tex, hexs, size, bump, rough, spec, var, sat, edge, haze, patch, dirt, det)
    if k in _mats:
        return _mats[k]
    m, t, b, out = start("%s_%s" % (tex, hexs.lstrip("#")))
    tc, oi = t.N("ShaderNodeTexCoord"), t.N("ShaderNodeObjectInfo")
    add = t.N("ShaderNodeVectorMath")
    add.operation = 'ADD'
    t.L(tc.outputs["Object"], add.inputs[0])
    sc = t.N("ShaderNodeVectorMath")
    sc.operation = 'SCALE'
    cb = t.N("ShaderNodeCombineXYZ")
    for i in range(3):
        t.put(cb.inputs[i], t.op('MULTIPLY', oi.outputs["Random"], (1.0, 1.7, .6)[i]))
    t.L(cb.outputs[0], sc.inputs[0])
    sc.inputs["Scale"].default_value = 23.0
    t.L(sc.outputs[0], add.inputs[1])
    V = add.outputs[0]
    d, h = scan(t, tex, V, size)
    d = t.mix(det, (.4, .4, .4, 1), d)
    col = t.mix(1.0, d, tuple(c / .4 for c in lin(hexs)) + (1.0,), 'MULTIPLY')
    big, mid = t.noise(V, .7, 4), t.noise(V, 3.1, 5, .62)
    val = t.op('ADD', 1.0, t.op('ADD', t.op('MULTIPLY', t.op('SUBTRACT', big, .5), var * 2.2), t.op('MULTIPLY', t.op('SUBTRACT', mid, .5), var * 1.3)))
    if patch:
        ptex, phex, thr, psc = patch
        d2, h2 = scan(t, ptex, V, size, .37)
        f = t.ramp(t.op('ADD', t.noise(V, psc, 6, .6, .6), t.op('MULTIPLY', t.op('SUBTRACT', h, .5), .10)), thr - .012, thr + .012)
        col = t.mix(f, col, t.mix(1.0, d2, tuple(c / .4 for c in lin(phex)) + (1.0,), 'MULTIPLY'))
        h = t.op('ADD', t.op('MULTIPLY', h, t.op('SUBTRACT', 1.0, f)), t.op('MULTIPLY', t.op('SUBTRACT', h2, .35), f))
    if edge > 0:
        g = t.N("ShaderNodeNewGeometry")
        e = t.ramp(g.outputs["Pointiness"], .505, .56)
        col = t.mix(t.op('MULTIPLY', e, edge), col, rgba(mixhex(hexs, "#ffe6cf", .55)))
        c = t.ramp(g.outputs["Pointiness"], .495, .44)
        col = t.mix(t.op('MULTIPLY', c, .45), col, rgba(mixhex(hexs, "#3a1c12", .5)))
    if dirt > 0:      # splash-back: darker, warmer near the ground
        g = t.N("ShaderNodeNewGeometry")
        sp = t.N("ShaderNodeSeparateXYZ")
        t.L(g.outputs["Position"], sp.inputs[0])
        z = t.op('ADD', sp.outputs[2], t.op('MULTIPLY', t.op('SUBTRACT', mid, .5), .16))
        col = t.mix(t.op('MULTIPLY', t.ramp(z, .20, -.02), dirt), col, rgba(mixhex(hexs, "#6a3d2c", .62)))
    hs = t.N("ShaderNodeHueSaturation")
    hs.inputs["Saturation"].default_value = sat
    t.L(col, hs.inputs["Color"])
    t.L(val, hs.inputs["Value"])
    t.L(hs.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value, b.inputs["Specular IOR Level"].default_value = rough, spec
    fine = t.noise(V, 60, 5, .65)
    hh = t.op('ADD', h, t.op('ADD', t.op('MULTIPLY', fine, .022), t.op('MULTIPLY', t.noise(V, 5.0, 1), .30)))
    bp = t.N("ShaderNodeBump")
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = .8, .0085 * size * bump
    t.L(hh, bp.inputs["Height"])
    t.L(bp.outputs[0], b.inputs["Normal"])
    finish(m, t, b.outputs[0], out, haze)
    _mats[k] = m
    return m


def leafm(name, hexs, thin=.30, rough=.5, spec=.35, var=.35, hue=.0, haze=1.0):
    """leaf / petal: colour per leaf from the vertex attribute 'tint' (value, hue shift)"""
    if name in _mats:
        return _mats[name]
    m, t, b, out = start(name)
    at_ = t.N("ShaderNodeVertexColor")
    at_.layer_name = "tint"
    sp = t.N("ShaderNodeSeparateColor")
    t.L(at_.outputs[0], sp.inputs[0])
    hs = t.N("ShaderNodeHueSaturation")
    hs.inputs["Color"].default_value = rgba(hexs)
    t.L(t.op('ADD', .5, t.op('MULTIPLY', t.op('SUBTRACT', sp.outputs[1], .5), hue)), hs.inputs["Hue"])
    t.L(t.op('ADD', 1 - var, t.op('MULTIPLY', sp.outputs[0], 2 * var)), hs.inputs["Value"])
    tc = t.N("ShaderNodeTexCoord")
    n = t.noise(tc.outputs["Object"], 60, 4)
    col = t.mix(t.op('MULTIPLY', n, .35), hs.outputs[0], rgba(mixhex(hexs, "#ffffff", .25)))
    t.L(col, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value, b.inputs["Specular IOR Level"].default_value = rough, spec
    tr = t.N("ShaderNodeBsdfTranslucent")
    h2 = t.N("ShaderNodeHueSaturation")
    h2.inputs["Saturation"].default_value, h2.inputs["Value"].default_value = 1.15, 1.6
    t.L(col, h2.inputs["Color"])
    t.L(h2.outputs[0], tr.inputs["Color"])
    bp = t.N("ShaderNodeBump")
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = .4, .004
    t.L(n, bp.inputs["Height"])
    t.L(bp.outputs[0], b.inputs["Normal"])
    mx = t.N("ShaderNodeMixShader")
    mx.inputs[0].default_value = thin
    t.L(b.outputs[0], mx.inputs[1])
    t.L(tr.outputs[0], mx.inputs[2])
    finish(m, t, mx.outputs[0], out, haze)
    _mats[name] = m
    return m


# palette (albedo); tuned against the reference patches
COL = dict(cream="#dec5af", cream2="#c6ad98", cream3="#85736c", coral="#d69a85", pink="#8a564d", red="#69362c", redD="#6e3a32", redB="#7c4034", lav="#646084", lavL="#85819e", purple="#6b4b66", floor="#c3967a", stone="#b3a490",
           brick="#8d5743", mortar="#a08674", clay="#735440", grey="#6e7188", ochre="#ab9076", wood="#8a5b3c", glass="#54463f")
cream = lambda size=1.6, **k: mat("plaster", COL["cream"], size, 1.1, **k)
roofm = lambda c, size=2.0, **k: mat("roof", COL.get(c, c), size, 1.2, **k)
lavm = lambda c="lav", size=2.4, **k: mat("lav", COL[c], size, 1.3, **k)


# ------------------------------------------------------------------ solids with hand-made, chipped edges
_tex = {}


def clouds(size):
    if size not in _tex:
        x = bpy.data.textures.new("clouds_%g" % size, 'CLOUDS')
        x.noise_scale, x.noise_depth = size, 2
        _tex[size] = x
    return _tex[size]


def chunk(ob, vox, disp=(), smooth=True):
    if vox:
        md = ob.modifiers.new("Vox", 'REMESH')
        md.mode, md.voxel_size, md.use_smooth_shade = 'VOXEL', vox, True
        sm = ob.modifiers.new("Soft", 'SMOOTH')
        sm.factor, sm.iterations = .5, 3
    for size, st in disp:
        md = ob.modifiers.new("Rough", 'DISPLACE')
        md.texture, md.texture_coords, md.strength, md.mid_level = clouds(size), 'GLOBAL', st, .5
    return ob


def hull(name, pts, m, co=None, vox=0, disp=(), bev=0.0, org=None, seg=3):
    """convex solid through the given 3D points"""
    pts = [P3(p) for p in pts]
    o = org or sum(pts, Vector()) / len(pts)
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p - o)
    r = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[g for g in r["geom_interior"] if isinstance(g, bmesh.types.BMVert)], context='VERTS')
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(2), verts=bm.verts, edges=bm.edges)
    ob = obj(name, bm, co or MID, [m], loc=o)
    if bev:
        bevel(ob, bev, seg, 25)
    chunk(ob, vox, disp)
    return ob


def slab(name, pts, thick, m, co=None, vox=0, disp=(), bev=0.0):
    """roof plate: 3D polygon (first edge = eave), thickness downwards; strokes of the scan run down the slope"""
    pts = [P3(p) for p in pts]
    x = (pts[1] - pts[0]).normalized()
    n = Vector()
    for i in range(1, len(pts) - 1):
        n += (pts[i] - pts[0]).cross(pts[i + 1] - pts[0])
    n.normalize()
    if n.z < 0:
        n = -n
    y = n.cross(x)
    x, y = y, -x          # local x = up the slope: the strokes of the scans run down the roof
    R = Matrix((x, y, n)).transposed()
    Ri = R.transposed()
    q = [Ri @ (p - pts[0]) for p in pts]
    bm = bmesh.new()
    tp = [bm.verts.new(p) for p in q]
    bt = [bm.verts.new(p - Vector((0, 0, thick))) for p in q]
    bm.faces.new(tp)
    bm.faces.new(list(reversed(bt)))
    for i in range(len(q)):
        j = (i + 1) % len(q)
        bm.faces.new((tp[i], bt[i], bt[j], tp[j]))
    ob = obj(name, bm, co or MID, [m], loc=Vector((0, 0, 0)))
    ob.matrix_world = Matrix.Translation(pts[0]) @ R.to_4x4()
    if bev:
        bevel(ob, bev, 3, 25)
    chunk(ob, vox, disp)
    return ob


def bx(name, c_, sx, sy, sz, ang, m, co=None, bev=.02, vox=0, disp=(), taper=1.0):
    """box standing on c_ (bottom centre), ang = direction of its x axis in degrees, taper = top size"""
    bm = bmesh.new()
    lo = [bm.verts.new((sx / 2 * i, sy / 2 * j, 0)) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    hi = [bm.verts.new((sx / 2 * i * taper, sy / 2 * j * taper, sz)) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    bm.faces.new(list(reversed(lo)))
    bm.faces.new(hi)
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    ob = obj(name, bm, co or MID, [m], loc=Vector((0, 0, 0)))
    ob.matrix_world = Matrix.Translation(c_) @ Matrix.Rotation(math.radians(ang), 4, 'Z')
    if bev:
        bevel(ob, bev, 3, 25)
    chunk(ob, vox, disp)
    return ob


def lathe(name, prof, c_, m, co=None, seg=72, disp=()):
    """prof = [(radius, z)] bottom to top"""
    bm = bmesh.new()
    rings = []
    for r, z in prof:
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)])
    for k in range(len(rings) - 1):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]))
    bm.faces.new(list(reversed(rings[0])))
    ob = obj(name, bm, co or TERR, [m], loc=Vector((0, 0, 0)), smooth=True)
    ob.location = c_
    md = ob.modifiers.new("Sub", 'SUBSURF')
    md.levels = md.render_levels = 2
    chunk(ob, 0, disp)
    return ob


def vx(Y, k=1.5):      # voxel size that stays below the plate's pixels at that distance
    return max(.010, k * Y / 2923.2 * 2.2)


# ------------------------------------------------------------------ numpy scatter: one mesh, thousands of leaves, colour per leaf
def scatter(name, base_v, base_f, mats, tints, m, co, smooth=True):
    bv = np.array(base_v, np.float32)
    nb = len(bv)
    M = np.array([[list(r) for r in q] for q in mats], np.float32)
    V = np.einsum('nij,kj->nki', M[:, :3, :3], bv) + M[:, None, :3, 3]
    V = V.reshape(-1, 3)
    F = []
    for i in range(len(mats)):
        o = i * nb
        F += [tuple(o + j for j in f) for f in base_f]
    me = bpy.data.meshes.new(name)
    org = V.mean(0)
    me.from_pydata((V - org).tolist(), [], F)
    ca = me.color_attributes.new("tint", 'FLOAT_COLOR', 'POINT')
    T = np.repeat(np.array(tints, np.float32), nb, 0)
    T = np.concatenate([T, np.ones((len(T), 2), np.float32)], 1)
    ca.data.foreach_set("color", T.ravel())
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    ob.location = Vector(org.tolist())
    co.objects.link(ob)
    return ob


def leaf_base(outline, cols=2, fold=.18, droop=.15):
    """flat outline [(half width, along)] -> folded leaf with a midrib, length 1 along +Y, normal +Z"""
    v, f = [], []
    n = len(outline)
    for w, y in outline:
        for s in (-1, -.5, 0, .5, 1):
            v.append((w * s, y, fold * abs(s) * w - droop * y * y))
    for i in range(n - 1):
        for j in range(4):
            k = i * 5 + j
            f.append((k, k + 1, k + 6, k + 5))
    return v, f


OVAL = leaf_base([(.02, 0), (.16, .12), (.27, .28), (.32, .45), (.29, .62), (.20, .80), (.09, .93), (.005, 1)], fold=.35, droop=.22)
NEEDLE = leaf_base([(.03, 0), (.10, .3), (.11, .6), (.005, 1)], fold=.3, droop=.1)


def ivy_base():
    """five lobed ivy leaf"""
    half = [(0, -.02), (.16, -.10), (.36, -.06), (.50, .06), (.36, .20), (.34, .26), (.46, .42), (.50, .56), (.34, .54), (.20, .58), (.12, .80), (0, 1.0)]
    pts = half + [(-x, y) for x, y in reversed(half[1:-1])]
    c_ = len(pts)
    v = [(x, y, .16 * abs(x) - .12 * y * y + .05 * math.sin(7 * x + 3 * y)) for x, y in pts] + [(0, .22, -.06)]
    f = [(i, (i + 1) % c_, c_) for i in range(c_)]
    return v, f


IVY = ivy_base()


def clump_base(n=9, spread=.9, l=1.0, w=1.0, seed=1):
    """small tuft of leaves used for bushes and cypresses"""
    r = random.Random(seed)
    V, F = [], []
    for i in range(n):
        t_, p_ = r.uniform(0, 2 * math.pi), r.uniform(.1, spread)
        M = Matrix.Rotation(t_, 4, 'Z') @ Matrix.Rotation(p_, 4, 'X') @ Matrix.Rotation(r.uniform(0, 6.28), 4, 'Z') @ Matrix.Translation((0, 0, r.uniform(0, .3)))
        M = M @ Matrix.Rotation(math.pi / 2, 4, 'X') @ Matrix.Rotation(r.uniform(-1, 1), 4, 'Y') @ Matrix.Diagonal((w, l * r.uniform(.7, 1.1), 1, 1))
        o = len(V)
        for q in NEEDLE[0]:
            V.append(tuple(M @ Vector(q)))
        F += [tuple(o + j for j in f) for f in NEEDLE[1]]
    return V, F


def orient(p, up, nrm, s, roll=0.0):
    """matrix: local y = up, local z = nrm"""
    y = up.normalized()
    z = (nrm - y * nrm.dot(y))
    if z.length < 1e-4:
        z = y.orthogonal()
    z.normalize()
    x = y.cross(z)
    M = Matrix((x, y, z)).transposed().to_4x4()
    return Matrix.Translation(p) @ M @ Matrix.Rotation(roll, 4, 'Y') @ Matrix.Diagonal((s, s, s, 1))


rv = lambda k=1.0: Vector((random.gauss(0, k), random.gauss(0, k), random.gauss(0, k)))


def cypress(x, top, bot, hw, Y, hexs="#39432f", dens=1.0, co=None, round_=False, leafk=1.0):
    """column tree out of thousands of little sprays"""
    k = mpp(Y)
    b, H, R = at(x, bot, Y), (bot - top) * k, hw * k
    n = int((2200 if not round_ else 4200) * dens)
    V, F = clump_base(8, 1.15, 1.0, 1.9, 3)
    ms, ts = [], []
    lob = [(random.uniform(0, 6.28), random.uniform(.05, .97), random.uniform(.12, .34)) for _ in range(34)]
    for i in range(n):
        u = random.random() ** (.8 if not round_ else .9)
        th = random.uniform(0, 2 * math.pi)
        pr = (math.sin(math.pi * min(1, (u * .93 + .07))) ** .55 * (1 - .35 * u)) if not round_ else math.sin(math.pi * (.16 + .84 * u)) ** .62 + .04
        if not round_ and u > .75:
            pr *= 1 - ((u - .75) / .25) ** 2 * .55
        bump_ = sum(a_ * math.exp(-((((th - t0 + math.pi) % (2 * math.pi) - math.pi) / .42) ** 2 + ((u - u0) / .075) ** 2)) for t0, u0, a_ in lob)
        r = R * pr * (.62 + 1.25 * bump_) * random.uniform(.80, 1.04)
        p = b + Vector((r * math.cos(th), r * math.sin(th), H * u))
        out_ = Vector((math.cos(th), math.sin(th), 0))
        up = (UPZ * (1.0 if not round_ else .75) + out_ * .75 + rv(.30)).normalized()
        s = (.17 * R + .012 * H) * random.uniform(.55, 1.2) * leafk
        M = Matrix.Translation(p) @ up.to_track_quat('Z', 'Y').to_matrix().to_4x4() @ Matrix.Diagonal((s, s, s, 1))
        ms.append(M)
        ts.append((min(1, max(0, .22 + bump_ * 1.9 + random.gauss(0, .12) + .15 * (u - .5))), random.random()))
    core = lathe("CypressCore", [(R * .05, 0), (R * .4, H * .08), (R * .48, H * .35), (R * .38, H * .65), (R * .15, H * .85), (.001, H * .9)] if not round_
                 else [(R * .45, 0), (R * .58, H * .25), (R * .55, H * .5), (R * .34, H * .76), (.001, H * .86)], b, leafm("treecore", "#1d2016", .0, .9, .05), co or MID, 24)
    return scatter("Cypress", V, F, ms, ts, leafm("cyp" + hexs, hexs, .18, .7, .15, .55, .05), co or MID)


def bush(x, y, r, Y, n=700, hexs="#54603a", flower=None, nf=0, co=None, ry=.8, leafs=1.0, fs=1.0):
    k = mpp(Y)
    c_, R = at(x, y, Y), r * k
    V, F = clump_base(6, 1.2, 1.0, 1.9, 5)
    ms, ts = [], []
    blobs = [(Vector((random.gauss(0, .5), random.gauss(0, .5), random.gauss(0, .4) * ry)), random.uniform(.35, .6)) for _ in range(12)]
    fm, ft = [], []
    n = max(n, 300)
    for i in range(int(n * 1.7)):
        q, rr = random.choice(blobs)
        d = rv().normalized()
        p = (q + d * rr * random.uniform(.62, 1.0)) * R
        p.z *= 1.0
        s = R * .16 * random.uniform(.6, 1.1) * leafs
        up = (d + UPZ * .5 + rv(.2)).normalized()
        ms.append(Matrix.Translation(c_ + p) @ up.to_track_quat('Z', 'Y').to_matrix().to_4x4() @ Matrix.Diagonal((s, s, s, 1)))
        ts.append((min(1, max(0, .45 + .35 * d.z + random.gauss(0, .12))), random.random()))
    near = Y < 14                # close bushes: the inside is filled with dark leaves (own random stream, the rest of the set keeps its layout)
    if near:
        st_ = random.getstate()
        random.seed(int(x * 7 + y * 13))
        for q, rr in blobs:
            for i in range(95):
                d = rv().normalized()
                f_ = random.uniform(.30, 1.0)
                s = R * .16 * random.uniform(.6, 1.05) * leafs
                up = (d + UPZ * .5 + rv(.3)).normalized()
                ms.append(Matrix.Translation(c_ + (q + d * rr * f_) * R) @ up.to_track_quat('Z', 'Y').to_matrix().to_4x4() @ Matrix.Diagonal((s, s, s, 1)))
                ts.append((min(1, max(0, .12 + .5 * (f_ - .3) + .25 * d.z + random.gauss(0, .10))), random.random()))
        random.setstate(st_)
    for q, rr in blobs:
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=rr * R * (.22 if near else .46))
        obj("BushCore", bm, co or MID, [leafm("treecore", "#1d2016", .0, .9, .05)], loc=Vector((0, 0, 0)), smooth=True).location = c_ + q * R
    if flower:
        for i in range(nf):
            q, rr = random.choice(blobs)
            d = (rv() + Vector((0, -.6, .7))).normalized()
            p = (q + d * rr * random.uniform(.95, 1.06)) * R
            fm.append((c_ + p, d, R * .145 * random.uniform(.6, 1.15) * fs))
        petals("BushFlowers", fm, flower, co or MID)
    return scatter("Bush", V, F, ms, ts, leafm("bush" + hexs, hexs, .3, .6, .2, .45, .06), co or MID)


def petals(name, fl, hexs, co, lay=((5, .95, .95, .25), (5, .75, .62, .55), (4, .5, .35, .8))):
    """loose blossoms: fl = [(centre, direction, radius)]"""
    ob_, of = leaf_base([(.12, 0), (.34, .25), (.46, .55), (.42, .80), (.22, .97), (.02, 1.02)], fold=-.25, droop=-.35)
    ms, ts = [], []
    for c_, d, r in fl:
        base = random.random()
        z = d.normalized()
        x = z.orthogonal().normalized()
        yv = z.cross(x)
        for n, rr, sz, tilt in lay:
            st = random.uniform(0, 6.28)
            for i in range(n):
                th = st + 2 * math.pi * i / n + random.uniform(-.15, .15)
                out_ = x * math.cos(th) + yv * math.sin(th)
                up = (out_ * math.cos(tilt) + z * math.sin(tilt)).normalized()
                nrm = (z * math.cos(tilt) - out_ * math.sin(tilt)).normalized()
                ms.append(orient(c_ + out_ * r * .05, up, nrm, r * sz, random.uniform(-.1, .1)))
                ts.append((min(1, max(0, base * .6 + .2 + random.gauss(0, .1))), base))
    return scatter(name, ob_, of, ms, ts, leafm("petal" + hexs, hexs, .35, .65, .12, .28, .05), co)


def rose(c_, d, R, hexs, co):
    """full rose: spiralling cupped petals with rolled rims"""
    z = d.normalized()
    x = z.orthogonal().normalized()
    yv = z.cross(x)
    ms_v, ms_f, tint = [], [], []
    # (petals, opening angle from the axis, length, start radius, half width, outward curl of the rim)
    rings = ((2, 4, .62, .05, 1.9, .0), (3, 10, .66, .08, 1.35, .02), (4, 20, .70, .11, 1.05, .05), (5, 34, .76, .14, .86, .12), (5, 50, .86, .16, .80, .22), (6, 68, .96, .17, .66, .30), (5, 84, .92, .17, .74, .30))
    st = random.uniform(0, 6.28)
    nU, nV = 11, 10
    base = random.random()
    for ri, (n, opn, ln, r0_, half, curl) in enumerate(rings):
        st += 1.1
        for i in range(n):
            th0 = st + 2 * math.pi * i / n + random.uniform(-.16, .16)
            ph = math.radians(opn + random.uniform(-6, 6) + (5 if i % 2 else -3))
            L_ = R * ln * random.uniform(.92, 1.06)
            wob, wp_ = random.uniform(.0, .05), random.uniform(0, 6.28)
            o = len(ms_v)
            for j in range(nV):
                v_ = j / (nV - 1)
                for q in range(nU):
                    u_ = q / (nU - 1) * 2 - 1
                    w_ = half * (.30 + .70 * math.sin(math.pi * .5 * min(1, v_ * 1.35)) ** .8)
                    vv = v_ * (1 - .20 * abs(u_) ** 2.4 * v_)          # rounded outline
                    s_ = vv
                    rr = r0_ * R + L_ * (math.sin(ph) * s_ + (1 - math.sin(ph)) * .28 * math.sin(math.pi * .5 * min(1, s_ * 1.5)))
                    hh = L_ * (math.cos(ph) * s_ + .10 * s_ * (1 - s_))
                    rim_ = max(0.0, (s_ - .62) / .38)
                    rr += curl * R * .55 * rim_ ** 2
                    hh -= curl * R * .60 * rim_ ** 2.2
                    hh += R * .10 * (u_ * u_) * math.sin(ph) * (.3 + s_) + wob * R * math.sin(3 * u_ + wp_) * s_
                    th = th0 + u_ * w_
                    out_ = x * math.cos(th) + yv * math.sin(th)
                    ms_v.append(c_ + out_ * rr + z * (hh - .34 * R))
                    tint.append((min(1, max(0, .30 + .38 * s_ + .12 * (ri / 6) + random.gauss(0, .012) + (base - .5) * .2)), base))
            for j in range(nV - 1):
                for q in range(nU - 1):
                    k = o + j * nU + q
                    ms_f.append((k, k + 1, k + nU + 1, k + nU))
    me = bpy.data.meshes.new("Rose")
    me.from_pydata([tuple(v - c_) for v in ms_v], [], ms_f)
    ca = me.color_attributes.new("tint", 'FLOAT_COLOR', 'POINT')
    ca.data.foreach_set("color", np.array([(t0, t1, 1, 1) for t0, t1 in tint], np.float32).ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(leafm("rose" + hexs, hexs, .30, .6, .12, .30, .03))
    ob = bpy.data.objects.new("Rose", me)
    ob.location = c_
    co.objects.link(ob)
    md = ob.modifiers.new("Th", 'SOLIDIFY')
    md.thickness = R * .018
    md = ob.modifiers.new("Sub", 'SUBSURF')
    md.levels = md.render_levels = 1
    return ob


_iv, IVG = {}, ["L"]


def ivy_leaf(p, up, nrm, s, shade=None):
    _g = _iv.setdefault(IVG[0], ([], []))
    _g[0].append(orient(p, up, nrm, s, random.uniform(-.5, .5)))
    _g[1].append((min(1, max(0, random.gauss(.42, .16) if shade is None else random.gauss(shade, .1))), random.random()))


def vine(path, nrm, size, step=.045, spread=.06, r=.006, down=True, dens=1):
    """hanging ivy strand: 3D path, leaves turned to nrm"""
    pts = []
    for i in range(len(path) - 1):
        for q in range(6):
            t_ = q / 6
            pts.append(path[i] * (1 - t_) + path[i + 1] * t_ + rv(size * .06))
    pts.append(path[-1])
    cu = bpy.data.curves.new("IvyStem", 'CURVE')
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = '3D', r, 3
    sp = cu.splines.new('POLY')
    sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        sp.points[i].co = (p.x, p.y, p.z, 1)
        sp.points[i].radius = 1 - .5 * i / len(pts)
    ob = bpy.data.objects.new("IvyStem", cu)
    cu.materials.append(mat("plaster", "#5c4630", .3, .6, haze=0))
    PLANT.objects.link(ob)
    acc = 0.0
    for i in range(len(pts) - 1):
        seg = (pts[i + 1] - pts[i])
        acc += seg.length
        while acc > step:
            acc -= step
            for _ in range(dens):
                p = pts[i] + seg * random.random() + rv(spread * .45)
                p += nrm * random.uniform(.0, spread * .8)
                up = (-UPZ * (1.0 if down else .2) + rv(.55)).normalized()
                ivy_leaf(p, up, (nrm + rv(.35) + UPZ * .25).normalized(), size * random.uniform(.6, 1.15))


def ivy_mass(c_, rx, ry, rz, n, size, nrm, shade=None):
    """dense cushion of leaves in an ellipsoid"""
    for i in range(n):
        d = rv().normalized()
        if d.dot(nrm) < -.2 and random.random() < .75:
            d = -d
        k = random.uniform(.72, 1.05)
        p = c_ + Vector((d.x * rx, d.y * ry, d.z * rz)) * k
        sh = .25 + .35 * (k - .72) / .33 + .16 * d.z if shade is None else shade
        ivy_leaf(p, (-UPZ * .6 + d * .4 + rv(.5)).normalized(), (d + nrm * .5 + UPZ * .35 + rv(.3)).normalized(), size * random.uniform(.6, 1.15), sh)


_ov = {}


def oval_leaf(p, up, nrm, s, shade=None):
    _g = _ov.setdefault(IVG[0], ([], []))
    _g[0].append(orient(p, up, nrm, s, random.uniform(-.4, .4)))
    _g[1].append((min(1, max(0, random.gauss(.5 if shade is None else shade, .15))), random.random()))


# ================================================================== SET
exec(compile(open(os.path.join(ROOT, "tools", "sunset_set.py"), encoding="utf-8").read(), "sunset_set.py", "exec"))
