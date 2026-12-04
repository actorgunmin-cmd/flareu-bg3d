# Papercraft kit: real 3D paper pieces for Cycles (cards with bevelled cut edges, folded petals and leaves, bushes,
# trees, bricks) + paper material. Everything is placed by "reference pixel + depth" through the plate camera.
import bpy, bmesh, math, os, random
from mathutils import Vector, Matrix

UPZ = Vector((0, 0, 1))


class CamC:
    pass


C = CamC()


def setup(W, H, f_px, cam_h, pitch_up_deg, loc=(0, 0)):
    """W,H = pixel space used for placing; f_px in that space; camera looks along +Y, tilted up"""
    C.W, C.H, C.F, C.P = W, H, f_px, math.radians(pitch_up_deg)
    C.POS = Vector((loc[0], loc[1], cam_h))
    C.FW = Vector((0, math.cos(C.P), math.sin(C.P)))
    C.UP = Vector((0, -math.sin(C.P), math.cos(C.P)))
    C.RT = Vector((1, 0, 0))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    C.sc = bpy.context.scene
    C.col = {}


def coll(n):
    if n not in C.col:
        c = bpy.data.collections.new(n)
        C.sc.collection.children.link(c)
        C.col[n] = c
    return C.col[n]


def ray(x, y):
    return C.FW + C.RT * ((x - C.W / 2) / C.F) - C.UP * ((y - C.H / 2) / C.F)


def floor_pt(x, y):
    d = ray(x, y)
    return C.POS + d * (-C.POS.z / d.z)


def at(x, y, Y):
    d = ray(x, y)
    return C.POS + d * ((Y - C.POS.y) / d.y)


def depth_of(y):
    return floor_pt(C.W / 2, y).y


def mpp(Y):
    return (Y - C.POS.y) / C.F


# ------------------------------------------------------------------ material
def lin(h):
    h = h.lstrip("#")
    o = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        o.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return o


def mixhex(a, b, t):
    a, b = a.lstrip("#"), b.lstrip("#")
    return "#" + "".join("%02x" % int(round(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t)) for i in (0, 2, 4))


_M = {}
PAPER = dict(fibre=1.0, tooth=1.0, mottle=1.0, scale=1.0)


def paper(hexs, thin=0.0, bump=1.0, rough=0.86, key="", emboss=0.0):
    k = (hexs, thin, bump, rough, key, emboss)
    if k in _M:
        return _M[k]
    m = bpy.data.materials.new("paper_" + hexs.lstrip("#"))
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    N, L = nt.nodes.new, nt.links.new
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    b.inputs["Roughness"].default_value = rough
    b.inputs["Specular IOR Level"].default_value = PAPER.get("spec", 0.22)
    if "Sheen Weight" in b.inputs:
        b.inputs["Sheen Weight"].default_value = 0.12
    tc, oi = N("ShaderNodeTexCoord"), N("ShaderNodeObjectInfo")
    add = N("ShaderNodeVectorMath")
    add.operation = 'ADD'
    mul = N("ShaderNodeVectorMath")
    mul.operation = 'SCALE'
    comb = N("ShaderNodeCombineXYZ")
    for i in range(3):
        L(oi.outputs["Random"], comb.inputs[i])
    L(comb.outputs[0], mul.inputs[0])
    mul.inputs["Scale"].default_value = 37.0
    L(tc.outputs["Object"], add.inputs[0])
    L(mul.outputs[0], add.inputs[1])
    P = add.outputs[0]
    sc = PAPER["scale"]

    def noise(scale, detail, rough_=0.55, stretch=None, rot=0.0, dist=0.0):
        n = N("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale * sc
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough_
        if "Distortion" in n.inputs:
            n.inputs["Distortion"].default_value = dist
        src = P
        if stretch:
            mp = N("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = stretch
            mp.inputs["Rotation"].default_value = (rot, rot * 0.7, rot * 1.3)
            L(src, mp.inputs[0])
            src = mp.outputs[0]
        L(src, n.inputs["Vector"])
        return n.outputs[0]

    def madd(s, k_, plus=None):
        a = N("ShaderNodeMath")
        a.operation = 'MULTIPLY_ADD'
        L(s, a.inputs[0])
        a.inputs[1].default_value, a.inputs[2].default_value = k_, -0.5 * k_
        if plus is None:
            return a.outputs[0]
        c = N("ShaderNodeMath")
        c.operation = 'ADD'
        L(a.outputs[0], c.inputs[0])
        L(plus, c.inputs[1])
        return c.outputs[0]
    big = noise(1.7, 3)
    cloud = noise(9, 4, 0.6)
    f1 = noise(26, 6, 0.62, (1, 1, 0.14), 0.5, 0.6)
    f2 = noise(34, 6, 0.62, (0.16, 1, 1), -0.8, 0.6)
    tooth = noise(120, 6, 0.7)
    felt = None
    if PAPER.get("felt"):                                     # pressed-pulp tooth, no weave
        felt = noise(70, 8, 0.72, dist=0.8)
        f1 = noise(55, 5, 0.6, (1, 1, 0.22), 0.5, 2.2)        # curly long fibres, two loose directions
        f2 = noise(48, 5, 0.6, (0.22, 1, 1), -0.85, 2.6)
        tooth = noise(230, 4, 0.7)
        v = madd(big, 0.07 * PAPER["mottle"])
        v = madd(cloud, 0.05 * PAPER["mottle"], v)
        v = madd(felt, 0.10 * PAPER["fibre"], v)
        v = madd(f1, 0.045 * PAPER["fibre"], v)
        v = madd(f2, 0.04 * PAPER["fibre"], v)
        v = madd(tooth, 0.06 * PAPER["tooth"], v)
    else:
        v = madd(big, 0.13 * PAPER["mottle"])
        v = madd(cloud, 0.09 * PAPER["mottle"], v)
        v = madd(f1, 0.11 * PAPER["fibre"], v)
        v = madd(f2, 0.09 * PAPER["fibre"], v)
        v = madd(tooth, 0.07 * PAPER["tooth"], v)
    one = N("ShaderNodeMath")
    one.operation = 'ADD'
    one.inputs[1].default_value = 1.0
    L(v, one.inputs[0])
    hs = N("ShaderNodeHueSaturation")
    hs.inputs["Color"].default_value = lin(hexs) + [1]
    L(one.outputs[0], hs.inputs["Value"])
    L(hs.outputs[0], b.inputs["Base Color"])
    if felt is not None:
        h = madd(f1, 0.40 * PAPER["fibre"])
        h = madd(f2, 0.35 * PAPER["fibre"], h)
        h = madd(felt, 0.75 * PAPER["fibre"], h)
        h = madd(tooth, 0.45 * PAPER["tooth"], h)
        h = madd(cloud, 0.7, h)
        h = madd(big, 1.6, h)
    else:
        h = madd(f1, 0.8 * PAPER["fibre"])
        h = madd(f2, 0.7 * PAPER["fibre"], h)
        h = madd(tooth, 0.5 * PAPER["tooth"], h)
        h = madd(cloud, 1.6, h)
        h = madd(big, 5.0, h)
    if emboss > 0:      # pressed curved strokes of embossed card: short pieces of the level lines of a smooth noise
        def ridge(scale, thr, mscale, mthr):
            n1, n2 = noise(scale, 1.0, 0.5, dist=0.9), noise(mscale, 1.0)

            def op(o, x, y=None, z=None):
                m_ = N("ShaderNodeMath")
                m_.operation = o
                for i_, q_ in enumerate((x, y, z)):
                    if q_ is None:
                        continue
                    if isinstance(q_, (int, float)):
                        m_.inputs[i_].default_value = q_
                    else:
                        L(q_, m_.inputs[i_])
                return m_.outputs[0]
            d_ = op('ABSOLUTE', op('SUBTRACT', n1, 0.5))
            g_ = op('SUBTRACT', 1.0, op('SMOOTHSTEP', d_, 0.0, thr) if False else op('MINIMUM', op('DIVIDE', d_, thr), 1.0))
            k_ = op('MINIMUM', op('MAXIMUM', op('MULTIPLY', op('SUBTRACT', n2, mthr), 12.0), 0.0), 1.0)
            return op('MULTIPLY', g_, k_)
        for sc_, th_, ms_, mt_ in ((15.0, 0.030, 10.0, 0.50), (23.0, 0.035, 14.0, 0.53)):
            h = madd(ridge(sc_, th_, ms_, mt_), 3.0 * emboss, h)
    bp = N("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.55 * bump
    bp.inputs["Distance"].default_value = 0.006
    L(h, bp.inputs["Height"])
    L(bp.outputs[0], b.inputs["Normal"])
    if thin > 0:      # light glows through thin paper a little
        tr = N("ShaderNodeBsdfTranslucent")
        hs2 = N("ShaderNodeHueSaturation")
        hs2.inputs["Saturation"].default_value, hs2.inputs["Value"].default_value = 1.1, 1.25
        L(hs.outputs[0], hs2.inputs["Color"])
        L(hs2.outputs[0], tr.inputs["Color"])
        L(bp.outputs[0], tr.inputs["Normal"])
        mx = N("ShaderNodeMixShader")
        mx.inputs[0].default_value = thin
        L(b.outputs[0], mx.inputs[1])
        L(tr.outputs[0], mx.inputs[2])
        L(mx.outputs[0], out.inputs["Surface"])
    m.diffuse_color = lin(hexs) + [1]
    _M[k] = m
    return m


# ------------------------------------------------------------------ outlines
def arc3(a, m, b, n=18):
    """points of the circular arc a -> m -> b (b excluded)"""
    ax, ay, bx, by, mx, my = *a, *b, *m
    d = 2 * (ax * (my - by) + mx * (by - ay) + bx * (ay - my))
    if abs(d) < 1e-6:
        return [(ax + (bx - ax) * i / n, ay + (by - ay) * i / n) for i in range(n)]
    ux = ((ax * ax + ay * ay) * (my - by) + (mx * mx + my * my) * (by - ay) + (bx * bx + by * by) * (ay - my)) / d
    uy = ((ax * ax + ay * ay) * (bx - mx) + (mx * mx + my * my) * (ax - bx) + (bx * bx + by * by) * (mx - ax)) / d
    r = math.hypot(ax - ux, ay - uy)
    t0, tm, t1 = (math.atan2(q[1] - uy, q[0] - ux) for q in (a, m, b))
    w = lambda t: t % (2 * math.pi)
    sweep = w(t1 - t0)
    if w(tm - t0) > sweep:
        sweep -= 2 * math.pi
    return [(ux + r * math.cos(t0 + sweep * i / n), uy + r * math.sin(t0 + sweep * i / n)) for i in range(n)]


def arcs(segs, n=18):
    o = []
    for a, m, b in segs:
        o += arc3(a, m, b, n)
    return o


def catmull(pts, sub=14):
    out = []
    P = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for s in range(sub):
            t = s / sub
            out.append(tuple(0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t +
                                    (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t ** 3) for k in (0, 1)))
    out.append(tuple(pts[-1]))
    return out


def dome_pts(cx, top, a, base, n=160, pw=1.0):
    return [(cx + a * math.cos(math.pi * (1 - i / n)), base - (base - top) * math.sin(math.pi * i / n) ** pw) for i in range(n + 1)]


# ------------------------------------------------------------------ meshes
def obj(name, bm, co, mats, loc=None, smooth=False):
    if loc is None:
        n = len(bm.verts)
        loc = Vector((sum(v.co.x for v in bm.verts) / n, sum(v.co.y for v in bm.verts) / n, min(v.co.z for v in bm.verts)))
        for v in bm.verts:
            v.co -= loc
    me = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    co.objects.link(ob)
    return ob


def bevel(ob, w, seg=3, ang=40):
    md = ob.modifiers.new("CutEdge", 'BEVEL')
    md.width, md.segments, md.limit_method, md.angle_limit = w, seg, 'ANGLE', math.radians(ang)
    md.harden_normals = False
    return md


def round_tips(pts, r, lim=75):
    """sharp points of an outline -> round ends of radius r"""
    q = []
    for p in pts:
        if not q or math.hypot(p[0] - q[-1][0], p[1] - q[-1][1]) > .15:
            q.append(p)
    n, out = len(q), []

    def along(i, st, dist):
        p, j = q[i], i
        while dist > 0:
            j2 = (j + st) % n
            L_ = math.hypot(q[j2][0] - p[0], q[j2][1] - p[1])
            if L_ >= dist:
                return (p[0] + (q[j2][0] - p[0]) * dist / L_, p[1] + (q[j2][1] - p[1]) * dist / L_), j
            dist, p, j = dist - L_, q[j2], j2
        return p, j
    tips = {}
    for i in range(n):
        a, b = along(i, -1, 3 * r)[0], along(i, 1, 3 * r)[0]
        v1, v2 = (a[0] - q[i][0], a[1] - q[i][1]), (b[0] - q[i][0], b[1] - q[i][1])
        c = (v1[0] * v2[0] + v1[1] * v2[1]) / (math.hypot(*v1) * math.hypot(*v2))
        ang = math.degrees(math.acos(max(-1, min(1, c))))
        cr = v1[0] * v2[1] - v1[1] * v2[0]
        l1 = along(i, -1, .6)[0]
        l2 = along(i, 1, .6)[0]
        u1, u2 = (l1[0] - q[i][0], l1[1] - q[i][1]), (l2[0] - q[i][0], l2[1] - q[i][1])
        loc = math.degrees(math.acos(max(-1, min(1, (u1[0] * u2[0] + u1[1] * u2[1]) / (math.hypot(*u1) * math.hypot(*u2))))))
        if loc < lim + 60 and ang < lim + 20 and cr != 0:
            tips[i] = ang
    area = sum(q[i][0] * q[(i + 1) % n][1] - q[(i + 1) % n][0] * q[i][1] for i in range(n))
    skip = set()
    res = {}
    for i in tips:
        a, ja = along(i, -1, 1.35 * r)
        b, jb = along(i, 1, 1.35 * r)
        cr = (a[0] - q[i][0]) * (b[1] - q[i][1]) - (a[1] - q[i][1]) * (b[0] - q[i][0])
        if cr * area > 0:             # inner notch
            continue
        res[i] = [((1 - t) ** 2 * a[0] + 2 * t * (1 - t) * q[i][0] + t * t * b[0], (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * q[i][1] + t * t * b[1]) for t in [k_ / 24 for k_ in range(25)]]
        j = ja
        while j != (jb + 1) % n and len(skip) < n:
            if j not in (ja,) or True:
                pass
            j = (j + 1) % n
            if j == (jb + 1) % n or j == jb + 1:
                break
            if j != i:
                skip.add(j) if j != jb or math.hypot(q[j][0] - q[i][0], q[j][1] - q[i][1]) < 1.35 * r else None
    for i in range(n):
        if i in res:
            out += res[i]
        elif i not in skip:
            if min([math.hypot(q[i][0] - q[j][0], q[i][1] - q[j][1]) for j in res] or [9e9]) > 1.2 * r:
                out.append(q[i])
    return out


def card(name, pts, Y, hexs, co, thick=None, yaw=0.0, edge=0.22, thin=0.0, lean=0.0):
    """upright cut-out card; pts = outline in reference pixels seen at depth Y"""
    q = []
    for p in pts:
        if not q or abs(p[0] - q[-1][0]) + abs(p[1] - q[-1][1]) > 0.15:
            q.append(p)
    if abs(q[0][0] - q[-1][0]) + abs(q[0][1] - q[-1][1]) < 0.15:
        q.pop()
    k = mpp(Y)
    t = thick or max(0.012, 7 * k)
    P = [at(x, y, Y) for x, y in q]
    bm = bmesh.new()
    f = [bm.verts.new(p) for p in P]
    bk = [bm.verts.new(p + Vector((0, t, 0))) for p in P]
    bm.faces.new(f)
    bm.faces.new(list(reversed(bk)))
    n = len(P)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((f[i], bk[i], bk[j], f[j])).material_index = 1
    ob = obj(name, bm, co, [paper(hexs, thin=thin), paper(mixhex(hexs, PAPER.get("edge_hex", "#ffffff"), PAPER.get("edge", edge)))])
    md = bevel(ob, min(t * PAPER.get("edge_t", 0.22), PAPER.get("edge_px", 1.6) * k), 3, 50)
    if "edge_px" in PAPER:
        md.material = 1
    if yaw:
        ob.rotation_euler[2] = math.radians(yaw)
    return ob


def blade_mesh(bm, M, L, W, prof, rows=44, cols=5, crease=0.16, curl=0.0, cup=0.0, r0=0.0, mi=0, wave=0.0, ph=0.0):
    """folded paper blade: two smooth halves meeting in a sharp mid fold. y along, x across, z towards the viewer"""
    grid = []
    for i in range(rows + 1):
        u_ = i / rows
        t = 0.45 * u_ + 0.55 * math.sin(math.pi / 2 * u_)      # rows crowd towards the tip so round ends stay round
        w = W / 2 * prof(t)
        row = []
        for j in range(-cols, cols + 1):
            s = j / cols
            x = w * s
            z = -crease * w * (1 - abs(s)) * 1.0 + cup * w * s * s + curl * L * t * t + wave * L * math.sin(ph + t * 5.0) * s
            row.append(bm.verts.new(M @ Vector((x, r0 + L * t, z))))
        grid.append(row)
    for i in range(rows):
        for j in range(2 * cols):
            try:
                fc = bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
                fc.material_index, fc.smooth = mi, True
            except ValueError:
                pass
        e = bm.edges.get((grid[i][cols], grid[i + 1][cols]))
        if e:
            e.smooth = False


def solid(ob, t, edge_mat=True):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=t * 0.05)
    bm.to_mesh(ob.data)
    bm.free()
    md = ob.modifiers.new("PaperThickness", 'SOLIDIFY')
    md.thickness, md.offset, md.use_rim = t, 0, True
    if edge_mat:
        md.material_offset_rim = 1
    bevel(ob, t * 0.3, 2, 60)


def petal_round(t):      # club-shaped petal with a full round end
    if t <= 0:
        return 0.16
    if t >= 1:
        return 0.0
    body = 0.15 + 0.85 * (math.sin(math.pi / 2 * min(1, t / 0.74))) ** 1.15
    if t > 0.74:
        u = (t - 0.74) / 0.26
        body *= math.sqrt(max(0.0, 1 - u * u))
    return body


def leaf_prof(t):
    if t <= 0 or t >= 1:
        return 0.0
    return (math.sin(math.pi * t ** 0.80)) ** 0.95 * (1 - 0.10 * t)


def tulip_prof(t):
    return 0.0 if t >= 1 else (0.5 + 0.5 * math.sin(math.pi * min(1, t / 0.75) / 2)) * (math.sqrt(max(0, 1 - ((t - 0.6) / 0.4) ** 2)) if t > 0.6 else 1)


FACE = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))      # blade plane -> upright, facing the camera (-Y)
_n = [0]
KINDS = {"red": dict(n=12, wf=0.47, lay=2, cr=0.42, lift=0.05), "white6": dict(n=6, wf=0.66, lay=1, cr=0.34, lift=0.03),
         "white9": dict(n=9, wf=0.52, lay=1, cr=0.36, lift=0.03), "heroW": dict(n=11, wf=0.50, lay=2, cr=0.36, lift=0.05),
         "yellow": dict(n=9, wf=0.50, lay=1, cr=0.40, lift=0.04), "coral": dict(n=9, wf=0.52, lay=1, cr=0.40, lift=0.04),
         "back": dict(n=12, wf=0.48, lay=1, cr=0.5, lift=0.0)}


def flower(cx, cy, r, Y, hexs, kind, co, centre="#fcc61f", yaw=0, pitch=-6, roll=0, stem_to=None, stem_hex="#6f9a3f", cup=10):
    _n[0] += 1
    nm = "Flower_%03d" % _n[0]
    K = KINDS[kind]
    if stem_to is not None and stem_to.y < Y + 0.02:
        Y = stem_to.y - 0.05          # the head stands above its own stem, never behind it
    R = r * mpp(Y)
    piv = bpy.data.objects.new(nm, None)
    piv.location = at(cx, cy, Y)
    piv.rotation_euler = (math.radians(pitch), math.radians(roll), math.radians(yaw))
    piv.empty_display_size = R * 0.2
    co.objects.link(piv)
    order = list(range(K["n"]))
    st = random.uniform(0, 360)
    # two value groups of the same paper so neighbouring petals separate like in the reference
    mats = [paper(hexs, thin=0.10), paper(mixhex(hexs, "#ffffff", 0.05))]
    for layer in range(K["lay"]):
        bm = bmesh.new()
        step = K["lay"]
        for i in order:
            if K["lay"] == 2 and i % 2 != layer:
                continue
            phi = math.radians(st + i * 360 / K["n"] + random.uniform(-2.5, 2.5))
            Lp = R * (1.0 if layer == 0 or K["lay"] == 1 else 0.985) * random.uniform(0.97, 1.02)
            M = (Matrix.Rotation(phi, 4, 'Y') @ FACE @ Matrix.Translation((0, 0, layer * 0.055 * R + (0.018 * R * (i % 3) if K["lay"] == 1 else random.uniform(0, 0.012) * R)))
                 @ Matrix.Rotation(math.radians(cup + random.uniform(-3, 3)), 4, 'X') @ Matrix.Rotation(math.radians(random.uniform(-7, 7)), 4, 'Y'))
            blade_mesh(bm, M, Lp, K["wf"] * R, petal_round, crease=K["cr"] * PAPER.get("petal", 1), curl=-0.06 * (1 if kind != "back" else -1), r0=0.06 * R)
        ob = obj(nm + "_p%d" % layer, bm, co, mats, loc=Vector((0, 0, 0)))
        solid(ob, max(0.018 * R, 0.0025))
        ob.parent = piv
    if kind != "back":
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=64, radius1=0.205 * R, radius2=0.205 * R, depth=0.06 * R, matrix=Matrix.Rotation(math.pi / 2, 4, 'X'))
        c = obj(nm + "_c", bm, co, [paper(centre, bump=1.2)], loc=Vector((0, 0, 0)))
        bevel(c, 0.02 * R, 3, 40)
        c.location = (0, -(0.055 * K["lay"] + 0.045) * R, 0)
        c.parent = piv
    else:
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=0.17 * R)
        c = obj(nm + "_c", bm, co, [paper("#7fa64a")], loc=Vector((0, 0, 0)), smooth=True)
        c.location = (0, -0.10 * R, 0)
        c.parent = piv
    if stem_to is not None:
        stem(nm + "_stem", Vector((stem_to.x, stem_to.y, -0.02)), piv.location + Vector((0, 0.06 * R, 0)), max(0.042 * R, 0.005), stem_hex, co)
    return piv


def stem(name, a, b, r, hexs, co, bend=0.0):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = '3D', r, 6, True
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(1)
    mid = (a + b) / 2 + Vector((bend, 0, 0))
    for p, co_ in zip(sp.bezier_points, (a, b)):
        p.co = co_
        p.handle_left = p.handle_right = co_ * 0.6 + mid * 0.4
    ob = bpy.data.objects.new(name, cu)
    cu.materials.append(paper(hexs))
    co.objects.link(ob)
    return ob


def leaf_soft(t):
    """lancet with a full belly and a short soft point"""
    if t <= 0 or t >= 1:
        return 0.0
    return (math.sin(math.pi * t ** 0.78)) ** 0.72 * (1 - 0.06 * t)


def leaf(base, tip, w, Y, hexs, co, lean=0.1, twist=0, curl=0.05, crease=0.24, thin=0.22, side=0.0):
    """base, tip in reference pixels; w = width in pixels; lean = how far the tip comes towards the camera (x length)"""
    _n[0] += 1
    k = mpp(Y)
    P0 = at(base[0], base[1], Y)
    Lm = math.hypot(tip[0] - base[0], tip[1] - base[1]) * k
    P1 = at(tip[0], tip[1], Y - lean * Lm)
    if PAPER.get("root") and -.12 < P0.z < PAPER["root"]:          # close to the floor: the leaf grows out of it
        P0.z = .002
    yv = (P1 - P0).normalized()
    f = Vector((side, -1, 0.25)).normalized()
    zv = (f - yv * yv.dot(f)).normalized()
    xv = yv.cross(zv)
    bm = bmesh.new()
    blade_mesh(bm, Matrix.Rotation(math.radians(twist), 4, 'Y'), (P1 - P0).length, w * k, PAPER.get("leaf", leaf_prof), rows=40, cols=4, crease=crease * PAPER.get("crease", 1), curl=curl, wave=0.006, ph=random.uniform(0, 6))
    ob = obj("Leaf_%04d" % _n[0], bm, co, [paper(hexs, thin=thin), paper(mixhex(hexs, "#f4ffd0", 0.3))], loc=Vector((0, 0, 0)))
    ob.matrix_world = Matrix.Translation(P0) @ Matrix((xv, yv, zv)).transposed().to_4x4()
    solid(ob, max(0.010 * Lm, 0.0018))
    return ob


def rosette(bx, by, spec, Y, co, greens, w=0.36):
    """bush = explicit leaves; spec = [(angle_deg from up, length_px, depth_step), ...] drawn back to front, never crossing at the base"""
    for i, (ang, Lp, dz) in enumerate(spec):
        a = math.radians(ang)
        bx2 = bx + math.sin(a) * Lp * 0.05 + ang * 0.10
        leaf((bx2, by), (bx2 + math.sin(a) * Lp, by - math.cos(a) * Lp), Lp * w, Y + dz * mpp(Y) * 60, random.choice(greens), co,
             lean=0.06 + 0.1 * random.random(), twist=-ang * 0.25 + random.uniform(-8, 8))


def auto_bush(bx, by, n, l0, l1, Y, co, greens, spread=78, w=0.31):
    sp = []
    for i in range(n):
        u = (i + 0.5) / n * 2 - 1
        ang = u * spread + random.uniform(-5, 5)
        sp.append((ang, random.uniform(l0, l1) * (1 - 0.18 * abs(u)), 0))
    sp.sort(key=lambda s: -s[1])
    q0 = at(bx, by, Y)
    if PAPER.get("root") and q0.z > PAPER["root"] and co.name.startswith("60_"):      # a bush up in the air is pinned on its own dome card that stands on the floor
        k_ = mpp(Y + .07)
        fl = at(bx, by, Y + .07)
        hw, top_ = l1 * .62, by - l0 * .42
        base_ = by + fl.z / k_
        pts = [(bx + hw * math.cos(math.pi - math.pi * i / 60), by - (by - top_) * math.sin(math.pi * i / 60)) for i in range(61)]
        card("Hill_bush", pts + [(bx + hw, base_), (bx - hw, base_)], Y + .07, "#5c964a", coll("30_HILLS"), thick=.012)
    rosette(bx, by, [(a_, l_, 0.9 - 1.8 * i / max(1, n - 1)) for i, (a_, l_, _) in enumerate(sp)], Y, co, greens, w)


def tree(name, cx, top, base, half, Y, hexs, co, lobes=6, fold=0.30, lean=3.0):
    """folded tree: two flat halves meeting in a forward fold, scalloped outline with a round tip"""
    k = mpp(Y)
    fy = fold * half * k
    half *= 1.14
    H = base - top
    obs = []
    for sg, hx, ph in ((-1, mixhex(hexs, "#1f4010", 0.16), -.16), (1, mixhex(hexs, "#f2ff9a", 0.06), .10)):
        fr = [0] + [((i + ph * (1 if i < lobes else 0)) / lobes) ** 0.95 for i in range(1, lobes + 1)]
        ys = [top + H * q for q in fr]
        cus = [0] + [half * (.16 + .80 * q ** .82) for q in fr[1:]]
        prof = []
        h1 = ys[1] - ys[0]
        for i in range(25):                       # tip: a pointed arch with a small round end
            u_ = i / 24
            w = cus[1] * 1.10 * (math.sin(math.pi / 2 * min(1, u_ ** .72 / .86)) if u_ < .81 else 1 - .09 * ((u_ - .81) / .19) ** 2)
            prof.append((w, ys[0] + h1 * u_))
        prof[0] = (0, ys[0])
        for i in range(1, lobes):
            a_, b_ = (cus[i], ys[i]), (cus[i + 1], ys[i + 1])
            m = (max(a_[0], b_[0]) + half * .045, a_[1] * .40 + b_[1] * .60)
            prof += arc3(a_, m, b_, 22)[1:]
        bm = bmesh.new()
        rows = []
        for hw, y in prof:
            r_ = []
            x0 = cx - lean * (y - top) / H
            for q in (0, 0.25, .5, .75, 1.0):
                x_ = hw * q
                r_.append(bm.verts.new(at(x0 + sg * x_, y, Y - fy * (1 - x_ / half))))
            rows.append(r_)
        for i in range(len(rows) - 1):
            for j in range(4):
                q = [rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]]
                if sg < 0:
                    q.reverse()
                try:
                    bm.faces.new(q)
                except ValueError:
                    pass
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        ob = obj(name + ("_L" if sg < 0 else "_R"), bm, co, [paper(hx, thin=0.1), paper(mixhex(hx, "#f4ffd0", 0.55))])
        solid(ob, max(0.03, 4.5 * k))
        obs.append(ob)
    return obs


def box(name, M, sx, sy, sz, mat, co, bev=0.004):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1)))
    ob = obj(name, bm, co, [mat], loc=Vector((0, 0, 0)))
    ob.matrix_world = M
    if bev:
        bevel(ob, bev, 3, 40)
    return ob


def brick_box(name, K, ang, sx, sy, h, brick, hexs, mortar, cap, co, inner="#b58a4a"):
    """paper-brick pedestal with a hollow card tray on top. K = near floor corner, ang = direction of the right face"""
    bw, bh, gap, dep = brick
    a = math.radians(ang)
    u, v = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
    cs = [K, K + u * sx, K + u * sx + v * sy, K + v * sy]
    cen = (cs[0] + cs[2]) / 2
    R = Matrix.Rotation(a, 4, 'Z')
    box(name + "_core", Matrix.Translation(Vector((cen.x, cen.y, h / 2))) @ R, sx - 0.004, sy - 0.004, h, paper(mortar, bump=1.3), co, 0.003)
    rows = max(1, int(round(h / bh)))
    bh = h / rows
    shades = [hexs, mixhex(hexs, "#000000", 0.05), mixhex(hexs, "#ffffff", 0.07), mixhex(hexs, "#e08a1a", 0.10) if hexs.startswith("#f") else (mixhex(hexs, "#3f7a4a", 0.08) if int(hexs[3:5], 16) > int(hexs[1:3], 16) else mixhex(hexs, "#a8846c", 0.07))]
    for fi in range(4):
        A, B = cs[fi], cs[(fi + 1) % 4]
        dv = B - A
        ln = dv.length
        dv.normalize()
        o = Vector((dv.y, -dv.x, 0))
        if o.dot((A + B) / 2 - cen) < 0:
            o = -o
        bms = [bmesh.new() for _ in shades]
        for r in range(rows):
            x = -bw * (0.5 if r % 2 else 0.0) + random.uniform(-0.01, 0.01)
            while x < ln - 1e-4:
                w_ = bw * random.uniform(0.94, 1.06)
                x0, x1 = max(x, 0) + gap / 2, min(x + w_, ln) - gap / 2
                if x <= 0:
                    x0 = -dep
                if x + w_ >= ln:
                    x1 = ln + dep
                x += w_
                if x1 - x0 < gap * 1.5:
                    continue
                z0, z1 = r * bh + gap / 2 + random.uniform(-.001, .001), (r + 1) * bh - gap / 2
                d = dep * random.uniform(0.8, 1.2)
                bm = random.choice(bms)
                p = lambda xx, zz, oo: bm.verts.new(A + dv * xx + UPZ * zz + o * oo)
                q = [p(x0, z0, d), p(x1, z0, d), p(x1, z1, d), p(x0, z1, d), p(x0, z0, -.004), p(x1, z0, -.004), p(x1, z1, -.004), p(x0, z1, -.004)]
                for f_ in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
                    bm.faces.new([q[i] for i in f_])
        for i, bm in enumerate(bms):
            if not bm.verts:
                bm.free()
                continue
            ob = obj("%s_b%d_%d" % (name, fi, i), bm, co, [paper(shades[i], bump=1.4)], loc=Vector((0, 0, 0)))
            bevel(ob, min(gap * 0.35, dep * 0.6), 2, 40)
    cz, ov, wall, well, hexc = cap
    wl, wr, wf = wall if isinstance(wall, (tuple, list)) else (wall, wall, wall)     # rim width: left face side, right face side, back
    M0 = Matrix.Translation(Vector((cen.x, cen.y, 0))) @ R
    X, Yy = sx / 2 + ov, sy / 2 + ov
    bm = bmesh.new()

    def ring(k, z):         # k = 0: outer edge of the cap, 1: edge of the hole
        return [bm.verts.new((sx_ * (X - k * (wl if sx_ < 0 else wf)), sy_ * (Yy - k * (wr if sy_ < 0 else wf)), z)) for sx_, sy_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    r0, r1, r2, r3 = ring(0, h), ring(0, h + cz), ring(1, h + cz), ring(1, h + cz - well)
    bm.faces.new(list(reversed(r0)))
    for A_, B_, mi in ((r0, r1, 0), (r1, r2, 0), (r2, r3, 1)):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((A_[i], A_[j], B_[j], B_[i])).material_index = mi
    bm.faces.new(r3).material_index = 1
    cap_o = obj(name + "_cap", bm, co, [paper(hexc, bump=1.2), paper(mixhex(hexc, inner, 0.35))], loc=Vector((0, 0, 0)))
    cap_o.matrix_world = M0
    bevel(cap_o, min(0.006, cz * 0.06), 3, 40)
    return dict(cen=cen, u=u, v=v, top=h + cz)


def butterfly(cx, cy, s, Y, up, low, co, roll=0, yaw=0, pitch=-15, di=38):
    """flat cut-out wings (pointed upper, drop-shaped lower) folded up along the body"""
    _n[0] += 1
    S = s * mpp(Y)
    piv = bpy.data.objects.new("Butterfly_%d" % _n[0], None)
    piv.location = at(cx, cy, Y)
    piv.rotation_euler = (math.radians(pitch), math.radians(roll), math.radians(yaw))
    co.objects.link(piv)
    UPW = [(.012, .10), (.06, .165), (.143, .239), (.23, .295), (.308, .338), (.40, .372), (.466, .392), (.53, .402), (.556, .385), (.548, .33), (.515, .285), (.468, .25), (.448, .19), (.43, .13), (.39, .075), (.33, .037), (.20, .02), (.08, .02), (.012, .02)]
    LOW = [(.012, .02), (.10, .03), (.19, .03), (.28, .022), (.345, -.008), (.382, -.06), (.372, -.125), (.325, -.185), (.25, -.228), (.18, -.238), (.12, -.225), (.06, -.17), (.025, -.11), (.012, -.07)]
    for sd in (-1, 1):
        for pts, hx, dz in ((UPW, up, 0.0), (LOW, low, 0.012)):
            q = catmull(pts, 8)
            bm = bmesh.new()
            vs = [bm.verts.new((sd * x * S, -dz * S - .035 * S * (x / .55) ** 2, z * S)) for x, z in q]
            bm.faces.new(vs if sd > 0 else list(reversed(vs)))
            o = obj("%s_w" % piv.name, bm, co, [paper(hx, thin=0.15), paper(mixhex(hx, "#ffffff", 0.35))], loc=Vector((0, 0, 0)))
            md = o.modifiers.new("PaperThickness", 'SOLIDIFY')
            md.thickness, md.offset, md.use_rim, md.material_offset_rim = .014 * S, 0, True, 1
            o.rotation_euler = (0, 0, math.radians(-sd * di))
            o.parent = piv
    body = mixhex(up, "#f08a50", 0.42)
    for a_, b_, r_ in (((0, -.02, -.13), (0, -.03, .15), .026), ((0, -.03, .15), (-.10, -.05, .27), .0045), ((0, -.03, .15), (.10, -.05, .27), .0045)):
        o = stem(piv.name + "_b", Vector(a_) * S, Vector(b_) * S, r_ * S, body, co)
        o.parent = piv
    return piv


def tulip_cup(cx, cy, s, Y, hexs, co, stem_to=None, stem_hex="#5f9a4a", sx=1.0):
    """cut-out tulip: one card with four round lobes, bowed around its middle line"""
    if stem_to is not None and stem_to.y < Y + .02:
        Y = stem_to.y - .05
    k = s / 60 * mpp(Y) / 5.333
    out = []
    for sg in (((240, 378), (205, 377), (165, 362), (125, 330), (97, 285), (82, 232), (77, 175), (84, 125), (104, 101), (128, 103), (150, 124), (166, 158)),
               ((166, 158), (174, 124), (190, 102), (210, 94), (230, 104), (241, 126), (244, 166)),
               ((244, 166), (256, 136), (274, 114), (297, 108), (319, 119), (329, 145), (331, 189)),
               ((331, 189), (350, 168), (372, 154), (394, 151), (410, 166), (411, 203), (398, 257), (372, 308), (334, 348), (290, 371), (240, 378))):
        out += catmull(list(sg), 8)[:-1]
    piv = at(cx, cy, Y)
    bm = bmesh.new()
    bm.faces.new([bm.verts.new(((x - 243) * k * sx, 0, -(y - 236) * k)) for x, y in out])
    for i in range(-9, 10):
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(i * 17 * k * sx, 0, 0), plane_no=(1, 0, 0), dist=1e-6)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    W_ = 167 * k * sx
    for v in bm.verts:
        q = v.co.x / W_
        v.co.y = W_ * (.20 * q * q + .05 * (abs(q) - 1)) + .10 * v.co.z * q * q
    o = obj("Tulip_card", bm, co, [paper(hexs, thin=.10), paper(mixhex(hexs, "#ffffc0", .32))], loc=piv.copy())
    md = o.modifiers.new("PaperThickness", "SOLIDIFY")
    md.thickness, md.offset, md.use_rim, md.material_offset_rim = 5.5 * k, 0, True, 1
    foot = Vector((piv.x, Y + .06 * W_, 0)) if stem_to is None else Vector((stem_to.x, stem_to.y, -.02))
    stem("Tulip_stem", foot, piv + Vector((0, 8 * k, -130 * k)), 13 * k, stem_hex, co)


def _tris(o):
    M = o.matrix_world
    return [M @ v.co for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons]


def resolve(movers, solids, steps=(.994, .988, .982, .976, .97, .96, .95), verbose=True):
    """no paper may cut through a board or a pedestal: pieces that touch are slid towards the concept camera along their own
    view ray (same picture, new depth); what still collides is taken out"""
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    trees = []
    for o in solids:
        if o.type != 'MESH' or o.hide_render:
            continue
        v, p = _tris(o)
        t = BVHTree.FromPolygons(v, p)
        lo = Vector((min(a.x for a in v), min(a.y for a in v), min(a.z for a in v)))
        hi = Vector((max(a.x for a in v), max(a.y for a in v), max(a.z for a in v)))
        trees.append((t, lo, hi))
    moved = gone = 0

    def hits(v, p):
        lo = Vector((min(a.x for a in v), min(a.y for a in v), min(a.z for a in v)))
        hi = Vector((max(a.x for a in v), max(a.y for a in v), max(a.z for a in v)))
        me = None
        for t, l, h in trees:
            if any(lo[i] > h[i] or hi[i] < l[i] for i in range(3)):
                continue
            me = me or BVHTree.FromPolygons(v, p)
            if t.overlap(me):
                return True
        return False
    for o in movers:
        if o.type != 'MESH' or o.hide_render or not o.data.polygons:
            continue
        v, p = _tris(o)
        if not hits(v, p):
            continue
        for k in steps:
            q = [C.POS + (a - C.POS) * k for a in v]
            if not hits(q, p):
                M = Matrix.Translation(C.POS) @ Matrix.Scale(k, 4) @ Matrix.Translation(-C.POS)
                o.matrix_world = M @ o.matrix_world
                moved += 1
                break
        else:
            o.hide_render = True
            o.hide_viewport = True
            gone += 1
    if verbose:
        print("RESOLVE moved", moved, "removed", gone)


# ------------------------------------------------------------------ light, camera, render
def sun(name, direction, energy, ang, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, 'SUN')
    ld.energy, ld.angle, ld.color = energy, math.radians(ang), color
    ob = bpy.data.objects.new(name, ld)
    coll("90_LIGHT").objects.link(ob)
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = (-Vector(direction)).to_track_quat('-Z', 'Y')
    return ob


def world(col, e):
    w = bpy.data.worlds.new("W")
    try:
        w.use_nodes = True
    except Exception:
        pass
    b = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    b.inputs[0].default_value, b.inputs[1].default_value = tuple(col) + (1,), e
    C.sc.world = w


def camera(name, loc, az_deg, pitch_deg, f_px_4k, focus=None, fstop=None):
    cd = bpy.data.cameras.new(name)
    cd.sensor_width, cd.sensor_fit, cd.lens = 36.0, 'HORIZONTAL', f_px_4k * 36 / 3840
    cd.clip_start, cd.clip_end = 0.05, 3000
    if focus and fstop:
        cd.dof.use_dof, cd.dof.focus_distance, cd.dof.aperture_fstop, cd.dof.aperture_blades = True, focus, fstop, 0
    o = bpy.data.objects.new(name, cd)
    coll("90_LIGHT").objects.link(o)
    o.location = loc
    o.rotation_euler = (math.pi / 2 + math.radians(pitch_deg), 0, math.radians(az_deg) - math.pi / 2)
    return o


def resolve_leaves(leaves, cut=.34, steps=(.995, 1.005, .99, 1.01, .985, 1.015, .98, 1.02, .972, 1.028, .965, .955), verbose=True):
    """no leaf blade cuts through another one above its root: the later piece is slid along its view ray, small ones that still
    collide are taken out"""
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    C0 = C.POS

    def geo(o):
        M = o.matrix_world
        vs = [M @ v.co for v in o.data.vertices]
        L = max(v.co.y for v in o.data.vertices)
        ps = [tuple(q.vertices) for q in o.data.polygons if q.center.y > cut * L]
        return vs, ps, (M.to_3x3() @ Vector((0, L, 0))).length
    done = []
    moved = gone = left = 0
    todo = sorted([o for o in leaves if not o.hide_render], key=lambda o: -(o.matrix_world.translation - C0).length)
    for o in todo:
        vs, ps, L = geo(o)

        def clash(q):
            lo = [min(a[i] for a in q) for i in range(3)]
            hi = [max(a[i] for a in q) for i in range(3)]
            me = None
            for t, l, h in done:
                if any(lo[i] > h[i] or hi[i] < l[i] for i in range(3)):
                    continue
                me = me or BVHTree.FromPolygons(q, ps)
                if len(t.overlap(me)) > 2:
                    return True
            return False
        q = vs
        if clash(vs):
            for k in steps:
                q = [C0 + (a - C0) * k for a in vs]
                if not clash(q):
                    o.matrix_world = Matrix.Translation(C0) @ Matrix.Scale(k, 4) @ Matrix.Translation(-C0) @ o.matrix_world
                    moved += 1
                    break
            else:
                q = vs
                if L < .55:
                    o.hide_render = o.hide_viewport = True
                    gone += 1
                    continue
                left += 1
        done.append((BVHTree.FromPolygons(q, ps), [min(a[i] for a in q) for i in range(3)], [max(a[i] for a in q) for i in range(3)]))
    if verbose:
        print("RESOLVE leaves", len(todo), "moved", moved, "removed", gone, "left", left)


def depth_map(path, cam, zf, pct=100):
    """16-bit map for a lens blur: 0.5 = focus distance zf, 1 = far away, 0 = half of zf or nearer"""
    sc = C.sc
    m = bpy.data.materials.new("DEPTH")
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    nt.nodes.clear()
    cd, dv, sb, em, out = (nt.nodes.new(t) for t in ("ShaderNodeCameraData", "ShaderNodeMath", "ShaderNodeMath", "ShaderNodeEmission", "ShaderNodeOutputMaterial"))
    dv.operation, sb.operation = 'DIVIDE', 'SUBTRACT'
    dv.inputs[0].default_value = .5 * zf
    nt.links.new(cd.outputs["View Z Depth"], dv.inputs[1])
    sb.inputs[0].default_value = 1.0
    nt.links.new(dv.outputs[0], sb.inputs[1])
    sb.use_clamp = True
    nt.links.new(sb.outputs[0], em.inputs[0])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    vl = bpy.context.view_layer
    old = (sc.view_settings.view_transform, sc.cycles.use_denoising, sc.cycles.samples, cam.data.dof.use_dof, sc.render.image_settings.color_mode, sc.render.film_transparent)
    vl.material_override = m
    sc.view_settings.view_transform, sc.cycles.use_denoising, sc.cycles.samples, cam.data.dof.use_dof = 'Raw', False, 16, False
    sc.render.image_settings.color_mode, sc.render.film_transparent = 'BW', False
    sc.camera, sc.render.resolution_percentage, sc.render.filepath = cam, pct, path
    bpy.ops.render.render(write_still=True)
    vl.material_override = None
    sc.view_settings.view_transform, sc.cycles.use_denoising, sc.cycles.samples, cam.data.dof.use_dof, sc.render.image_settings.color_mode, sc.render.film_transparent = old
    print("DEPTH", path)


def render(path, cam, pct=100, smp=256, transparent=False, bounces=8):
    sc = C.sc
    r = sc.render
    r.engine = 'CYCLES'
    sc.camera = cam
    r.resolution_x, r.resolution_y, r.resolution_percentage = 3840, 2160, pct
    cy = sc.cycles
    cy.samples, cy.use_adaptive_sampling, cy.adaptive_threshold = smp, True, 0.008
    cy.use_denoising = True
    try:
        cy.denoiser, cy.denoising_input_passes, cy.denoising_prefilter = 'OPENIMAGEDENOISE', 'RGB_ALBEDO_NORMAL', 'ACCURATE'
    except Exception:
        pass
    cy.max_bounces, cy.diffuse_bounces, cy.transmission_bounces = bounces, bounces, 4
    cy.use_light_tree = PAPER.get("light_tree", True)
    cy.filter_width = 1.1
    cy.sample_clamp_indirect = PAPER.get("clamp", 6)
    r.film_transparent = transparent
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = 'PNG', 'RGBA' if transparent else 'RGB', '16'
    try:
        pr = bpy.context.preferences.addons['cycles'].preferences
        pr.compute_device_type = 'OPTIX'
        pr.get_devices()
        for d in pr.devices:
            d.use = d.type != 'CPU'
        cam.data.dof.use_dof = os.environ.get('FLU_DOF') == '1'
        cy.device = 'CPU' if os.environ.get('FLU_DEV') == 'CPU' else 'GPU'      # FLU_DEV=CPU: leave the graphics card to another job
        cy.denoising_use_gpu = False
    except Exception as e:
        print("GPU", e)
    r.filepath = path
    bpy.ops.render.render(write_still=True)
    print("RENDERED", path)
