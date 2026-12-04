# Pencil town, fully modelled (walls, single shingles, mouldings, planks, veined paper plants, castle hill).
# blender -b --python tools/town3d.py -- <project> <out.png> [pct] [samples] [cam H01|H02]
# Reference pixel space: 2400x1350 (the reference still = the H01 plate at 1:1).
import bpy, bmesh, sys, os, math, random, json
from mathutils import Vector, Matrix
a = sys.argv[sys.argv.index("--") + 1:]
ROOT, OUT = a[0], a[1]
PCT, SMP = int(a[2]) if len(a) > 2 else 50, int(a[3]) if len(a) > 3 else 64
CAMN = a[4] if len(a) > 4 else "H01"
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pc
from pc import *

setup(2400, 1350, 2827.3 * .625, 1.1047, 2.7408)
random.seed(5)
SKY, FAR, HOUSE, FLOOR, PLANT, HERO = (coll(n) for n in ("10_SKY", "20_FAR", "30_HOUSES", "40_FLOOR", "60_PLANTS", "70_HERO"))
PAPER.update(fibre=.55, tooth=1.0, mottle=.8, scale=1.0, spec=.08, clamp=2.5, light_tree=False)

WALL, TRIM, ROOF, FLOORC = "#dec6b4", "#dac3b1", "#d1b9ae", "#a79389"
SAGE, CREAM, STEMC = "#a39b82", "#e8d0bb", "#968f7a"


def scl(h, f):
    h = h.lstrip("#")
    o = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        l_ = (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4) * f
        o.append(int(round(255 * min(1, (l_ * 12.92 if l_ <= .0031308 else 1.055 * l_ ** (1 / 2.4) - .055)))))
    return "#%02x%02x%02x" % tuple(o)



# ------------------------------------------------------------------ planes, boxes
class VP:
    """vertical plane through the floor points A, B"""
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


def wbox(name, vp, u0, u1, z0, z1, o0, o1, mat, co, bev=.004):
    c_ = vp.P((u0 + u1) / 2, (z0 + z1) / 2, (o0 + o1) / 2)
    M = Matrix.Translation(c_) @ Matrix.Rotation(math.atan2(vp.u.y, vp.u.x), 4, 'Z')
    return box(name, M, abs(u1 - u0), abs(o1 - o0), abs(z1 - z0), mat, co, bev)


def hang_banner(ob, z_cap, tuck=.010):
    """review 12-04 (user: the banner floated on the wall with no starting point): like in the reference it hangs from under the cap -
    the whole banner is raised until its top runs .01 m up into the cap, so the overhang hides where it starts"""
    bpy.context.view_layer.update()
    top = max((ob.matrix_world @ v.co).z for v in ob.data.vertices)
    ob.location.z += z_cap + tuck - top
    print("BANNER raised", round(z_cap + tuck - top, 3), "m to the cap at", round(z_cap, 3))


def wcard(name, vp, pts, o0, o1, mat, co, bev=.003, uz=False):
    """outline on a wall plane (reference pixels or (u,z)), extruded from o0 to o1"""
    q = [p if uz else vp.uz(*p, out=(o0 + o1) / 2) for p in pts]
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


wallm = lambda h=WALL: paper(h, emboss=.16, bump=.9)
trimm = lambda h=TRIM: paper(h, emboss=.10, bump=.8)


# ------------------------------------------------------------------ roof made of single card shingles
def slope(name, E0, E1, R0, R1, rows, sw, hexs, th=.016, board=.03, edge=TRIM):
    e, w = E1 - E0, R0 - E0
    nrm = e.cross(w).normalized()
    if nrm.z < 0:
        nrm = -nrm
    L_, H_ = e.length, w.length
    bm = bmesh.new()
    q = [E0, E1, E0 + e + w, E0 + w]
    t_ = [bm.verts.new(p) for p in q]
    b_ = [bm.verts.new(p - nrm * board) for p in q]
    bm.faces.new(t_)
    bm.faces.new(list(reversed(b_)))
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((t_[i], b_[i], b_[j], t_[j]))
    bd = obj(name + "_board", bm, HOUSE, [trimm(edge)])
    bevel(bd, .004, 2, 40)
    shades = [hexs, mixhex(hexs, "#ffffff", .07), mixhex(hexs, "#6b5348", .06), mixhex(hexs, "#f0d8c0", .18)]
    bms = [bmesh.new() for _ in shades]
    for r in range(rows):
        b0, b1 = r / rows - (.018 / H_ if r == 0 else .012 / H_), min(1.0, (r + 1.22) / rows)
        x = -sw * random.uniform(.1, .8)
        while x < L_ - 1e-3:
            wd = sw * random.uniform(.72, 1.32)
            if L_ - (x + wd) < sw * .25:
                wd = L_ - x
            g = .0035
            a0, a1 = max(x, -.012) + g, min(x + wd, L_ + .012) - g
            x += wd
            if a1 - a0 < .03:
                continue
            lo = th * 1.15 + random.uniform(0, th * .45)
            j0, j1 = random.uniform(-.006, .006) / H_ * 1.0, random.uniform(-.010, .010) / H_
            c0, c1 = random.choice((0, 0, 0, random.uniform(.2, .8))) * th, random.choice((0, 0, 0, random.uniform(.2, .8))) * th
            pt = lambda A_, B_, h: E0 + e * (A_ / L_) + w * B_ + nrm * h
            # 4 columns so the card can bow a little
            bm = random.choice(bms)
            cols = 4
            top, bot = [], []
            bow = random.uniform(-.2, .5) * th
            for i in range(cols + 1):
                u_ = i / cols
                A_ = a0 + (a1 - a0) * u_
                h0 = lo + c0 * (1 - u_) ** 2 + c1 * u_ ** 2 + bow * (1 - (2 * u_ - 1) ** 2) * .5
                B0 = b0 + j0 * (1 - u_) + j1 * u_
                top.append((bm.verts.new(pt(A_, B0, h0 + th)), bm.verts.new(pt(A_, (b0 + b1) / 2, h0 * .5 + th)), bm.verts.new(pt(A_, b1, .004 + th))))
                bot.append((bm.verts.new(pt(A_, B0, h0)), bm.verts.new(pt(A_, (b0 + b1) / 2, h0 * .5)), bm.verts.new(pt(A_, b1, .004))))
            for i in range(cols):
                for k in range(2):
                    bm.faces.new((top[i][k], top[i + 1][k], top[i + 1][k + 1], top[i][k + 1]))
                    bm.faces.new((bot[i][k + 1], bot[i + 1][k + 1], bot[i + 1][k], bot[i][k]))
                bm.faces.new((bot[i][0], bot[i + 1][0], top[i + 1][0], top[i][0]))
                bm.faces.new((top[i][2], top[i + 1][2], bot[i + 1][2], bot[i][2]))
            for i, fl in ((0, 0), (cols, 1)):
                for k in range(2):
                    vs = (bot[i][k], top[i][k], top[i][k + 1], bot[i][k + 1])
                    bm.faces.new(vs if not fl else tuple(reversed(vs)))
    for i, bm in enumerate(bms):
        if not bm.verts:
            bm.free()
            continue
        o = obj("%s_sh%d" % (name, i), bm, HOUSE, [paper(shades[i], emboss=.08, bump=1.0)])
        bevel(o, .0035, 2, 50)


def house(nm, A, B, v, D, he, hr, axis, rows, sw, go=.10, eo=.12, rc=.5, roof=ROOF, back=True, th=.016, gob=None):
    """A,B floor corners of the facade; v = unit direction of the depth; axis 'u' ridge parallel to AB, 'v' gable on AB"""
    A, B = Vector((A.x, A.y, 0)), Vector((B.x, B.y, 0))
    u = (B - A)
    Lu = u.length
    u.normalize()
    v = Vector((v[0], v[1], 0)).normalized()
    gob = go if gob is None else gob
    F = [A, B, B + v * D, A + v * D]
    bm = bmesh.new()
    lo = [bm.verts.new(p) for p in F]
    hi = [bm.verts.new(p + UPZ * he) for p in F]
    if axis == 'v':
        r0, r1 = A + u * Lu * rc, A + u * Lu * rc + v * D
        R = [bm.verts.new(r0 + UPZ * hr), bm.verts.new(r1 + UPZ * hr)]
        bm.faces.new((lo[0], lo[1], hi[1], R[0], hi[0]))
        bm.faces.new((lo[2], lo[3], hi[3], R[1], hi[2]))
        bm.faces.new((lo[1], lo[2], hi[2], hi[1]))
        bm.faces.new((lo[3], lo[0], hi[0], hi[3]))
        bm.faces.new((hi[0], R[0], R[1], hi[3]))
        bm.faces.new((hi[1], hi[2], R[1], R[0]))
    else:
        r0, r1 = A + v * D / 2, B + v * D / 2
        R = [bm.verts.new(r0 + UPZ * hr), bm.verts.new(r1 + UPZ * hr)]
        bm.faces.new((lo[0], lo[1], hi[1], hi[0]))
        bm.faces.new((lo[2], lo[3], hi[3], hi[2]))
        bm.faces.new((lo[1], lo[2], hi[2], R[1], hi[1]))
        bm.faces.new((lo[3], lo[0], hi[0], R[0], hi[3]))
        bm.faces.new((hi[0], hi[1], R[1], R[0]))
        bm.faces.new((hi[2], hi[3], R[0], R[1]))
    w = obj(nm + "_walls", bm, HOUSE, [wallm("#dfc7b5" if nm == "H1" else WALL)])
    bevel(w, .007, 3, 30)
    up = UPZ * .012
    if axis == 'v':
        for s_, base in ((0, A), (1, B)):
            et = base + UPZ * he
            rt = r0 + UPZ * hr
            d = (et - rt)
            d = d.normalized() * (d.length + eo)
            E, Rr = rt + d + up, rt + up
            slope("%s_roof%d" % (nm, s_), E - v * go, E + v * (D + gob), Rr - v * go, Rr + v * (D + gob), rows, sw, roof, th)
    else:
        for s_, base, ds in ((0, A, v), (1, A + v * D, -v)):
            if s_ and not back:
                continue
            et = base + UPZ * he
            rt = r0 + UPZ * hr
            d = (et - rt)
            d = d.normalized() * (d.length + eo)
            E, Rr = rt + d + up, rt + up
            slope("%s_roof%d" % (nm, s_), E - u * go, E + u * (Lu + gob), Rr - u * go, Rr + u * (Lu + gob), rows, sw, roof, th)
    return dict(A=A, B=B, u=u, v=v, Lu=Lu, D=D, he=he, hr=hr, r0=r0 + UPZ * hr, vp=VP(A, B))


# ------------------------------------------------------------------ details
GLASS = ["#5d7ba3", "#6a88ad", "#7a8aa6", "#8b8580", "#7288ab"]
_w = [0]


def window(vp, x0, y0, x1, y1, nx=2, ny=2, cw=.26, lint=True, arch=False, scale=1.0):
    """x0..y1 = glass in reference pixels"""
    _w[0] += 1
    nm = "Window_%02d" % _w[0]
    u0, zt = vp.uz(x0, (y0 + y1) / 2)[0], 0
    u1 = vp.uz(x1, (y0 + y1) / 2)[0]
    if u0 > u1:
        u0, u1 = u1, u0
    xm = (x0 + x1) / 2
    zt, zb = vp.uz(xm, y0)[1], vp.uz(xm, y1)[1]
    g = u1 - u0
    c_ = cw * g
    t_ = max(.02, .16 * c_ + .018)
    pw, ph = g / nx, (zt - zb) / ny
    for i in range(nx):
        for j in range(ny):
            wbox(nm + "_pane", vp, u0 + i * pw, u0 + (i + 1) * pw, zb + j * ph, zb + (j + 1) * ph, .001, .006, paper(random.choice(GLASS), emboss=.25), HOUSE, 0)
    m = max(.010, .085 * g)
    fr = t_ * .75
    for i in range(nx + 1):
        x = u0 + i * pw
        wbox(nm + "_mull", vp, x - m / 2, x + m / 2, zb - m / 2, zt + m / 2, .0, fr * (1 if i in (0, nx) else .8), trimm(), HOUSE, .003)
    for j in range(ny + 1):
        z = zb + j * ph
        wbox(nm + "_rail", vp, u0 - m / 2, u1 + m / 2, z - m / 2, z + m / 2, .0, fr * (.98 if j in (0, ny) else .78), trimm(), HOUSE, .003)
    for s_, x in ((-1, u0 - m / 2), (1, u1 + m / 2)):      # casing
        wbox(nm + "_case", vp, min(x, x + s_ * c_), max(x, x + s_ * c_), zb - m, zt + m, 0, t_, trimm(), HOUSE, .004)
    ox0, ox1 = u0 - m / 2 - c_, u1 + m / 2 + c_
    h = .17 * g
    if lint:
        wbox(nm + "_lintel1", vp, ox0 - .03 * g, ox1 + .03 * g, zt + m * .5, zt + m * .5 + h * .75, 0, t_ * 1.35, trimm(), HOUSE, .004)
        wbox(nm + "_lintel2", vp, ox0 - .11 * g, ox1 + .11 * g, zt + m * .5 + h * .75, zt + m * .5 + h * 1.65, 0, t_ * 2.0, trimm(), HOUSE, .005)
    else:
        wbox(nm + "_head", vp, ox0, ox1, zt + m * .5, zt + m * .5 + c_, 0, t_, trimm(), HOUSE, .004)
    wbox(nm + "_sill", vp, ox0 - .09 * g, ox1 + .09 * g, zb - m * .5 - h * 1.25, zb - m * .5, 0, t_ * 2.0, trimm(), HOUSE, .005)
    return u0, u1, zb, zt


_c = [0]


def chimney(N, ang, sx, sy, z0, z1, cap, ov, pot=False):
    """N = near bottom corner (xy), ang = direction of the right face (deg); body z0..z1, then cap"""
    _c[0] += 1
    nm = "Chimney_%02d" % _c[0]
    t_ = math.radians(ang)
    u, v = Vector((math.cos(t_), math.sin(t_), 0)), Vector((-math.sin(t_), math.cos(t_), 0))
    cen = Vector((N.x, N.y, 0)) + u * sx / 2 + v * sy / 2
    R = Matrix.Rotation(t_, 4, 'Z')
    box(nm, Matrix.Translation(cen + UPZ * (z0 + z1) / 2) @ R, sx, sy, z1 - z0, wallm(), HOUSE, .006)
    box(nm + "_cap", Matrix.Translation(cen + UPZ * (z1 + cap / 2)) @ R, sx + 2 * ov, sy + 2 * ov, cap, trimm(), HOUSE, .008)
    if pot:
        box(nm + "_pot", Matrix.Translation(cen + UPZ * (z1 + cap + cap * .3)) @ R, sx * .5, sy * .5, cap * .7, trimm(), HOUSE, .005)


def chim_px(xn, yb, xl, xr, yt, ang, Y, capf=.16, ovf=.10, pot=False):
    """near edge at pixel xn, body from xl to xr, bottom (hidden or on a roof) yb, top of the cap yt, at depth Y"""
    N = at(xn, yb, Y)
    t_ = math.radians(ang)
    u, v = Vector((math.cos(t_), math.sin(t_), 0)), Vector((-math.sin(t_), math.cos(t_), 0))

    def reach(d, x):
        k = (x - C.W / 2) / C.F        # (N.x + s d.x) = k (N.y + s d.y) with the small pitch ignored
        k2 = (N.x / N.y) / ((xn - C.W / 2) / C.F)
        k *= k2
        return abs((k * N.y - N.x) / (d.x - k * d.y))
    sx, sy = reach(u, xr), reach(v, xl)
    ztop = at(xn, yt, Y).z
    w_ = (sx + sy) / 2
    cap = capf * w_ * 1.6
    chimney(N, ang, sx, sy, N.z - .5, ztop - cap, cap, ovf * w_, pot)


# plants: flat card leaves with pressed veins + tapered stems
def leaf_mat(hexs):
    k = ("leafcard", hexs)
    if k in pc._M:
        return pc._M[k]
    m = paper(hexs, thin=.10, key="veined")
    nt = m.node_tree
    N, L = nt.nodes.new, nt.links.new
    bp = next(n for n in nt.nodes if n.type == 'BUMP')
    hs = next(n for n in nt.nodes if n.type == 'HUE_SAT')
    uv = N("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    sp = N("ShaderNodeSeparateXYZ")
    L(uv.outputs[0], sp.inputs[0])

    def op(o, x, y=None):
        n = N("ShaderNodeMath")
        n.operation = o
        for i, q in enumerate((x, y)):
            if q is None:
                continue
            if isinstance(q, (int, float)):
                n.inputs[i].default_value = q
            else:
                L(q, n.inputs[i])
        return n.outputs[0]
    x = op('ABSOLUTE', op('SUBTRACT', sp.outputs[0], .5))           # 0 at the midrib, .5 at the rim (constant metric across the leaf)
    mid = op('SUBTRACT', 1.0, op('MINIMUM', op('DIVIDE', x, .035), 1.0))
    s = op('SUBTRACT', sp.outputs[1], op('MULTIPLY', x, .62))        # side veins run up and outwards
    fr = op('ABSOLUTE', op('SUBTRACT', op('FRACT', op('MULTIPLY', s, 5.0)), .5))
    side = op('SUBTRACT', 1.0, op('MINIMUM', op('DIVIDE', fr, .075), 1.0))
    side = op('MULTIPLY', side, op('LESS_THAN', x, .36))
    side = op('MULTIPLY', side, op('GREATER_THAN', s, .10))
    v_ = op('MAXIMUM', mid, op('MULTIPLY', side, .7))
    old = bp.inputs["Height"].links[0].from_socket
    ad = N("ShaderNodeMath")
    ad.operation = 'MULTIPLY_ADD'
    L(v_, ad.inputs[0])
    ad.inputs[1].default_value = -2.6
    L(old, ad.inputs[2])
    L(ad.outputs[0], bp.inputs["Height"])
    val = hs.inputs["Value"].links[0].from_socket
    dk = op('SUBTRACT', val, op('MULTIPLY', v_, .16))
    L(dk, hs.inputs["Value"])
    pc._M[k] = m
    return m


def leaf_outline(t):      # pointed both ends, widest at 45 %
    if t <= 0 or t >= 1:
        return 0.0
    return math.sin(math.pi * t ** .88) ** .86


_l = [0]


def leafcard(P0, P1, W, nrm, hexs, co, th=.005, cup=.10, curl=.05, rim=None):
    _l[0] += 1
    yv = (P1 - P0)
    L_ = yv.length
    yv.normalize()
    zv = (nrm - yv * yv.dot(nrm)).normalized()
    xv = yv.cross(zv)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    rows, cols = 36, 4
    grid = []
    for i in range(rows + 1):
        q = i / rows
        t = .5 - .5 * math.cos(math.pi * q)
        w = W / 2 * leaf_outline(t)
        grid.append([(bm.verts.new((w * j / cols, L_ * t, -cup * w * (1 - abs(j / cols)) + curl * L_ * t * t)), (.5 + .5 * j / cols * leaf_outline(t), t)) for j in range(-cols, cols + 1)])
    for i in range(rows):
        for j in range(2 * cols):
            q = [grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]]
            try:
                f = bm.faces.new([p[0] for p in q])
            except ValueError:
                continue
            f.smooth = True
            for lp, p in zip(f.loops, q):
                lp[uvl].uv = p[1]
    o = obj("LeafCard_%04d" % _l[0], bm, co, [leaf_mat(hexs), paper(rim or mixhex(hexs, "#ffffff", .35))], loc=Vector((0, 0, 0)))
    o.matrix_world = Matrix.Translation(P0) @ Matrix((xv, yv, zv)).transposed().to_4x4()
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.to_mesh(o.data)
    bm.free()
    md = o.modifiers.new("T", 'SOLIDIFY')
    md.thickness, md.offset, md.use_rim, md.material_offset_rim = th, 0, True, 1
    bevel(o, th * .35, 2, 60)
    return o


def tube(name, pts, r0, r1, hexs, co):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps, cu.resolution_u = '3D', 1.0, 5, True, 16
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(len(pts) - 1)
    for i, (b, p) in enumerate(zip(sp.bezier_points, pts)):
        b.co = p
        b.handle_left_type = b.handle_right_type = 'AUTO'
        b.radius = r0 + (r1 - r0) * i / (len(pts) - 1)
    o = bpy.data.objects.new(name, cu)
    cu.materials.append(paper(hexs))
    co.objects.link(o)
    return o


class Flat:      # upright plane facing the camera at depth Y
    def __init__(s, Y):
        s.Y, s.n = Y, Vector((0, -1, 0))

    def hit(s, x, y, out=0.0):
        return at(x, y, s.Y - out)


def plant(nm, pl, stems, leaves, co, hexs=SAGE, stemhex=STEMC, r=3.4, out=0.0, depth=.05, th=.006, rim=None):
    """stems = list of pixel polylines (base first); leaves = (bx,by,tx,ty,width px[,hex])"""
    k = mpp(pl.Y if hasattr(pl, "Y") else pl.hit(*stems[0][0]).y)
    S3, samples = [], []
    for i, st in enumerate(stems):
        pts = catmull(st, 10) if len(st) > 2 else st
        for q in pts:
            samples.append((q[0], q[1]))
        P = [pl.hit(x, y, out) for x, y in pts[::4] + ([pts[-1]] if (len(pts) - 1) % 4 else [])]
        main = r * (1.0 if i == 0 else .82)
        tube("%s_stem%d" % (nm, i), P, main * k, main * k * .42, stemhex, co)
    for i, lf in enumerate(leaves):
        bx, by, tx, ty, w = lf[:5]
        hx = lf[5] if len(lf) > 5 else hexs
        # petiole: from a stem sample below the leaf base
        best, bd = None, 1e9
        for sx_, sy_ in samples:
            d = math.hypot(sx_ - bx, sy_ - by)
            pen = 0 if sy_ >= by - 2 else 60
            if abs(d - 0) + pen + (0 if sy_ > by + .25 * d else 25) < bd:
                bd, best = d + pen + (0 if sy_ > by + .25 * d else 25), (sx_, sy_)
        o_ = out + random.uniform(.004, depth)
        P0 = pl.hit(bx, by, o_)
        L_ = math.hypot(tx - bx, ty - by) * k
        P1 = pl.hit(tx, ty, o_ + L_ * random.uniform(-.05, .22))
        if best and math.hypot(best[0] - bx, best[1] - by) > 3:
            bx2, by2 = best
            dx, dy = tx - bx, ty - by
            dl = math.hypot(dx, dy)
            mid = (bx - dx / dl * .45 * math.hypot(bx - bx2, by - by2), by - dy / dl * .45 * math.hypot(bx - bx2, by - by2))
            tube("%s_pet%d" % (nm, i), [pl.hit(bx2, by2, out), pl.hit(mid[0] * .75 + bx2 * .25, mid[1] * .75 + by2 * .25, (out + o_) / 2), P0 + (P1 - P0) * .04], r * .55 * k, r * .36 * k, stemhex, co)
        leafcard(P0, P1, w * k, pl.n + UPZ * .1 + Vector((random.uniform(-.15, .15), 0, 0)), hx, co, th=th, rim=rim, cup=random.uniform(.04, .14), curl=random.uniform(0, .05))


# ------------------------------------------------------------------ ground, sky
bm = bmesh.new()
bm.faces.new([bm.verts.new(p) for p in ((-40, -8, 0), (40, -8, 0), (40, 30, 0), (-40, 30, 0))])
obj("Floor", bm, FLOOR, [paper(FLOORC, bump=.8, emboss=.20)], loc=Vector((0, 0, 0)))
SY = 24.0
bm = bmesh.new()
bm.faces.new([bm.verts.new(p) for p in ((-40, SY, -2), (40, SY, -2), (40, SY, 26), (-40, SY, 26))])
SKYH = "#5b74a4"
obj("Sky", bm, SKY, [paper(SKYH, bump=.5, emboss=.15)], loc=Vector((0, 0, 0)))


def cloud_out(circ, base):
    """circles (cx, cy, r) left to right sitting on a flat base -> outline with clean arcs"""
    pts = []
    n = len(circ)

    def meet(p, q):
        (x0, y0, r0), (x1, y1, r1) = p, q
        d = math.hypot(x1 - x0, y1 - y0)
        a_ = (r0 * r0 - r1 * r1 + d * d) / (2 * d)
        h = math.sqrt(max(0, r0 * r0 - a_ * a_))
        mx, my = x0 + a_ * (x1 - x0) / d, y0 + a_ * (y1 - y0) / d
        c1 = (mx + h * (y1 - y0) / d, my - h * (x1 - x0) / d)
        c2 = (mx - h * (y1 - y0) / d, my + h * (x1 - x0) / d)
        return c1 if c1[1] < c2[1] else c2
    J = [meet(circ[i], circ[i + 1]) for i in range(n - 1)]
    for i, (cx, cy, r) in enumerate(circ):
        t0 = math.atan2(J[i - 1][1] - cy, J[i - 1][0] - cx) if i else math.pi / 2
        t1 = math.atan2(J[i][1] - cy, J[i][0] - cx) if i < n - 1 else math.pi / 2
        t0 = t0 % (2 * math.pi)
        t1 = t1 % (2 * math.pi)
        if i == n - 1:
            t1 = 2 * math.pi + math.pi / 2
        if t1 < t0:
            t1 += 2 * math.pi
        m = 40
        pts += [(cx + r * math.cos(t0 + (t1 - t0) * k / m), cy + r * math.sin(t0 + (t1 - t0) * k / m)) for k in range(m + (i == n - 1))]
    return pts


CL = "#d9bda8"
c1 = [(833, 222, 15), (862, 213, 24), (935, 196, 52), (1067, 182, 95), (1212, 186, 66), (1300, 203, 37), (1362, 213, 24), (1396, 222, 15)]
c2 = [(1587, 249, 13), (1608, 244, 20), (1636, 237, 26), (1690, 238, 40), (1752, 232, 48), (1822, 246, 36), (1862, 250, 19), (1877, 250, 13)]
card("Cloud_L", cloud_out(c1, 237), SY - .5, CL, SKY, .10, edge=.15)
card("Cloud_R", cloud_out(c2, 262), SY - .5, CL, SKY, .10, edge=.15)
card("SunDisc", [(1955 + 66 * math.cos(t * math.pi / 90), 95 + 67 * math.sin(t * math.pi / 90)) for t in range(180)], SY - .4, CL, SKY, .10, edge=.15)

# ------------------------------------------------------------------ castle hill
HB = ["#6f90c8", "#8aa6d2", "#7797cb", "#5f82bd", "#93acd4"]
BUSH = [scl(h, 1.12) for h in ("#5b78a8", "#6884b2", "#4f6c9c", "#7690ba", "#88a0c4")]


def ridge_card(nm, pts, base, Y, hexs, thick=.06):
    card(nm, catmull(pts, 16) + [(pts[-1][0], base), (pts[0][0], base)], Y, scl(hexs, .76), FAR, thick, edge=.12)


def bushes(x0, x1, yfun, r0, r1, n, Y, rows=2, pal=BUSH):
    for k in range(rows):
        for i in range(n):
            x = x0 + (x1 - x0) * (i + random.uniform(.1, .9)) / n
            r = random.uniform(r0, r1)
            y = yfun(x) + k * r * .9 + random.uniform(-r, r) * .25
            m = 48
            card("Bush", [(x + r * math.cos(2 * math.pi * t / m), y + r * 1.02 * math.sin(2 * math.pi * t / m)) for t in range(m)], Y - .10 * k - random.uniform(0, .08), random.choice(pal), FAR, .03, edge=.16)


ln = lambda p: (lambda x: p[0][1] + (p[1][1] - p[0][1]) * (x - p[0][0]) / (p[1][0] - p[0][0]))
ridge_card("HillBack", [(1130, 470), (1240, 452), (1400, 455), (1520, 430), (1640, 408), (1760, 398), (1900, 405), (2010, 425), (2130, 450)], 760, 20.6, "#7f9cc9")
bushes(1170, 1480, ln(((1170, 440), (1480, 448))), 12, 20, 22, 20.4, 2)
bushes(1500, 1600, ln(((1500, 428), (1600, 398))), 12, 18, 9, 20.4, 2)
bushes(1950, 2010, ln(((1950, 385), (2010, 420))), 12, 18, 6, 20.4, 2)
ridge_card("HillMain", [(1480, 460), (1560, 436), (1640, 415), (1720, 402), (1800, 396), (1880, 402), (1950, 418), (2000, 440), (2060, 470)], 760, 19.0, "#7394cc")
for nm, pts, b, hx in (("Sw1", [(1640, 440), (1720, 418), (1800, 412), (1880, 424), (1960, 446)], 470, "#86a3d4"), ("Sw2", [(1560, 470), (1640, 446), (1720, 440), (1800, 452), (1870, 474)], 500, "#6788c4"),
                       ("Sw3", [(1740, 470), (1820, 446), (1900, 446), (1990, 470)], 500, "#9ab2da"), ("Sw4", [(1500, 500), (1580, 474), (1660, 470), (1740, 490)], 540, "#8ba7d6")):
    ridge_card(nm, pts, b, 18.96 - .05 * int(nm[-1]), hx, .03)
ridge_card("HillLow", [(1180, 520), (1260, 498), (1360, 500), (1440, 480), (1560, 476), (1700, 486), (1800, 478), (1900, 470), (2000, 482), (2100, 500)], 800, 18.4, "#7d9bcb")
bushes(1180, 1420, ln(((1180, 512), (1420, 506))), 12, 20, 16, 18.3, 2)
bushes(1560, 1700, ln(((1560, 486), (1700, 492))), 10, 16, 12, 18.3, 2)
bushes(1800, 1990, ln(((1800, 470), (1990, 462))), 11, 17, 15, 18.3, 3)
bushes(1790, 1890, ln(((1790, 700), (1890, 690))), 16, 24, 7, 13.6, 2)

CW, CR = "#f0d4bc", "#767c92"


def pxbox(nm, x0, x1, yt, yb, Y, dep, mat, bev=.004, yaw=0.0):
    p0, p1 = at(x0, yb, Y), at(x1, yt, Y)
    cx, w, h = (p0.x + p1.x) / 2, abs(p1.x - p0.x), abs(p1.z - p0.z)
    M = Matrix.Translation((cx, Y + dep / 2, (p0.z + p1.z) / 2)) @ Matrix.Rotation(math.radians(yaw), 4, 'Z')
    return box(nm, M, w, dep, h, mat, FAR, bev)


def pyramid(nm, x0, x1, yb, yp, Y, dep, hexs, ridge=0.0):
    p0, p1, pk = at(x0, yb, Y), at(x1, yb, Y), at((x0 + x1) / 2, yp, Y)
    w = p1.x - p0.x
    bm = bmesh.new()
    cs = [bm.verts.new((x, y, p0.z)) for x, y in ((p0.x, Y - .05), (p1.x, Y - .05), (p1.x, Y + dep + .05), (p0.x, Y + dep + .05))]
    c0 = bm.verts.new((pk.x - w * ridge / 2, Y + dep / 2, pk.z))
    if ridge:
        c1_ = bm.verts.new((pk.x + w * ridge / 2, Y + dep / 2, pk.z))
        for f in ((cs[0], cs[1], c1_, c0), (cs[1], cs[2], c1_), (cs[2], cs[3], c0, c1_), (cs[3], cs[0], c0), tuple(reversed(cs))):
            bm.faces.new(f)
    else:
        for f in ((cs[0], cs[1], c0), (cs[1], cs[2], c0), (cs[2], cs[3], c0), (cs[3], cs[0], c0), tuple(reversed(cs))):
            bm.faces.new(f)
    o = obj(nm, bm, FAR, [paper(hexs)])
    bevel(o, .004, 2, 30)
    return pk


def slit(x, y, w, h, Y, arch=False, hx="#8c93a8"):
    pts = [(x - w / 2, y + h / 2), (x - w / 2, y - h / 2)]
    if arch:
        pts += [(x - w / 2 * math.cos(math.pi * t / 14), y - h / 2 - w / 2 * math.sin(math.pi * t / 14)) for t in range(1, 14)]
    pts += [(x + w / 2, y - h / 2), (x + w / 2, y + h / 2)]
    card("Slit", pts, Y - .012, hx, FAR, .010)


def tower(x0, x1, yt, yb, yp, Y, wins=2, finial=True):
    k = mpp(Y)
    w = (x1 - x0) * k
    pxbox("Tower", x0, x1, yt, yb, Y, w, paper(CW), .004)
    pk = pyramid("TowerRoof", x0 - 4, x1 + 4, yt, yp, Y, w, CR)
    if finial:
        stem("Finial", pk - UPZ * .02, pk + UPZ * 9 * k, 1.1 * k, "#6a7086", FAR)
    for i in range(wins):
        slit(x0 + (x1 - x0) * (i + 1) / (wins + 1), yt + 7, 3.2, 6, Y)


def hall(x0, x1, yt, yb, yr, Y, dep=.5, wins=4, arch=None, ridge=.8):
    pxbox("Hall", x0, x1, yt, yb, Y, dep, paper(CW), .004)
    pyramid("HallRoof", x0 - 4, x1 + 4, yt, yr, Y, dep, CR, ridge)
    for i in range(wins):
        slit(x0 + (x1 - x0) * (i + .6) / wins, yt + 9, 3.2, 6, Y)
    if arch:
        slit(arch, yb - 11, 9, 14, Y, True)


CY = 19.3
hall(1651, 1715, 378, 425, 354, CY, arch=1690)
hall(1752, 1798, 366, 420, 352, CY - .15, wins=3, arch=1773)
hall(1838, 1892, 366, 425, 346, CY, wins=5, arch=1870)
tower(1718, 1747, 345, 420, 323, CY - .25, 2)
tower(1757, 1776, 340, 372, 320, CY + .05, 2)
tower(1796, 1837, 320, 425, 290, CY - .3, 3)
slit(1831 - 18 + 18, 396, 10, 18, CY - .3, True)
tower(1598, 1625, 385, 430, 366, CY - .2, 2)
pxbox("Hall", 1581, 1600, 408, 435, CY - .1, .3, paper(CW))
pyramid("HallRoof", 1578, 1604, 408, 396, CY - .1, .3, CR, .4)
hall(1628, 1652, 398, 430, 388, CY, wins=2)
hall(1884, 1912, 385, 425, 376, CY, wins=2)
tower(1914, 1945, 372, 425, 350, CY - .2, 2)
hall(1938, 1960, 400, 432, 388, CY - .1, wins=2)
pxbox("CastleWall", 1585, 1955, 412, 440, CY - .05, .2, paper(CW))
for x0, x1, yt, yp in ((1693, 1731, 472, 448), (1829, 1876, 472, 440)):
    tower(x0, x1, yt, 540, yp, 17.6, 2)
tower(1897, 1920, 496, 540, 474, 17.8, 1)

# ------------------------------------------------------------------ houses
PV = lambda deg: (math.sin(math.radians(deg)), math.cos(math.radians(deg)))      # direction, degrees from straight ahead (+ right)
Z = lambda x, y, Y: at(x, y, Y).z
X = lambda x, Y: at(x, C.H / 2, Y)

# H1 big house left
A1, B1 = floor_pt(97, 1142), floor_pt(585, 1046)
n1 = VP(A1, B1)
v1 = -n1.n
h1 = house("H1", A1, B1, v1, 2.75, 2.46, 3.72, 'u', 5, .52, go=.20, eo=.22, th=.022)
window(n1, 327, 532, 460, 787, 2, 3)
# H2
A2, B2 = X(652, 7.75), X(963, 8.75)
h2 = house("H2", A2, B2, PV(-64), 3.3, Z(652, 496, 7.75), VP(A2, B2).uz(835, 272)[1], 'v', 6, .46, go=.12, eo=.14, rc=.52, th=.018)
for r in ((795, 403, 832, 470), (793, 540, 834, 617), (746, 685, 788, 770)):
    window(h2["vp"], *r)
# H3
A3, B3 = X(995, 9.4), X(1180, 10.2)
h3 = house("H3", A3, B3, PV(-66), 2.8, Z(995, 528, 9.4), VP(A3, B3).uz(1110, 386)[1], 'v', 6, .42, go=.10, eo=.12, rc=.55)
for r in ((1083, 470, 1107, 522), (1041, 600, 1068, 655), (1109, 604, 1135, 656)):
    window(h3["vp"], *r)
# H5 (upper row)
A5, B5 = X(1440, 12.0), X(1580, 12.5)
h5 = house("H5", A5, B5, PV(-72), 1.75, Z(1440, 562, 12.0), VP(A5, B5).uz(1517, 468)[1], 'v', 6, .36, go=.09, eo=.11, rc=.5)
for r in ((1503, 520, 1519, 546), (1463, 578, 1480, 610), (1533, 583, 1547, 596)):
    window(h5["vp"], *r)
# H8, H8b (upper row right)
A8b, B8b = X(1735, 13.4), X(1990, 13.2)
house("H8b", A8b, B8b, PV(0), 2.2, Z(1800, 610, 13.3), Z(1800, 520, 14.4), 'u', 6, .36, go=.1, eo=.12)
A8, B8 = X(1695, 11.6), X(1848, 12.0)
h8 = house("H8", A8, B8, PV(-70), 2.4, Z(1695, 606, 11.6), VP(A8, B8).uz(1768, 520)[1], 'v', 6, .36, go=.09, eo=.11, rc=.5)
window(h8["vp"], 1754, 584, 1774, 616)
vp = h8["vp"]
wcard("H8_arch", vp, [(1800, 686)] + [(1812 - 12 * math.cos(math.pi * t / 20), 650 - 13 * math.sin(math.pi * t / 20)) for t in range(21)] + [(1824, 686)], 0, .012, paper("#8ba3c4"), HOUSE)
# H4 low house in the middle
A4, B4 = X(1268, 9.9), X(1440, 10.2)
h4 = house("H4", A4, B4, PV(-42), 1.6, Z(1268, 684, 9.9), Z(1180, 562, 10.5), 'u', 6, .36, go=.09, eo=.10)
window(h4["vp"], 1321, 722, 1350, 773)
g4 = VP(A4, A4 + Vector((*PV(-42), 0)) * 1.6)
window(g4, 1193, 678, 1207, 703, lint=False)
# H6
A6, B6 = X(1595, 9.25), X(1800, 9.3)
h6 = house("H6", A6, B6, PV(-46), 1.6, Z(1595, 697, 9.25), Z(1502, 601, 9.85), 'u', 6, .36, go=.09, eo=.11)
window(h6["vp"], 1634, 735, 1663, 787)
g6 = VP(A6, A6 + Vector((*PV(-46), 0)) * 1.6)
window(g6, 1490, 670, 1518, 716)
# low wall
Al, Bl = floor_pt(1793, 992), floor_pt(1888, 986)
Kl = floor_pt(1710, 983)
vl = VP(Kl, Al)
zc = vl.uz(1793, 745)[1]
bm = bmesh.new()
vr = VP(Al, Bl)
box_w = [Kl, Al, Bl, Kl + (Bl - Al)]
for nm, z0, z1, g in (("LowWall", 0, zc, 0), ("LowWall_cap", zc, zc + .10, .035)):
    cen = sum((Vector((p.x, p.y, 0)) for p in box_w), Vector()) / 4
    bm = bmesh.new()
    q = [Vector((p.x, p.y, 0)) for p in box_w]
    q = [p + ((p - cen).normalized() * g * 1.41) for p in q]
    lo, hi = [bm.verts.new(p + UPZ * z0) for p in q], [bm.verts.new(p + UPZ * z1) for p in q]
    bm.faces.new(hi)
    bm.faces.new(list(reversed(lo)))
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    o = obj(nm, bm, HOUSE, [wallm() if g == 0 else trimm()])
    bevel(o, .006, 3, 30)
# H9
A9, B9 = floor_pt(1888, 985), floor_pt(2117, 1004)
d9 = (B9 - A9).normalized()
B9 = B9 + d9 * 1.2
n9 = VP(A9, B9)
h9 = house("H9", A9, B9, PV(60), 3.0, n9.uz(1900, 628)[1], 2.92, 'u', 5, .40, go=.16, eo=.16)
window(n9, 2030, 680, 2076, 805, 2, 3, cw=.2)
# big house right
P0, P1 = floor_pt(2053, 1115), floor_pt(2400, 1165)
ur = (P1 - P0).normalized()
nr = VP(P0, P1)
back = -nr.n
Ar = P0 + back * .42
t_ = 0
for i in range(400):          # wall corner at x = 2117
    q = Ar + ur * (i * .005)
    px = 1200 + C.F * q.x / q.y
    if px >= 2112:
        Ar = q
        break
Br = Ar + ur * 3.4
hr_ = house("HR", Ar, Br, back, 3.2, 2.92, 4.25, 'u', 5, .50, go=.24, eo=.24, th=.022)
wr = VP(Ar, Br)
window(wr, 2268, 298, 2344, 442, 2, 2, cw=.30)
# plinth
PL = VP(P0, P1)
wbox("Plinth", PL, 0, 4.2, 0, .105, -.62, 0, trimm(scl(TRIM, .82)), HOUSE, .010)
# door with arch
uL, _ = wr.uz(2287, 900)
zs = wr.uz(2287, 742)[1]
rad = .46
uc = uL + rad
zb = .105
arcp = lambda r, n=40: [(uc - r * math.cos(math.pi * t / n), zs + r * math.sin(math.pi * t / n)) for t in range(n + 1)]
for i in range(8):                                  # planks
    x0, x1 = uL + i * 2 * rad / 8, uL + (i + 1) * 2 * rad / 8
    f = lambda x: zs + math.sqrt(max(0, rad * rad - (x - uc) ** 2))
    top = [(x0 + (x1 - x0) * t / 8, f(x0 + (x1 - x0) * t / 8)) for t in range(9)]
    q = [(x0 + .0025, zb)] + [(max(x0 + .0025, min(x1 - .0025, x)), z) for x, z in top] + [(x1 - .0025, zb)]
    wcard("Door_plank", wr, q, .004, .022 + random.uniform(-.002, .002), trimm(scl(TRIM, .88)), HOUSE, .0035, uz=True)
fw = wr.uz(2287, 900)[0] - wr.uz(2238, 900)[0]
wcard("Door_back", wr, [(uL, zb)] + arcp(rad) + [(uL + 2 * rad, zb)], .0, .006, paper("#8d7767"), HOUSE, 0, uz=True)
wcard("Door_frame", wr, [(uL - fw, zs)] + arcp(rad + fw) + [(uL + 2 * rad, zs)] + list(reversed(arcp(rad))), 0, .075, trimm(), HOUSE, .006, uz=True)
for u0 in (uL - fw, uL + 2 * rad):
    wbox("Door_pilaster", wr, u0, u0 + fw, zb, zs - .05, 0, .075, trimm(), HOUSE, .006)
    wbox("Door_impost", wr, u0 - .03, u0 + fw + .03, zs - .075, zs + .03, 0, .125, trimm(), HOUSE, .007)
# brass handle
BR = bpy.data.materials.new("Brass")
try:
    BR.use_nodes = True
except Exception:
    pass
pb = next(n for n in BR.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
pb.inputs["Base Color"].default_value = lin("#8a6a3c") + [1]
pb.inputs["Metallic"].default_value, pb.inputs["Roughness"].default_value = 1.0, .38
hu, hz = wr.uz(2311, 862)
wbox("Handle_plate", wr, hu - .022, hu + .022, hz - .115, hz + .115, .02, .032, BR, HOUSE, .008)
o = tube("Handle", [wr.P(hu, hz + .07, .03), wr.P(hu, hz + .062, .075), wr.P(hu, hz, .088), wr.P(hu, hz - .062, .075), wr.P(hu, hz - .07, .03)], .012, .012, "#8a6a3c", HOUSE)
o.data.materials.clear()
o.data.materials.append(BR)
# faceted vase
vb = Vector(wr.hit(2122, 1080, .25))
vb.z = .105
k = mpp(vb.y)
prof = [(34, 0), (30, 4), (47, 62), (44, 66), (25, 108), (25, 112), (37, 120), (37, 128), (29, 128), (22, 112)]
bm = bmesh.new()
seg = 8
rings = [[bm.verts.new((r * k * math.cos(2 * math.pi * (i + .5) / seg), r * k * math.sin(2 * math.pi * (i + .5) / seg), z * k)) for i in range(seg)] for r, z in prof]
for r0, r1 in zip(rings, rings[1:]):
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
bm.faces.new(list(reversed(rings[0])))
bm.faces.new(rings[-1])
o = obj("Vase", bm, HOUSE, [trimm()], loc=vb)
bevel(o, .004, 3, 18)

# chimneys
A_ = math.degrees(math.atan2(h1["u"].y, h1["u"].x))
chim_px(357, 232, 280, 440, 69, A_ - 18, 7.0)
chim_px(668, 322, 588, 735, 139, 47, 8.9)
chim_px(545, 300, 516, 565, 241, 45, 10.4)
chim_px(950, 420, 905, 995, 325, 45, 10.6)
chim_px(1090, 384, 1070, 1112, 345, 45, 11.6)
chim_px(1150, 440, 1136, 1160, 408, 45, 13)
chim_px(1360, 486, 1339, 1385, 428, 45, 12.4)
chim_px(1478, 470, 1453, 1500, 411, 45, 12.6)
chim_px(1225, 575, 1205, 1246, 531, 45, 12.2)
chim_px(1362, 598, 1336, 1388, 522, 45, 10.6, pot=True)
chim_px(1662, 630, 1632, 1695, 540, 45, 10.0, pot=True)
chim_px(1582, 540, 1565, 1600, 493, 45, 13.2)
chim_px(1615, 515, 1600, 1636, 480, 45, 14)
chim_px(1765, 512, 1750, 1782, 480, 45, 13.6)
chim_px(1912, 525, 1897, 1930, 490, 45, 14.2)
chim_px(2048, 468, 1996, 2096, 342, 38, 9.2)

# ------------------------------------------------------------------ hero block (measured stage block)
pr = json.load(open(os.path.join(ROOT, "project.json"), encoding="utf-8"))
bk, cH = pr["block"], pr["cameras"]["H01"]
yaw0 = cH["yaw"]
rot = math.pi / 2 - yaw0


def b2s(x, y):          # block frame -> scene
    dx, dy = x - cH["pos"][0], y - cH["pos"][1]
    return Vector((math.cos(rot) * dx - math.sin(rot) * dy, math.sin(rot) * dx + math.cos(rot) * dy, 0))


BA, BB = bk["a"], bk["b"]
K, SXB, SYB = floor_pt(1197, 1322), 1.22, 1.28
ANG = math.degrees(rot)
h2c = pr["cameras"]["H02"]
hp = b2s(h2c["pos"][0], h2c["pos"][1])
FWD = float(a[5]) if len(a) > 5 else .5
TURN = float(a[6]) if len(a) > 6 else 8.0
H2POS, H2AZ = Vector((hp.x * FWD, hp.y * FWD, h2c["pos"][2])), 90 + TURN
if CAMN == "H02":            # the measured stage block, seen exactly as in the plate
    r2 = math.radians(H2AZ) - h2c["yaw"]
    ox, oy = -h2c["pos"][0], -h2c["pos"][1]
    K = Vector((H2POS.x + math.cos(r2) * ox - math.sin(r2) * oy, H2POS.y + math.sin(r2) * ox + math.cos(r2) * oy, 0))
    ANG, SXB, SYB = math.degrees(r2), BA, BB
CAPT = .100
nb = len(bpy.data.objects)
_n0 = set(o.name for o in bpy.data.objects)
brick_box("Block", K, ANG, SXB, SYB, 1.0 - CAPT, (.50, .18, .006, .004), "#e2cab6", "#8f7664", (CAPT, bk["overhang"], .20, .42, "#d8bfab"), HERO, inner="#a58c78")
if CAMN == "H01":    # review 12-04: the reference-sized block stood .64 m nearer than the real one, so the performers seemed to rise in front of
    _rs = random.getstate()        # its rim. The measured block (project.json) is used, its rim fitted to the cut line of the key (.22 m left
    for o in [o for o in bpy.data.objects if o.name not in _n0]:           # side, .14 m right side, top +4 mm: gen/grain/rimfit.py). The first block is built and thrown
        bpy.data.objects.remove(o, do_unlink=True)                          # away only so that everything after it keeps its random numbers.
    K, SXB, SYB = b2s(0, 0), BA, BB
    brick_box("Block", K, ANG, SXB, SYB, 1.0 - CAPT, (.50, .18, .006, .004), "#e2cab6", "#8f7664", (CAPT + .004, bk["overhang"], (.22, .14, .14), .42, "#d8bfab"), HERO, inner="#a58c78")
    random.setstate(_rs)
    print("H01 BLOCK measured", tuple(round(c, 3) for c in K), round(SXB, 3), round(SYB, 3))
# banner on the right face
fr = VP(K, K + Vector((math.cos(math.radians(ANG)), math.sin(math.radians(ANG)), 0)) * BA)
if CAMN == "H01":
    wcard("Banner", fr, [(1328, 868), (1442, 864), (1446, 1092), (1392, 1018), (1332, 1107)], .006, .020, paper("#cb827c", emboss=.12), HERO, .003)
    hang_banner(bpy.data.objects["Banner"], 1.0 - CAPT)

# ------------------------------------------------------------------ plants
pl = Flat(depth_of(1161))
plant("VineL", pl, [[(73, 1160), (66, 1106), (81, 1044), (94, 987), (100, 925), (97, 831), (81, 787), (78, 712), (84, 675), (94, 625), (119, 575), (150, 527)],
                    [(97, 815), (112, 775), (135, 750), (165, 726)], [(95, 1000), (110, 968), (150, 932)], [(119, 575), (126, 565), (124, 553)]],
      [(152, 527, 207, 457, 36), (124, 553, 112, 486, 32), (85, 589, 40, 523, 34), (145, 582, 215, 548, 30), (64, 671, 16, 606, 36), (112, 643, 175, 604, 30), (133, 733, 140, 662, 33),
       (165, 726, 228, 668, 36), (76, 800, 31, 737, 38), (142, 773, 229, 764, 44), (134, 914, 155, 848, 34), (150, 932, 216, 887, 38), (80, 950, 35, 883, 40), (118, 995, 184, 960, 36)], PLANT, r=5)
plant("VineL2", pl, [[(64, 1160), (60, 1110), (44, 1068), (38, 1041)]], [(38, 1041, 11, 986, 26), (50, 1065, 68, 1023, 22), (25, 1062, -8, 1035, 24)], PLANT, r=3.6)
plant("VineL3", pl, [[(137, 1158), (137, 1110), (142, 1080), (153, 1057)]], [(140, 1075, 119, 1028, 24), (153, 1057, 181, 1014, 26), (128, 1100, 92, 1075, 22), (157, 1081, 199, 1061, 22), (153, 1116, 190, 1097, 22)], PLANT, r=3.6)
pl = Flat(depth_of(1132))
plant("VineL4", pl, [[(209, 1111), (210, 1060), (220, 1030), (230, 998)]], [(228, 997, 201, 956, 28), (245, 991, 286, 950, 26), (206, 1041, 175, 999, 28), (247, 1025, 297, 1003, 26), (228, 1072, 275, 1054, 24)], PLANT, r=3.6)
pl = Flat(depth_of(1066))
plant("VineM", pl, [[(633, 1050), (624, 990), (615, 955), (625, 895), (640, 850), (645, 780), (636, 720)], [(626, 1048), (614, 975), (604, 915)]],
      [(634, 716, 615, 664, 26), (628, 756, 592, 714, 28), (653, 753, 686, 706, 28), (625, 809, 587, 764, 28), (659, 806, 696, 764, 28), (656, 859, 698, 823, 28), (591, 897, 561, 852, 28),
       (608, 903, 609, 859, 20), (584, 937, 534, 916, 26), (597, 978, 545, 959, 26)], PLANT, r=4)
plant("VineM2", pl, [[(656, 1049), (659, 1000), (670, 955), (677, 930)]], [(655, 943, 645, 900, 22), (677, 928, 700, 886, 26), (682, 946, 728, 916, 24), (667, 990, 677, 950, 20), (682, 981, 731, 966, 24)], PLANT, r=3.4)
pl = Flat(depth_of(1010))
plant("VineB", pl, [[(900, 1010), (903, 800), (911, 750), (918, 722)]], [(918, 725, 925, 685, 20), (900, 750, 878, 719, 18), (922, 750, 950, 722, 18), (892, 784, 863, 755, 18), (922, 787, 952, 764, 18), (888, 850, 858, 826, 20), (918, 850, 946, 824, 20), (888, 915, 860, 896, 20), (916, 925, 944, 904, 20), (890, 975, 866, 958, 18), (912, 980, 936, 964, 18)], PLANT, r=3)
pl = Flat(depth_of(972))
plant("VineR1", pl, [[(1552, 971), (1553, 930), (1550, 880), (1545, 840), (1553, 798)]], [(1554, 797, 1553, 769, 16), (1566, 828, 1586, 802, 18), (1562, 862, 1594, 844, 16), (1584, 897, 1610, 881, 16),
                                                                                         (1580, 920, 1609, 912, 14), (1569, 940, 1597, 934, 14), (1540, 850, 1520, 826, 14)], PLANT, r=2.8)
plant("VineR2", pl, [[(1688, 972), (1685, 920), (1688, 880), (1694, 852)]], [(1694, 850, 1700, 819, 18), (1680, 869, 1664, 842, 16), (1672, 890, 1645, 874, 16), (1694, 872, 1709, 860, 14), (1664, 915, 1637, 908, 14),
                                                                           (1697, 906, 1709, 888, 14), (1669, 938, 1640, 933, 14), (1697, 934, 1712, 922, 14)], PLANT, r=2.8)
plant("VineR3", Flat(9.1), [[(1487, 960), (1488, 800), (1484, 770)]], [(1479, 762, 1464, 728, 18), (1492, 781, 1510, 754, 18), (1475, 781, 1450, 761, 16), (1506, 803, 1525, 787, 14), (1476, 850, 1455, 825, 16), (1502, 850, 1522, 826, 16), (1474, 905, 1452, 885, 16), (1503, 910, 1524, 890, 16)], PLANT, r=2.6)
pl = Flat(depth_of(1006))
plant("VineH9", pl, [[(1959, 1005), (1958, 940), (1955, 880), (1948, 842)], [(1975, 1005), (1978, 975), (1986, 952)], [(1955, 1000), (1944, 965), (1925, 945)]],
      [(1941, 841, 1916, 802, 26), (1959, 866, 1983, 829, 26), (1953, 875, 1903, 847, 24), (1941, 909, 1901, 884, 24), (1969, 906, 1997, 874, 26), (1919, 941, 1886, 916, 24), (1937, 956, 1930, 922, 20),
       (1922, 961, 1886, 948, 20), (1978, 956, 1975, 922, 20), (1989, 947, 2017, 917, 24), (1994, 975, 2029, 961, 22)], PLANT, r=3.4)


class OnWall:
    def __init__(s, vp, out):
        s.vp, s.o, s.n = vp, out, vp.n

    def hit(s, x, y, out=0.0):
        return s.vp.hit(x, y, s.o + out)


plant("VineHR", OnWall(wr, .06), [[(2211, 1086), (2208, 1030), (2219, 980), (2212, 930), (2196, 860), (2189, 800), (2195, 740), (2200, 700), (2194, 650), (2190, 612)], [(2209, 1050), (2194, 985), (2172, 945)]],
      [(2193, 612, 2162, 549, 36), (2212, 650, 2236, 595, 34), (2194, 653, 2153, 612, 34), (2177, 690, 2128, 647, 34), (2206, 734, 2231, 697, 28), (2178, 778, 2144, 731, 34), (2162, 819, 2121, 775, 36),
       (2201, 839, 2228, 787, 32), (2174, 875, 2121, 841, 38), (2215, 887, 2234, 853, 26), (2165, 940, 2125, 903, 34), (2180, 950, 2181, 906, 26), (2219, 994, 2234, 953, 24)], PLANT, r=5)
SG = SAGE
pl = Flat(depth_of(1304))
plant("HeroA", pl, [[(812, 1304), (803, 1262), (786, 1228), (768, 1192), (757, 1163)], [(806, 1275), (801, 1210), (794, 1160), (781, 1124)], [(790, 1236), (774, 1220), (755, 1212)]],
      [(780, 1122, 724, 1064, 46, "#b0a58c"), (757, 1162, 696, 1119, 42), (753, 1211, 692, 1182, 38), (803, 1159, 833, 1106, 40)], HERO, CREAM, CREAM, r=6.5, th=.008, rim="#fbe8d2")
pl = Flat(depth_of(1310))
plant("HeroB", pl, [[(868, 1310), (866, 1240), (875, 1170), (882, 1110), (887, 1052)]],
      [(885, 1050, 855, 976, 50), (897, 1069, 949, 995, 52), (871, 1117, 820, 1047, 50), (898, 1144, 967, 1081, 50), (856, 1206, 808, 1159, 46), (855, 1268, 806, 1228, 38)], HERO, CREAM, CREAM, r=7, th=.008, rim="#fbe8d2")
plant("HeroC", pl, [[(886, 1310), (900, 1270), (925, 1235), (948, 1214)]],
      [(898, 1256, 909, 1184, 42), (944, 1215, 956, 1151, 40), (953, 1217, 1025, 1167, 44), (926, 1259, 1000, 1261, 46)], HERO, CREAM, CREAM, r=6, th=.008, rim="#fbe8d2")
pl = Flat(depth_of(1294))
plant("HeroD", pl, [[(1502, 1295), (1497, 1265), (1487, 1236), (1472, 1216)]], [(1475, 1241, 1412, 1206, 36), (1475, 1217, 1436, 1175, 32), (1494, 1244, 1506, 1192, 26)], HERO, SG, STEMC, r=4.6, th=.007)
plant("HeroE", pl, [[(1528, 1293), (1530, 1240), (1542, 1190), (1556, 1150), (1574, 1119)], [(1533, 1235), (1524, 1185), (1509, 1156)]],
      [(1509, 1156, 1469, 1102, 44), (1503, 1181, 1456, 1152, 34), (1525, 1159, 1556, 1108, 36), (1574, 1119, 1602, 1059, 40), (1584, 1134, 1639, 1106, 34), (1572, 1187, 1637, 1172, 34), (1553, 1242, 1614, 1231, 34)],
      HERO, SG, STEMC, r=5.5, th=.007)

# ------------------------------------------------------------------ light
KEYE, FILLE = 2.15, 1.15
key = sun("KEY_right", (1.66, -.55, 1.0), KEYE, 2.2, (1.0, .93, .84))
fill = sun("KEY_left_for_right_houses", (-.9, -1.0, .95), FILLE * 1.35, 3.0, (1.0, .93, .84))
soft = sun("FRONT_soft", (.1, -1, .45), 1.9, 30, (1.0, .96, .93))
lsoft = sun("LEFT_soft", (-1, -.8, .7), .30, 50, (1.0, .96, .93))
kfl = sun("KEY_floor", (1.66, -.55, 1.0), 2.5, 2.2, (1.0, .93, .84))
world((.86, .90, 1.0), .47)
right = [o for o in HOUSE.objects if o.name.startswith(("HR", "H9", "Plinth", "Door", "Handle", "Vase"))]
wx = lambda o: o.matrix_world.translation.x if o.type == "MESH" else 0
bpy.context.view_layer.update()
rightset = set(o.name for o in right)
for o in list(HOUSE.objects):
    if o.name.startswith(("Window", "Chimney")):
        w = o.matrix_world.translation
        if w.x > 2.75 and w.y < 10:
            rightset.add(o.name)
for o in PLANT.objects:
    if o.name.startswith(("VineHR", "VineH9")) or (o.name.startswith("LeafCard") and o.matrix_world.translation.x > 2.9 and o.matrix_world.translation.y < 9):
        rightset.add(o.name)
cR, cL, cB = bpy.data.collections.new("LL_right"), bpy.data.collections.new("LL_left"), bpy.data.collections.new("LL_blockers")
for o in bpy.data.objects:
    if o.type not in ("MESH", "CURVE"):
        continue
    if o.name in rightset or o.name.startswith(("Sky", "Cloud", "SunDisc")):
        cR.objects.link(o)
    if o.name not in rightset:
        if not o.name.startswith(("Sky", "Cloud", "SunDisc")):
            cL.objects.link(o)
        if not o.name.startswith(("H9", "HR")):
            cB.objects.link(o)
cF, cNF = bpy.data.collections.new("LL_floor"), bpy.data.collections.new("LL_notfloor")
for o in bpy.data.objects:
    if o.type in ("MESH", "CURVE"):
        (cF if o.name == "Floor" else cNF).objects.link(o)
kfl.light_linking.receiver_collection = cF
soft.light_linking.receiver_collection = cNF
lsoft.light_linking.receiver_collection = cNF
for o in bpy.data.objects:          # the two houses on the right do not block the main light (cheated set wall); no shadow linking: it is noisy
    if o.name.startswith(("H9", "HR", "Door", "Plinth", "Handle", "Vase")) or (o.name.startswith("Chimney") and o.name in rightset):
        o.visible_shadow = False
key.light_linking.receiver_collection = cL
fill.light_linking.receiver_collection = cR
# the shadow the right house throws on the plaza, as in the reference (unseen gobo above it)
gz = 1.6
D_ = Vector((1.66, -.55, 1.0))
bm = bmesh.new()
bm.faces.new([bm.verts.new(floor_pt(x, y) + D_ * gz) for x, y in ((1738, 1066), (1900, 1048), (2140, 1030), (2200, 1140), (2053, 1114), (1900, 1090))])
gb = obj("Gobo", bm, FLOOR, [paper("#000000")])
gb.visible_camera = gb.visible_diffuse = gb.visible_glossy = False
cB.objects.link(gb)

# ------------------------------------------------------------------ cameras
cams = dict(H01=camera("CAM_H01", C.POS, 90, 2.7408, 2827.3, 5.2, 4.0),
            H02=camera("CAM_H02", H2POS, H2AZ, math.degrees(h2c["pitch"]), h2c["f_px"], 4.5, 5.6))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
C.sc.camera = cams[CAMN]
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "out", "sets", "TOWN_full3d_%s.blend" % CAMN), compress=True)
print("OBJECTS", len(bpy.data.objects))
render(OUT, cams[CAMN], PCT, SMP)
