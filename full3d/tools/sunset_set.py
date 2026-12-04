# The set itself (executed by sunset3d.py, which holds the materials and the modelling helpers).
pr = json.load(open(os.path.join(ROOT, "project.json"), encoding="utf-8"))
bk, g8 = pr["block"], pr["cameras"]["G08"]
rot = math.pi / 2 - g8["yaw"]


def b2s(x, y):
    dx, dy = x - g8["pos"][0], y - g8["pos"][1]
    return Vector((math.cos(rot) * dx - math.sin(rot) * dy, math.sin(rot) * dx + math.cos(rot) * dy, 0))


K = b2s(0, 0)
U = (b2s(1, 0) - K).normalized()
VV = (b2s(0, 1) - K).normalized()
BA, BB, BH, CT, OV = bk["a"], bk["b"], bk["body_h"], bk["cap_t"], bk["overhang"]
ANG = math.degrees(math.atan2(U.y, U.x))

# ------------------------------------------------------------------ terrace floor + parapet
line = [(-5.2, 3.0), (-4.6, 4.6), (-4.0, 5.75), (-3.45, 6.45)]
line += [tuple(floor_pt(x, y).xy) for x, y in ((340, 1050), (400, 1044), (500, 1035), (600, 1037), (700, 1044), (825, 1053), (1000, 1067), (1250, 1085), (1482, 1102), (1700, 1121), (1900, 1152))]
line += [(2.55, 4.45), (3.3, 3.6), (4.2, 2.2), (5.0, .5)]
cur = catmull(line, 10)
cur = [Vector((p[0], p[1], 0)) for p in cur]
bm = bmesh.new()
fl = [bm.verts.new(p + (p - Vector((0, 3, 0))).normalized() * .12) for p in cur] + [bm.verts.new(Vector(q)) for q in ((5.4, -3, 0), (-5.6, -3, 0))]
bm.faces.new(fl)
floor_m = mat("floor", COL["floor"], 2.6, .07, rough=.52, spec=.38, var=.16, edge=0, dirt=0, haze=0, det=.95).copy()
t = NT(floor_m)          # a little deeper on the left, lighter towards the sun side
b = next(n for n in floor_m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
src = b.inputs["Base Color"].links[0].from_socket
g_ = t.N("ShaderNodeNewGeometry")
sp_ = t.N("ShaderNodeSeparateXYZ")
t.L(g_.outputs["Position"], sp_.inputs[0])
k_ = t.ramp(sp_.outputs[0], -3.0, 2.2)
t.L(t.mix(1.0, src, t.mix(k_, (.80, .83, .92, 1), (1.02, 1.14, 1.20, 1)), "MULTIPLY"), b.inputs["Base Color"])
ob = obj("Floor", bm, TERR, [floor_m], loc=Vector((0, 0, 0)))
# hairline expansion joints of the screed
for p0, p1 in (((-3.2, 5.0), (.2, 1.6)), ((.9, 5.3), (-.3, 2.2)), ((2.0, 4.6), (.8, 2.0))):
    A_, B_ = Vector((*p0, 0)), Vector((*p1, 0))
    n_ = 60
    bm = bmesh.new()
    side = (B_ - A_).normalized().cross(UPZ)
    prev = None
    for i in range(n_ + 1):
        t_ = i / n_
        c_ = A_ * (1 - t_) + B_ * t_ + side * (.03 * mnoise.noise(Vector((t_ * 3, p0[0], 0))) + .006 * mnoise.noise(Vector((t_ * 31, p0[1], 2))))
        w_ = .0022 * (.4 + abs(mnoise.noise(Vector((t_ * 14, 5, p0[0])))))
        q = (bm.verts.new(c_ + side * w_ + UPZ * .0008), bm.verts.new(c_ - side * w_ + UPZ * .0008))
        if prev:
            bm.faces.new((prev[0], q[0], q[1], prev[1]))
        prev = q
    obj("Crack", bm, TERR, [mat("floor", mixhex(COL["floor"], "#5a3424", .45), 1.0, .3, edge=0, haze=0)], loc=Vector((0, 0, 0)))


def offset(poly, d):
    o = []
    for i, p in enumerate(poly):
        t_ = (poly[min(i + 1, len(poly) - 1)] - poly[max(i - 1, 0)]).normalized()
        n_ = Vector((-t_.y, t_.x, 0))
        if n_.dot(Vector((0, 3, 0)) - p) > 0:
            n_ = -n_
        o.append(p + n_ * d)
    return o


def sweep(name, poly, sec, m, vox=0, disp=(), co=TERR):
    """profile (offset outwards, z) swept along the curve"""
    rows = [[q + UPZ * z for q in offset(poly, d)] for d, z in sec]
    bm = bmesh.new()
    V = [[bm.verts.new(p) for p in r] for r in rows]
    ns, nl = len(sec), len(poly)
    for i in range(ns):
        j = (i + 1) % ns
        for k in range(nl - 1):
            bm.faces.new((V[i][k], V[i][k + 1], V[j][k + 1], V[j][k]))
    bm.faces.new([V[i][0] for i in range(ns)])
    bm.faces.new([V[i][-1] for i in reversed(range(ns))])
    ob = obj(name, bm, co, [m], loc=Vector((0, 0, 0)))
    chunk(ob, vox, disp)
    return ob


WH = .225
sweep("ParapetWall", cur, [(0, -.02), (.02, WH + .02), (.30, WH + .02), (.30, -3.0), (0, -3.0)], mat("floor", COL["coral"], 1.1, 1.4, var=.2, dirt=.35, haze=0, det=.9), .016, [(.35, .026), (.07, .008)])
# cap stones, one by one
L_ = 0.0
acc, start_i = [0], 0
tot = [0.0]
for i in range(1, len(cur)):
    tot.append(tot[-1] + (cur[i] - cur[i - 1]).length)


def curve_at(s):
    for i in range(1, len(tot)):
        if tot[i] >= s:
            t_ = (s - tot[i - 1]) / max(1e-6, tot[i] - tot[i - 1])
            return cur[i - 1] * (1 - t_) + cur[i] * t_
    return cur[-1]


s_ = 0.0
while s_ < tot[-1] - .3:
    ln = random.uniform(.30, .46)
    seg = [curve_at(s_ + .002 + (ln - .004) * q / 8) for q in range(9)]
    dz, do = random.uniform(-.003, .004), random.uniform(-.005, .005)
    c0 = -.045 + do
    ob = sweep("CapStone", seg, [(c0, WH + dz), (c0 - .006, WH + .035 + dz), (c0 + .012, WH + .068 + dz), (.33 + do, WH + .075 + dz), (.35 + do, WH + dz)], mat("stone", COL["cream"], 1.1, 1.0, dirt=0, haze=0), .009, [(.16, .016), (.035, .006)])
    s_ += ln

# ------------------------------------------------------------------ the chimney block: single fired bricks
BR = [COL["brick"], "#966049", "#85503d", "#9a6248", "#885442", "#925a47"]
brm = [mat("brick", c_, .55, 1.0, rough=.92, spec=.12, var=.20, edge=.30, haze=0) for c_ in BR]
cen = K + U * BA / 2 + VV * BB / 2
core = bx("BlockCore", cen, BA - .016, BB - .016, BH, ANG, mat("floor", "#8d6d5b", .5, 1.6, rough=.97, spec=.05, var=.3, edge=.1, dirt=.4, haze=0), BLOCK, .004, .008, [(.03, .005), (.009, .003)])
rows = 9
bh = BH / rows
gap = .013
cs = [K, K + U * BA, K + U * BA + VV * BB, K + VV * BB]
for fi in range(4):
    A_, B_ = cs[fi], cs[(fi + 1) % 4]
    dv = (B_ - A_).normalized()
    ln = (B_ - A_).length
    o_ = Vector((dv.y, -dv.x, 0))
    if o_.dot((A_ + B_) / 2 - cen) < 0:
        o_ = -o_
    n_per = 4.5
    bw = ln / n_per
    Rm = Matrix((dv, o_, UPZ)).transposed().to_4x4()
    for r in range(rows):
        x = 0.0 if (r + fi) % 2 == 0 else -bw / 2
        while x < ln - .01:
            x0, x1 = max(x, 0), min(x + bw, ln)
            x += bw
            if x1 - x0 < .03:
                continue
            full = x1 - x0 - gap * random.uniform(.8, 1.15)
            h_ = bh - gap * random.uniform(.75, 1.1)
            cx, cz = (x0 + x1) / 2 + random.uniform(-.002, .002), (r + .5) * bh + random.uniform(-.002, .002)
            out_ = random.uniform(-.003, .005)
            depth = .10
            corner = (x0 < .005) or (x1 > ln - .005)
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((full, depth, h_, 1)))
            ob = obj("Brick", bm, BLOCK, [random.choice(brm)], loc=Vector((0, 0, 0)))
            ob.matrix_world = Matrix.Translation(A_ + dv * cx + o_ * (out_ - depth / 2) + UPZ * cz) @ Rm @ Matrix.Rotation(random.gauss(0, .006), 4, 'Y') @ Matrix.Rotation(random.gauss(0, .006), 4, 'Z')
            bevel(ob, .0075, 3, 40)
            chunk(ob, .0058, [(.05, .009), (.014, .0045)])
# worn stone slab with the square well
WALL, X, Yy = .235, BA / 2 + OV, BB / 2 + OV
bm = bmesh.new()


def ring(dx, z):
    return [bm.verts.new((i * (X - dx), j * (Yy - dx), z)) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


r0, r1, r2, r3 = ring(0, BH), ring(0, BH + CT), ring(WALL, BH + CT), ring(WALL + .01, BH - .55)
r4 = ring(OV + .03, BH)
for A_, B_ in ((r0, r1), (r1, r2), (r2, r3), (r3, r4), (r4, r0)):
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((A_[i], A_[j], B_[j], B_[i]))
slab_ob = obj("StoneSlab", bm, BLOCK, [mat("stone", COL["stone"], 1.5, .22, rough=.8, spec=.2, var=.14, edge=.30, haze=0, det=.6)], loc=Vector((0, 0, 0)))
slab_ob.matrix_world = Matrix.Translation(Vector((cen.x, cen.y, 0))) @ Matrix.Rotation(math.radians(ANG), 4, 'Z')
bevel(slab_ob, .034, 5, 40)
chunk(slab_ob, .0060, [(.35, .013), (.09, .005), (.018, .0022)])
wb = bx("WellBottom", Vector((cen.x, cen.y, BH - .60)), BA - .1, BB - .1, .03, ANG, mat("floor", "#4a3328", .6, 1.0, edge=0, haze=0), BLOCK, 0)

# ------------------------------------------------------------------ left: cottage, white mass, jug, pot, rock
D7 = [(.5, .07), (.10, .022), (.03, .007)]
wm = mat("plaster", COL["cream"], 1.1, .8, var=.16, dirt=.4, haze=.0, det=.45)
hn = Vector((.8, -.6, 0))
sl = math.radians(36)
E1 = at(466, 838, 7.9)
RN = Vector((hn.x * math.sin(sl), hn.y * math.sin(sl), math.cos(sl)))
ed = Vector((.6, .8, 0))


def on_plane(x, y):
    r = ray(x, y)
    return C.POS + r * ((E1 - C.POS).dot(RN) / r.dot(RN))


R1_ = on_plane(-30, 452)
E0, R0_ = E1 - ed * 3.4, R1_ - ed * 2.6
dn = Vector((0, 0, -.15))
hull("HouseL_roof", [E0, E1, R1_, R0_, E0 + dn, E1 + dn, E0 + dn - hn * 1.2, E1 + dn - hn * 1.2, R1_ + Vector((-2.2, 1.6, -1.5)), R1_ + Vector((-1.6, 1.0, -1.7)), R0_ + Vector((-2.2, 0, -1.5))],
     roofm("pink", 1.5, haze=.4, patch=("lav", "#8c6468", .57, 1.1)), MID, .016, [(.7, .06), (.16, .036), (.05, .014)], .03, E1.copy())
w1 = E1 - hn * .20 - ed * .10
wp = [w1, w1 - ed * 3.0, w1 - hn * 1.6, w1 - ed * 3.0 - hn * 1.6]
hull("HouseL_wall", [Vector((p.x, p.y, .66)) for p in wp] + [Vector((p.x, p.y, -1.0)) for p in wp], wm, MID, .014, [(.5, .05), (.10, .018)], .03)
# white plaster mass with its sloping coping
Y0 = 6.35
prof = [(-700, 735), (0, 743), (60, 752), (110, 770), (172, 796), (232, 832), (240, 1080), (-700, 1105)]
hull("MassL", [at(x, y, Y0) for x, y in prof] + [at(x, y, Y0) + Vector((0, .75, .06 if y < 900 else 0)) for x, y in prof], wm, MID, .014, D7, .05)
cop = [(-700, 722), (0, 736), (60, 744), (112, 762), (176, 790), (246, 834), (250, 868), (160, 858), (100, 838), (0, 806), (-700, 785)]
hull("MassL_coping", [at(x, y, Y0 - .07) for x, y in cop] + [at(x, y, Y0 - .07) + Vector((0, .9, .06)) for x, y in cop], wm, MID, .013, [(.5, .05), (.10, .022), (.03, .007)], .035)
bx("PostL", at(263, 975, 6.75) - UPZ * .6, 74 * mpp(6.75), .30, 1.02, 4, mat("roof", COL["coral"], 1.2, .8, haze=0), MID, .03, .014, [(.3, .03), (.06, .012)])
rk = floor_pt(258, 1082)
bx("Rock", Vector((rk.x, rk.y + .20, -.03)), .47, .42, .44, -14, mat("plaster", COL["cream"], .9, 1.5, var=.18, dirt=.5, haze=0), TERR, .07, .010, [(.45, .05), (.12, .022), (.03, .007)])
jb = floor_pt(45, 1119)
k = mpp(jb.y)
jr = [(48, 0), (57, 6), (59, 30), (58, 70), (54, 98), (44, 118), (31, 132), (29, 140), (33, 150), (37, 156), (36, 161), (31, 160), (27, 150), (24, 138), (24, 120)]
clay = mat("brick", COL["clay"], .6, 1.0, rough=.9, spec=.15, var=.42, dirt=.35, haze=0)
lathe("Jug", [(r * k * 1.0, z * k) for r, z in jr], Vector((jb.x, jb.y + .15, 0)), clay, TERR, 72, [(.12, .012), (.03, .003)])
pb = floor_pt(160, 1109)
k = mpp(pb.y)
pot = mat("roof", "#8c6450", .9, .6, rough=.92, spec=.1, var=.45, dirt=.45, haze=0)
lathe("Pot", [(r * k, z * k) for r, z in ((44, 0), (49, 5), (53, 40), (56, 88), (57, 106), (58, 111), (53, 112), (50, 104), (48, 60))], Vector((pb.x, pb.y + .17, 0)), pot, TERR, 72, [(.12, .012), (.03, .004)])
# big chimney on the left roof
def chim(xl, xr, yt, yb, Y, ang, m, cap=None, capm=None, band=None, taper=1.0, down=.5, capo=.10, top=None, under=None):
    """square chimney whose visible width is xl..xr at mid height, yt = top of its cap, yb = where it leaves the picture behind something"""
    k = mpp(Y)
    t_ = math.radians(ang)
    s = (xr - xl) * k / (abs(math.cos(t_)) + abs(math.sin(t_)))
    c0 = at((xl + xr) / 2, yb, Y)
    if under:            # the house this chimney belongs to
        rm_, wm_, hw_ = under
        e_, f_ = Vector((1, .12, 0)).normalized(), Vector((-.12, 1, 0)).normalized()
        zt_, zg_ = c0.z - .05, floor_of_town(c0.y, c0.x) - 1.2
        o_ = Vector((c0.x, c0.y, 0)) + f_ * .5
        ev = [o_ + e_ * hw_ * i + f_ * 1.5 * j + UPZ * (zt_ - 1.15) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        hull("UnderRoof", [o_ + e_ * hw_ * .62 + UPZ * zt_, o_ - e_ * hw_ * .62 + UPZ * zt_] + ev + [p - UPZ * .18 for p in ev], rm_, MID, vx(Y, 1.8), [(1.0, .07), (.28, .03)], .04)
        base("Under", ev, wm_, .9, .1)
    H = (yb - yt) * k + down
    capt = (cap or .0) * k
    v_ = vx(Y)
    sc = max(1.0, s * 1.1)
    bx("Chimney", c0 - UPZ * down, s / (taper ** .5), s / (taper ** .5), H - capt, ang, m, MID, .02 + .012 * s, v_, [(s * .45, s * .05), (s * .12, s * .022)], taper=taper)
    ztop = c0.z - down + H - capt
    st = s * taper ** .5
    if band:
        bm_, bt, bo = band
        bx("ChimBand", Vector((c0.x, c0.y, ztop - bt * k)), st + bo * 2 * k, st + bo * 2 * k, bt * k, ang, bm_, MID, .015, v_, [(s * .2, s * .03)])
    if cap:
        bx("ChimCap", Vector((c0.x, c0.y, ztop)), st * (1 + 2 * capo), st * (1 + 2 * capo), capt, ang, capm or m, MID, capt * .22, v_, [(s * .3, s * .04), (s * .08, s * .02)])
    if top:          # clay pot: (x centre, half width px, ytop)
        hw, yt2, mm = top
        zt = at((xl + xr) / 2, yt2, Y).z
        h_ = zt - (ztop + capt)
        r = hw * k
        lathe("ChimPot", [(r * .92, 0), (r * .90, h_ * .25), (r * .80, h_ * .66), (r * .78, h_ * .72), (r * 1.02, h_ * .76), (r * 1.08, h_ * .86), (r * 1.0, h_ * .98), (r * .85, h_), (r * .6, h_ * .97), (r * .55, h_ * .7)],
              Vector((c0.x, c0.y, ztop + capt)), mm, MID, 48, [(r * .5, r * .06)])
    return c0


greym = mat("plaster", "#716f7d", 1.2, .9, var=.2, haze=.6, det=.6)
potm = mat("brick", "#a05c42", .9, 1.0, var=.3, haze=.6)
chim(33, 172, 378, 600, 9.4, 33, greym, 34, mat("plaster", "#7a767c", 1.2, 1.4, var=.2, haze=.6), top=(31, 301, mat("brick", "#8e5a45", .6, 1.0, var=.45, haze=.6)), taper=.93, down=.9, capo=.10)

# ------------------------------------------------------------------ right: planter wall with roses, cypress bush
base = [floor_pt(x, y) for x, y in ((1943, 1226), (2000, 1250), (2100, 1300), (2200, 1352), (2420, 1480))]
topz = .655
tops = [atz(x, y, topz) for x, y in ((2036, 934), (2100, 946), (2200, 973), (2300, 1008), (2470, 1085))]


def resample(P, n):
    q = catmull([tuple(p.xy) for p in P], 24)
    q = [Vector((x, y, P[0].z)) for x, y in q]
    d = [0.0]
    for i in range(1, len(q)):
        d.append(d[-1] + (q[i] - q[i - 1]).length)
    o = []
    for i in range(n):
        s = d[-1] * i / (n - 1)
        j = max(1, next((j for j in range(len(d)) if d[j] >= s - 1e-9), len(d) - 1))
        t_ = (s - d[j - 1]) / max(1e-9, d[j] - d[j - 1])
        o.append(q[j - 1] * (1 - t_) + q[j] * t_)
    return o


n_ = 40
Bp, Tp = resample(base, n_), resample(tops, n_)
bm = bmesh.new()
back = Vector((2.6, .9, 0))
rowsV = []
for i in range(n_):
    b_, t_ = Bp[i] - UPZ * .03, Tp[i]
    rowsV.append([bm.verts.new(p) for p in (b_, b_ * .5 + t_ * .5, t_, t_ + back, b_ + back)])
for i in range(n_ - 1):
    for j in range(5):
        q = (j + 1) % 5
        bm.faces.new((rowsV[i][j], rowsV[i][q], rowsV[i + 1][q], rowsV[i + 1][j]))
bm.faces.new(rowsV[0])
bm.faces.new(list(reversed(rowsV[-1])))
pm, t, b, out = start("PlanterPlaster")
_mats["_planter"] = pm
pm_base = mat("plaster", COL["cream"], 1.3, 1.1, var=.14, dirt=.45, haze=0)
pm = mat("plaster", mixhex(COL["cream"], "#94705f", .34), 1.0, .8, var=.18, dirt=.5, haze=0, det=.5)
wall = obj("PlanterWall", bm, TERR, [pm], loc=Vector((0, 0, 0)))
chunk(wall, .011, [(.5, .05), (.10, .016), (.025, .005)])
# second coat: coral plaster that still holds on the middle of the wall, with a broken outline
face_n = ((Bp[10] - Bp[0]).normalized()).cross(UPZ)
if face_n.y > 0 or face_n.x > 0:
    face_n = face_n if face_n.x < 0 else -face_n


def fpt(u_, w_):
    i = min(n_ - 2, int(u_ * (n_ - 1)))
    t_ = u_ * (n_ - 1) - i
    b_, p_ = Bp[i] * (1 - t_) + Bp[i + 1] * t_, Tp[i] * (1 - t_) + Tp[i + 1] * t_
    return b_ * (1 - w_) + p_ * w_


def topx(p):
    q = p - C.POS
    return C.W / 2 + C.F * q.dot(C.RT) / q.dot(C.FW)


gu, gw = 220, 120
bm = bmesh.new()
grid, mv = {}, []
for i in range(gu + 1):
    for j in range(gw + 1):
        u_, w_ = .06 + .80 * i / gu, -.02 + .985 * j / gw
        p = fpt(u_, w_)
        px_ = topx(p)
        n1 = 13 * mnoise.noise(Vector((w_ * 3, 1.3, 0))) + 7 * mnoise.noise(Vector((w_ * 11, 7, 0)))
        n2 = 13 * mnoise.noise(Vector((w_ * 3, 9.3, 0))) + 7 * mnoise.noise(Vector((w_ * 10, 3, 0)))
        e = min((px_ - 2094 - n1) / 24, (2292 - px_ - n2) / 24, (.935 - w_ + .02 * mnoise.noise(Vector((u_ * 30, 2, 0)))) * 22)
        h_ = mnoise.noise(Vector((u_ * 15, w_ * 4.5, 4.2))) + .35 * mnoise.noise(Vector((u_ * 46, w_ * 14, 1)))
        k_ = max(0.0, min(1.0, e + .5))
        grid[i, j] = bm.verts.new(p + face_n * (.004 + .016 * k_ * k_ * (3 - 2 * k_) + .004 * mnoise.noise(Vector((u_ * 30, w_ * 8, 2)))))
        mv.append(k_)
for i in range(gu):
    for j in range(gw):
        bm.faces.new((grid[i, j], grid[i + 1, j], grid[i + 1, j + 1], grid[i, j + 1]))
bm.verts.index_update()
pt = obj("PlanterCoral", bm, TERR, [], loc=Vector((0, 0, 0)), smooth=True)
ca = pt.data.color_attributes.new("tint", 'FLOAT_COLOR', 'POINT')
ca.data.foreach_set("color", np.array([(k_, k_, k_, 1) for k_ in mv], np.float32).ravel())
cm = mat("floor", COL["coral"], 1.1, 1.8, var=.26, dirt=.35, haze=0, det=.95, rough=.91).copy()
t = NT(cm)
out = next(n for n in cm.node_tree.nodes if n.type == 'OUTPUT_MATERIAL')
src = out.inputs["Surface"].links[0].from_socket
va = t.N("ShaderNodeVertexColor")
va.layer_name = "tint"
sp_ = t.N("ShaderNodeSeparateColor")
t.L(va.outputs[0], sp_.inputs[0])
tc_ = t.N("ShaderNodeTexCoord")
fk = t.ramp(t.op('ADD', sp_.outputs[0], t.op('MULTIPLY', t.op('SUBTRACT', t.noise(tc_.outputs["Object"], 45, 5, .65), .5), .55)), .46, .54)
tr_ = t.N("ShaderNodeBsdfTransparent")
mx_ = t.N("ShaderNodeMixShader")
t.L(fk, mx_.inputs[0])
t.L(tr_.outputs[0], mx_.inputs[1])
t.L(src, mx_.inputs[2])
t.L(mx_.outputs[0], out.inputs["Surface"])
pt.data.materials.append(cm)
# cap lip
lip = [p - face_n * 0 for p in Tp]
sweep_sec = [(-.0, -.035), (-.03, -.03), (-.035, .018), (-.01, .040), (.20, .046), (.24, .0)]
cap_rows = []
bm = bmesh.new()
for d, z in sweep_sec:
    cap_rows.append([bm.verts.new(p - face_n * d + UPZ * z) for p in Tp])
for i in range(len(sweep_sec)):
    j = (i + 1) % len(sweep_sec)
    for q in range(n_ - 1):
        bm.faces.new((cap_rows[i][q], cap_rows[i][q + 1], cap_rows[j][q + 1], cap_rows[j][q]))
bm.faces.new([r[0] for r in cap_rows])
bm.faces.new([r[-1] for r in reversed(cap_rows)])
lp = obj("PlanterCap", bm, TERR, [mat("stone", COL["cream"], 1.0, 1.0, haze=0)], loc=Vector((0, 0, 0)))
chunk(lp, .009, [(.22, .022), (.05, .008), (.018, .003)])
IVG[0] = 'Top'
# soil and planting
so = [p - face_n * .22 + UPZ * .005 for p in Tp]
bm = bmesh.new()
bm.faces.new([bm.verts.new(p) for p in so] + [bm.verts.new(so[-1] + back), bm.verts.new(so[0] + back)])
obj("Soil", bm, TERR, [mat("floor", "#3a2a1e", .5, 2.0, edge=0, haze=0)], loc=Vector((0, 0, 0)))
for i in range(0, n_ - 2):
    p = Tp[i] - face_n * .34 + UPZ * .05
    ivy_mass(p + rv(.03), .16, .16, .085 + .03 * random.random(), 12, .075, face_n)
    if i > 3:
        for _ in range(9):
            q = Tp[i] - face_n * random.uniform(.12, .75) + UPZ * random.uniform(.02, .14) + rv(.04)
            oval_leaf(q, (rv(.6) + face_n * .5 + UPZ * .5).normalized(), (UPZ + face_n * .5 + rv(.4)).normalized(), random.uniform(.045, .085))
    if i > 12:
        for _ in range(16):
            q = Tp[i] - face_n * random.uniform(.5, 1.5) + UPZ * random.uniform(.02, .16) + rv(.05)
            ivy_leaf(q, (rv(.6) + face_n * .4 - UPZ * .2).normalized(), (UPZ + face_n * .5 + rv(.5)).normalized(), random.uniform(.06, .10), random.uniform(.2, .5))


def ray_to(x, y, p0, nrm, out_=0.0):
    r = ray(x, y)
    return C.POS + r * ((p0 + nrm * out_ - C.POS).dot(nrm) / r.dot(nrm))


def wallpt(x, y, out_=.05):
    """point on the battered planter face behind pixel x,y"""
    best, bp = 1e9, None
    for i in range(0, 41):
        for j in range(0, 21):
            p = fpt(i / 40, j / 20)
            q = p - C.POS
            d = q.dot(C.FW)
            px, py = C.W / 2 + C.F * q.dot(C.RT) / d, C.H / 2 - C.F * q.dot(C.UP) / d
            e = (px - x) ** 2 + (py - y) ** 2
            if e < best:
                best, bp = e, p
    return bp + face_n * out_


IVG[0] = 'Hang'
fout = (face_n + Vector((0, -.6, .1))).normalized()
for path, sz, dn in (([(2030, 905), (1990, 930), (1962, 985), (1945, 1040), (1925, 1085), (1905, 1140), (1900, 1200), (1905, 1238)], .058, 3),
                     ([(2040, 920), (2000, 985), (1975, 1060), (1950, 1110), (1945, 1180)], .057, 3),
                     ([(2060, 925), (2020, 1000), (1995, 1065), (1998, 1120)], .054, 2),
                     ([(2000, 900), (1975, 915), (1962, 960)], .056, 3)):
    d0 = wallpt(2036, 1000, .05)
    pp = []
    for x, y in path:
        pp.append(at(x, y, d0.y - .02))
    vine(pp, fout, sz, .030, .055, .005, True, dn)
for path, sz, dn in (([(2300, 1000), (2285, 1045), (2262, 1085), (2262, 1130), (2275, 1180), (2262, 1240), (2270, 1290), (2240, 1350)], .062, 3),
                     ([(2310, 1010), (2300, 1060), (2300, 1110)], .058, 2), ([(2275, 1180), (2230, 1140), (2222, 1150)], .058, 2), ([(2275, 1200), (2300, 1230), (2318, 1240)], .05, 1), ([(2260, 1260), (2225, 1310), (2215, 1345)], .062, 2)):
    pp = []
    for x, y in path:
        w_ = wallpt(x, min(y, 1340), .06)
        pp.append(at(x, y, w_.y))
    vine(pp, fout, sz, .036, .05, .005, True, dn)
for x, y, r, hx in ((2275, 895, 25, "#d8a8a2"), (2235, 952, 22, "#c98a94"), (2150, 868, 14, "#c6858f"), (2228, 918, 14, "#c48391"), (2200, 903, 13, "#cd9298"), (2372, 936, 15, "#d29c9c"), (2388, 930, 13, "#d29c9c"), (2370, 885, 15, "#dfb8a6"),
                    (2268, 1063, 23, "#c98a94"), (2340, 905, 11, "#c6858f"), (2110, 880, 9, "#c6858f")):
    w_ = wallpt(x, max(y, 960), .05)
    Yr = w_.y - .05 if y > 1000 else w_.y + (.10 if y > 930 else .28)
    p = at(x, y, Yr)
    rose(p, Vector((random.uniform(-.35, .1), -1, random.uniform(.25, .6))), r * mpp(Yr), hx, PLANT)
    for _ in range(7):
        oval_leaf(p + rv(.02) + Vector((0, .03, -.02)), (rv(.7) + Vector((0, -.2, -.2))).normalized(), Vector((random.gauss(0, .4), -1, .7)).normalized(), random.uniform(.06, .09))
cypress(2300, 702, 975, 95, 4.75, "#7a7253", 1.5, PLANT, True, .55)
cypress(2243, 815, 930, 42, 4.60, "#746c50", .7, PLANT, True, .6)
cypress(2410, 780, 960, 60, 4.5, "#7a7253", .8, PLANT, True, .6)

# ------------------------------------------------------------------ left ivy + roses
IVG[0] = 'L'
for x, y, Y, rx, rz, n in ((20, 690, 6.25, .22, .12, 90), (80, 715, 6.22, .2, .10, 80), (150, 740, 6.2, .18, .10, 90), (150, 700, 6.3, .14, .10, 40), (200, 775, 6.15, .16, .10, 90), (230, 800, 6.15, .16, .12, 110), (275, 815, 6.2, .18, .12, 120),
                            (205, 850, 6.15, .10, .13, 60), (310, 840, 6.25, .12, .10, 60), (275, 770, 6.3, .14, .08, 50), (60, 660, 6.4, .10, .10, 30), (0, 660, 6.3, .16, .10, 40), (300, 890, 6.3, .06, .12, 36)):
    ivy_mass(at(x, y, Y), rx * .85, .12, rz * .85, int(n * 1.5), .049, Vector((0, -1, .2)))
for path, Y, dn in (([(205, 850), (190, 900), (165, 960), (160, 1020), (170, 1075), (150, 1120), (115, 1130)], 5.42, 2), ([(195, 880), (160, 930), (140, 975), (125, 985)], 5.6, 1), ([(170, 1000), (190, 1050), (205, 1085)], 5.42, 2),
                    ([(305, 870), (310, 930), (330, 975), (350, 1010), (375, 1035), (412, 1040)], 6.05, 1), ([(320, 900), (345, 960), (385, 1005)], 6.1, 1),
                    ([(60, 690), (110, 670), (130, 625), (140, 600)], 6.5, 1), ([(310, 800), (325, 850), (335, 880)], 6.2, 2), ([(90, 710), (150, 690), (165, 720)], 6.25, 2)):
    vine([at(x, y, Y) for x, y in path], Vector((0, -1, .25)).normalized(), .052, .032, .042, .0045, True, dn)
for x, y, r in ((200, 888, 14), (255, 768, 13), (210, 852, 12), (292, 838, 13), (341, 936, 12), (322, 822, 11), (140, 758, 9), (300, 845, 9), (190, 880, 9), (205, 900, 9), (12, 690, 8)):
    p = at(x, y, 6.0)
    rose(p, Vector((random.uniform(-.3, .5), -1, random.uniform(.2, .6))), r * mpp(6.0), random.choice(("#c98a94", "#cc9098", "#bd7c8c")), PLANT)
    for _ in range(5):
        oval_leaf(p + rv(.02) + Vector((0, .03, -.02)), (rv(.7) + Vector((0, -.2, -.2))).normalized(), Vector((random.gauss(0, .4), -1, .6)).normalized(), random.uniform(.06, .10))
for g_, (m_, t_) in _iv.items():
    scatter("IvyLeaves" + g_, IVY[0], IVY[1], m_, t_, leafm("ivy", "#5c5f37", .34, .5, .3, .6, .10, 0), PLANT)
for g_, (m_, t_) in _ov.items():
    scatter("RoseLeaves" + g_, OVAL[0], OVAL[1], m_, t_, leafm("roseleaf", "#515430", .34, .5, .3, .55, .10, 0), PLANT)


# ------------------------------------------------------------------ houses below the terrace
def sky_px(y):          # picture height of the roof tops at distance y
    return float(np.interp(y, (9, 12, 20, 32, 50, 80, 130, 200), (960, 900, 835, 790, 758, 728, 706, 700)))


def floor_of_town(y, x=0.0):
    return 1.13 - (sky_px(y) - 741) / 1827 * y - 3.4 + 4.1 * math.exp(-((x + 8.6) / 3.0) ** 2 - ((y - 17.0) / 3.2) ** 2)


def base(nm, pts, m, shr=.90, up=.05, vk=2.0):
    """walls under a roof: the footprint of pts, a little smaller, down into the ground"""
    c_ = sum(pts, Vector()) / len(pts)
    q = [c_ + (p - c_) * shr for p in pts]
    hull(nm + "_w", [Vector((p.x, p.y, p.z - up)) for p in q] + [Vector((p.x, p.y, floor_of_town(p.y) - 1.2)) for p in q], m, MID, vx(c_.y, vk), [(.8, .05)], .03)


def gable(nm, rA, rB, eA, eB, rm, wm_, thick=.14, wall_h=2.5, inset=.14, over=.12, back=True, dscale=1.0, window=None):
    """rA,rB ridge ends and eA,eB eave ends (x,y,Y pixels + depth) of the slope that is seen; the rest is mirrored"""
    rA, rB, eA, eB = (P3(p) for p in (rA, rB, eA, eB))
    r = rB - rA
    rh = Vector((r.x, r.y, 0)).normalized()

    def mirror(e, o):
        w_ = e - o
        al = rh * w_.dot(rh)
        pe = Vector((w_.x, w_.y, 0)) - al
        return o + al - pe + UPZ * w_.z
    bA, bB = mirror(eA, rA), mirror(eB, rB)
    Y = (rA.y + rB.y) / 2
    v_ = vx(Y, 1.8)
    ds = [(1.1 * dscale, .08 * dscale), (.28 * dscale, .032 * dscale), (.08 * dscale, .012 * dscale)]
    slab(nm + "_roof", [eA, eB, rB, rA], thick, rm, MID, v_, ds, thick * .2)
    if back:
        slab(nm + "_roof2", [bB, bA, rA, rB], thick, rm, MID, v_, ds, thick * .2)

    def ins(e, o, sgn):
        pe = e - o
        al = rh * pe.dot(rh)
        ph = Vector((pe.x, pe.y, 0)) - al
        ph_l = ph.length
        q = o + al + ph * (1 - inset / max(.01, ph_l)) + UPZ * (pe.z * (1 - inset / max(.01, ph_l)) - thick * .7)
        return q + rh * sgn * over
    c4 = [ins(eA, rA, 1), ins(eB, rB, -1), ins(bB, rB, -1), ins(bA, rA, 1)]
    tp = [rA + rh * over - UPZ * thick * 1.1, rB - rh * over - UPZ * thick * 1.1]
    zb = min(min(p.z for p in c4) - wall_h, floor_of_town(Y) - 1.2)
    hull(nm + "_walls", c4 + tp + [Vector((p.x, p.y, zb)) for p in c4], wm_, MID, v_, [(.8 * dscale, .06 * dscale), (.2 * dscale, .025 * dscale)], .03)
    return c4


def win(x0, y0, x1, y1, Y, shut=True, ang=0):
    k = mpp(Y)
    c_ = at((x0 + x1) / 2, (y0 + y1) / 2, Y)
    w_, h_ = (x1 - x0) * k, (y1 - y0) * k
    R = Matrix.Rotation(math.radians(ang), 4, 'Z')
    fr = mat("brick", "#8c6a50", .5, .6, haze=1)
    t_ = .14 * w_
    box("WinGlass", Matrix.Translation(c_ + Vector((0, .03, 0))) @ R, w_, .02, h_, mat("floor", "#4c3c3a", .8, .1, rough=.15, spec=.5, edge=0), MID, 0)
    for dx in (-.5, 0, .5):
        box("WinBar", Matrix.Translation(c_) @ R @ Matrix.Translation((dx * w_, 0, 0)), t_ * (1 if dx else .5), .07, h_ + t_, fr, MID, .006)
    for dz in (-.5, 0, .5):
        box("WinBar", Matrix.Translation(c_) @ R @ Matrix.Translation((0, 0, dz * h_)), w_ + t_, .066, t_ * (1 if dz else .5), fr, MID, .006)


def hip(nm, rA, rB, eA, eB, dep, m, v_=None, ds=None, th=.16):
    rA, rB, eA, eB = (P3(p) for p in (rA, rB, eA, eB))
    zb = min(eA.z, eB.z)
    bA, bB = Vector((rA.x - .3, rA.y + dep, zb)), Vector((rB.x + .3, rB.y + dep, zb))
    Y = (rA.y + eA.y) / 2
    dn_ = Vector((0, 0, -th))
    hull(nm, [rA, rB, eA, eB, eA + dn_, eB + dn_, bA, bB, bA + dn_, bB + dn_], m, MID, v_ or vx(Y, 1.8), ds or [(1.0, .07), (.28, .03), (.08, .012)], .04)
    sh = (bA + bB + eA + eB) / 4
    base_ = [p * .86 + sh * .14 for p in (eA, eB, bB, bA)]
    hull(nm + '_w', [Vector((p.x, p.y, zb - .02)) for p in base_] + [Vector((p.x, p.y, min(zb - 3, floor_of_town(p.y) - 1.2))) for p in base_], cr, MID, vx(Y, 2), [(.8, .05)], .03)


redm, redD, purp = roofm("red", 3.0), roofm("redD", 3.0), mat("roof", COL["purple"], 3.0, 1.0)
cr = mat("plaster", COL["cream"], 1.8, .8, var=.18, det=.45)
cr3 = mat("plaster", COL["cream3"], 1.8, .8, var=.18, det=.45)
cr2 = mat("plaster", COL["cream2"], 1.8, .8, var=.18, det=.45)
och = mat("plaster", COL["ochre"], 1.8, .8, det=.45)
redB, lvL = roofm("redB", 2.4), lavm("lavL", 2.0)
lv = lavm("lav", 2.6)
# left lavender roof right behind the parapet
base("LavL", [at(*q) for q in ((728, 1000, 9.6), (300, 1060, 8.3), (790, 1015, 8.7), (760, 1000, 12.4), (250, 1000, 13.4))], wm, .93, .02)
hull("LavL", [(250, 778, 11.6), (436, 785, 10.9), (728, 952, 9.6), (770, 985, 9.0), (300, 1060, 8.2), (800, 1010, 8.6), (760, 985, 12.5), (250, 990, 13.5)], lvL, MID, vx(9.5), [(.9, .07), (.22, .018), (.06, .005)], .05)
# red house in the middle left
gable("RedL", (487, 703, 18.6), (719, 682, 19.4), (470, 872, 15.0), (846, 832, 15.8), redm, cr, .20, 3.0, window=None)
win(700, 884, 743, 934, 15.45)
win(610, 892, 640, 934, 15.2)
# cream house left of it
hull("CreamL_wall", [at(392, 748, 13.0), at(497, 741, 13.0), at(497, 741, 15.6), at(392, 748, 15.6)] + [Vector((p.x, p.y, floor_of_town(p.y) - 1)) for x, Y in ((392, 13.0), (497, 13.0), (497, 15.6), (392, 15.6)) for p in (at(x, 900, Y),)], cr, MID, vx(13), [(.8, .06), (.2, .025)], .03)
slab("CreamL_roof", [at(392, 754, 12.8), at(501, 745, 12.8), at(440, 684, 15.8), at(338, 694, 15.8)], .20, cr, MID, vx(13), [(.8, .07), (.2, .03)], .04)
hull("CreamL_left", [at(338, 694, 15.8), at(400, 700, 13.1), Vector((at(398, 900, 13.1).x, 13.1, -5)), Vector((at(300, 900, 15.8).x, 15.8, -5)), at(330, 800, 13.6)], cr, MID, vx(13), [(.8, .06)], .03)
# little tower with the tiled cap
c_ = at(231, 664, 12.6)
k = mpp(12.6)
bx("Tower", c_ - UPZ * 5, 66 * k, 66 * k, 5 + 70 * k, 25, cr, MID, .03, vx(12), [(.4, .04), (.1, .015)])
lathe("TowerRoof", [(54 * k, 0), (56 * k, 6 * k), (52 * k, 16 * k), (42 * k, 28 * k), (26 * k, 38 * k), (.02, 44 * k)], c_ + UPZ * 66 * k, mat("roof", "#8f5646", 1.4, .8), MID, 48, [(.3, .06), (.08, .02)])
chim(209, 256, 508, 580, 12.9, 30, cr, 18, cr2, taper=.96, down=.4, capo=.06)
cypress(337, 517, 700, 17, 17.5, "#4f5048", .5)
cypress(366, 580, 700, 8, 21, "#4f5048", .25)
cypress(431, 505, 720, 47, 15.8, "#626049", 1.4)
for x, y, r, Y, n, fl_, nf in ((300, 620, 34, 14.2, 260, "#b98aa8", 120), (350, 640, 46, 14.6, 420, "#b4668c", 260), (395, 655, 36, 14.9, 300, "#ad5f84", 180), (318, 665, 34, 13.9, 260, "#c890a8", 120), (283, 590, 26, 15.5, 160, "#b98aa8", 70)):
    bush(x, y, r, Y, n, "#5c6240", fl_, nf, leafs=.9, fs=.9)
bush(350, 600, 60, 24, 300, "#6e6a3c")
# far chimneys on the left skyline
chim(572, 618, 620, 700, 27, 35, cr, 12, cr2, (mat("brick", "#7a6078", .9, .8), 20, 1), .74, 1.2, .10, under=(cr3, cr, 1.5))
chim(724, 771, 620, 700, 25, 35, cr, 13, cr2, (mat("brick", "#a8542f", .9, .8), 20, 1), .74, 1.2, .10, under=(cr3, cr, 1.35))
hip("CreamM", (735, 712, 28), (796, 712, 28), (760, 780, 24), (838, 778, 24), 4, cr3)
cypress(838, 600, 760, 22, 23, "#55553f", .7)
cypress(876, 640, 760, 11, 25, "#55553f", .4)
chim(508, 527, 622, 660, 34, 20, cr, 5, cr, taper=.75, down=.4)
gable("CreamFar1", (490, 655, 36), (545, 655, 37), (470, 690, 33), (570, 690, 34), cr, cr, .25, 3)
# the big tapered chimney and the roofs round it
hip("PurpleM", (885, 704, 25.5), (960, 700, 25.5), (812, 800, 22), (965, 800, 22), 4, purp)
chim(914, 998, 655, 790, 20.5, 38, mat("plaster", "#a78f86", 1.8, .8, var=.18, det=.45), 13, mat("brick", "#98523f", 1.0, 1.0, var=.4), None, .64, 1.6, .04, under=(cr3, cr, 1.5))
hip("CreamR", (985, 718, 26), (1085, 716, 26), (985, 800, 23), (1150, 790, 23), 4, mat("lav", "#a99392", 2.6, .9, det=.5))
chim(1165, 1200, 701, 800, 26, 30, cr, 10, mat("brick", "#98523f", 1.0, 1.0), None, .74, 1.2, .08, under=(redD, cr, 1.7))
gable("RedSmall", (1225, 722, 31), (1285, 720, 32), (1195, 790, 28), (1300, 785, 30), redm, och, .22, 2.5)
gable("RedSmall2", (1290, 722, 32.5), (1292, 720, 30), (1362, 775, 33), (1364, 775, 29), redm, och, .22, 2.5)
chim(1274, 1295, 692, 740, 31, 25, mat("plaster", "#9a7f72", 2, 1), 5, taper=.9, down=1.0)
# centre / right of the block
base("RedBig", [at(*q) for q in ((1400, 985, 12.0), (1690, 985, 12.6), (1700, 985, 16), (1400, 985, 16))], cr, .92, -.05)
hull("RedBig", [(1395, 985, 12.0), (1690, 985, 12.6), (1660, 905, 13.0), (1400, 985, 16), (1700, 985, 16), (1440, 803, 14.0), (1606, 803, 14.4), (1612, 808, 15.0), (1440, 803, 15.2), (1380, 930, 13)], redB, MID, vx(13), [(1.0, .07), (.28, .022), (.08, .007)], .05)
slab("RedBig_verge", [at(1664, 915, 12.8), at(1690, 985, 12.5), at(1640, 830, 14.1), at(1606, 800, 14.4)], .10, roofm("#a4654f", 2.0), MID, vx(13), [(.4, .05)], .03)
chim(1545 + 6, 1545 + 6 + 1, 803, 803, 14, 0, cr) if False else None
base("LavCone", [at(*q) for q in ((1500, 830, 33), (1595, 830, 33), (1600, 830, 38), (1500, 830, 38))], och, .9, -.05)
hull("LavCone", [(1500, 830, 33), (1595, 830, 33), (1500, 830, 38), (1600, 830, 38), (1547, 757, 35)], lv, MID, vx(30), [(1, .12)], .05)
chim(1585, 1612, 735, 820, 34, 20, mat("plaster", "#b4604a", 2, 1), 6, taper=.9, down=1, under=(redm, och, 1.9))
cypress(1563, 688, 830, 12, 30, "#3a3b34", .5)
cypress(1580, 700, 830, 10, 30.5, "#3a3b34", .4)
chim(1621, 1648, 745, 890, 20, 30, mat("lav", "#8a7c98", 2, 1.0), 10, mat("brick", "#b0603f", 1, 1), None, .9, 1.5, .12, top=(6, 741, potm), under=(purp, cr, 1.5))
hull("CreamLow", [(1650, 800, 27), (1790, 800, 27), (1650, 800, 31), (1790, 800, 31), (1650, 1060, 27), (1790, 1060, 27), (1650, 1060, 31), (1790, 1060, 31)], och, MID, vx(27), [(1, .1)], .05)
slab("CreamLow_roof", [at(1642, 830, 25.5), at(1795, 826, 25.5), at(1790, 792, 30), at(1650, 792, 30)], .25, cr, MID, vx(27), [(1, .12), (.3, .05)], .05)
c_ = at(1760, 800, 33)
k = mpp(33)
lathe("BellHouse", [(44 * k, 0), (40 * k, 6 * k), (24 * k, 18 * k), (12 * k, 28 * k), (9 * k, 36 * k), (8.5 * k, 52 * k), (10 * k, 53 * k), (10 * k, 58 * k), (5 * k, 60 * k), (4 * k, 64 * k), (.02, 65 * k)], c_, cr, MID, 40, [(.8, .12)])
cypress(1685, 838, 990, 16, 17, "#544a3e", .5)
cypress(1742, 800, 900, 11, 20, "#544a3e", .45)
hip("PurpR", (1895, 757, 22), (2010, 755, 22), (1780, 850, 18.5), (2000, 850, 18.5), 4, purp)
chim(1822, 1866, 695, 850, 19.5, 30, lavm("lav", 2.0), 12, greym, (mat("brick", "#9a5a44", 1, 1), 14, 0), .92, 2.0, .10)
chim(1872, 1902, 690, 790, 27, 20, mat("plaster", "#b86a4a", 2, 1), 8, mat("brick", "#98523f", 1, 1), None, .85, 1.5, .1, top=(6, 675, potm), under=(redm, cr, 1.8))
hip("RedFarR", (1946, 676, 30), (2030, 672, 30), (1905, 728, 27), (2040, 728, 27), 4, roofm("pink", 3.0))
hip("CreamR2", (1776, 846, 13.6), (1960, 852, 13.6), (1690, 950, 11.2), (1940, 1010, 10.8), 2.5, cr3)
chim(1869, 1922, 829, 985, 10.8, 25, mat("roof", "#b96a58", 1.4, .7), 18, mat("plaster", "#a39382", 1.2, 1.2), None, .96, 4.6, .07)
cypress(1832, 880, 1000, 27, 10.4, "#4c4c36", .7)
base("HipRed", [at(*q) for q in ((1600, 1050, 9.4), (1858, 1050, 9.4), (1870, 1050, 11.5), (1590, 1050, 11.5))], cr, .9, -.05)
hull("HipRed", [(1600, 1010, 9.4), (1858, 1000, 9.4), (1590, 1010, 11.5), (1870, 1000, 11.5), (1702, 939, 10.1), (1780, 937, 10.1), (1702, 939, 10.6), (1780, 937, 10.6), (1600, 1060, 9.4), (1858, 1050, 9.4)], roofm("#98523f", 2.4), MID, vx(10), [(.7, .07), (.2, .035), (.06, .012)], .04)
hull("DomeCream", [(1738, 1020, 8.6), (1800, 998, 8.8), (1860, 988, 9.0), (1935, 984, 9.0), (2000, 990, 9.0), (1738, 1090, 8.6), (2000, 1090, 8.6), (1738, 1060, 10), (2000, 1000, 10.2), (1870, 985, 9.8)], cr, MID, vx(9), [(.7, .06), (.15, .02)], .08)
for x, y, r, Y, n, fl_, nf in ((1640, 930, 40, 11.2, 420, "#c07480", 190), (1600, 960, 40, 10.9, 420, "#b46c7c", 130), (1672, 905, 26, 11.8, 260, "#c07480", 110), (1575, 975, 26, 10.8, 220, "#b46c7c", 40), (1690, 945, 22, 11.4, 160, "#c07480", 50)):
    bush(x, y, r, Y, n, "#4f5636", fl_, nf)
for x, y, r, Y in ((1640, 1000, 44, 11.3), (1600, 1040, 44, 11.0), (1660, 1070, 46, 11.2), (1610, 1120, 48, 11.0), (1665, 1150, 48, 11.2), (1620, 1200, 50, 11.1), (1660, 1250, 50, 11.2), (1570, 1060, 38, 10.9), (1575, 1140, 42, 10.9), (1580, 1220, 46, 11.0), (1480, 1060, 40, 10.7), (1490, 1140, 44, 10.8), (1500, 1220, 46, 10.8)):
    bush(x, y, r, Y, 300, "#4f5636", random.choice((None, "#b46c7c")), 40)
bush(1510, 990, 34, 11.0, 300, "#4f4c34")
bush(1480, 1000, 28, 10.6, 220, "#4f4c34")
bush(1735, 880, 22, 14, 160, "#454a38")
# big lavender roof on the right
hull("LavR", [(2158, 676, 10.2), (2640, 694, 10.2), (1902, 893, 8.0), (1902, 908, 8.0), (2640, 985, 7.2), (2640, 1005, 7.2), (2640, 900, 13), (2080, 850, 13), (2300, 676, 10.6), (2640, 690, 10.6)], lv, MID, vx(8.5), [(.8, .045), (.2, .010), (.05, .004)], .04)
hull("CreamBase", [at(1868, 985, 8.1), at(1908, 900, 8.1), at(2100, 915, 8.0), at(2100, 1060, 8.0), at(1860, 1060, 8.1), at(1905, 905, 9.0), at(2100, 915, 9.0), at(2100, 1060, 9.0), at(1860, 1060, 9.0)], cr, MID, vx(8), [(.6, .05), (.12, .016)], .05)
chim(1988, 2122, 582, 800, 11.2, 32, cr, 26, mat("plaster", "#ab9a86", 1.2, 1.4, var=.25), (mat("brick", "#8d4c3e", .8, 1.0, var=.3), 30, 3.5), .90, 1.0, .05)
c0 = chim(2126, 2196, 521, 690, 12.4, 33, cr2, 14, mat("plaster", "#a0866c", 1.2, 1.4), (mat("plaster", "#c98a5a", 1.2, 1), 26, 1), .90, .6, .10, top=(18, 503, mat("plaster", "#a5714e", 1.0, 1.0)))


def tiles(nm, E0, E1, R0, R1, cols, rows_, m, r=.10):
    """barrel tiles laid one by one"""
    for i in range(cols):
        for j in range(rows_):
            u_ = (i + .5) / cols
            v0, v1 = j / rows_ - .03, (j + 1.25) / rows_
            lo = (E0 * (1 - u_) + E1 * u_) * (1 - v0) + (R0 * (1 - u_) + R1 * u_) * v0
            hi = (E0 * (1 - u_) + E1 * u_) * (1 - v1) + (R0 * (1 - u_) + R1 * u_) * v1
            ax = hi - lo
            side = (E1 - E0).normalized()
            n = side.cross(ax).normalized()
            if n.z < 0:
                n = -n
            w_ = (E1 - E0).length / cols * .56
            bm = bmesh.new()
            R_ = []
            for q, (s, f) in enumerate(((0, 1.0), (.5, .94), (1, .84))):
                row = []
                for a_ in range(13):
                    t_ = math.pi * a_ / 12
                    row.append(bm.verts.new(lo + ax * s + side * math.cos(t_) * w_ * f + n * (math.sin(t_) * w_ * f * .8 + .05 * (1 - s))))
                R_.append(row)
            for q in range(2):
                for a_ in range(12):
                    bm.faces.new((R_[q][a_], R_[q][a_ + 1], R_[q + 1][a_ + 1], R_[q + 1][a_]))
            o = obj(nm, bm, MID, [random.choice(m)], smooth=True)
            md = o.modifiers.new("T", 'SOLIDIFY')
            md.thickness = .03
            chunk(o, 0, [(.2, .03)])


tm = [mat("brick", c_, .9, 1.0, var=.4) for c_ in ("#984e3e", "#a35a46", "#8a4636", "#9c5442")]
tE0, tE1, tR0, tR1 = at(2166, 606, 11.0), at(2560, 600, 11.0), at(2326, 500, 13.2), at(2640, 470, 13.2)
slab("TileBoard", [tE0, tE1, tR1, tR0], .12, mat("brick", "#884838", 1.0, 1.0), MID, vx(11), [(.4, .04)])
tiles("Tile", tE0, tE1, tR0, tR1, 14, 7, tm)
rx_ = (tR1 - tR0).normalized()
tiles("TileRidge", tR0 - rx_ * .1 + Vector((0, -.16, .0)), tR0 - rx_ * .1 + Vector((0, .16, .0)), tR1 + Vector((0, -.16, .0)), tR1 + Vector((0, .16, 0)), 1, 6, tm)
hull("TileHouse", [at(2194, 600, 11.25), at(2560, 600, 11.25), at(2194, 600, 13), at(2560, 600, 13), at(2194, 780, 11.25), at(2560, 780, 11.25), at(2194, 780, 13), at(2560, 780, 13)], cr2, MID, vx(11), [(.6, .05), (.14, .02)], .03)
win(2284, 640, 2332, 684, 11.18)

# soft twig close to the lens, lower left, for depth
IVG[0] = 'Near'
for x0, y0, x1, y1 in ((30, 1420, 95, 1215), (20, 1420, 40, 1290), (60, 1420, 130, 1300), (0, 1400, -10, 1260)):
    A_, B_ = at(x0, y0, .6), at(x1, y1, .6)
    for i in range(16):
        q = A_ * (1 - i / 15) + B_ * (i / 15)
        _g = _ov.setdefault('Near', ([], []))
        _g[0].append(orient(q + rv(.002), ((B_ - A_).normalized() + rv(.6)).normalized(), Vector((random.gauss(0, .5), -1, random.gauss(0, .5))), random.uniform(.010, .017)))
        _g[1].append((random.uniform(.3, .7), random.random()))
m_, t_ = _ov['Near']
scatter('NearTwig', OVAL[0], OVAL[1], m_, t_, leafm('roseleaf', '#515430', .34, .45, .35, .5, .08, 0), PLANT)

# ------------------------------------------------------------------ the rest of the town going down to the sea (seen between the big pieces)
rs = random.Random(77)
gr = mat("floor", "#5a4f38", 2.0, 1.5, var=.5, edge=0)
bm = bmesh.new()
nx_, ny_ = 110, 110
G = []
for j in range(ny_ + 1):
    y = 7.6 + (j / ny_) ** 2 * 150
    G.append([bm.verts.new((gx, y, floor_of_town(y, gx) + .4 * mnoise.noise(Vector((i * .5, j * .5, 0))))) for i in range(nx_ + 1) for gx in (-1.1 * y - 10 + (2.2 * y + 20) * i / nx_,)])
for j in range(ny_):
    for i in range(nx_):
        bm.faces.new((G[j][i], G[j][i + 1], G[j + 1][i + 1], G[j + 1][i]))
obj("Hill", bm, FAR, [gr], loc=Vector((0, 0, 0)), smooth=True)
bpy.context.view_layer.update()
occ = []
for ob in MID.objects:
    if ob.type != 'MESH' or ob.name.startswith(("Win", "Bush", "Cypress", "Tile")):
        continue
    P_ = [ob.matrix_world @ Vector(q) for q in ob.bound_box]
    x0_, x1_, y0_, y1_ = min(p.x for p in P_), max(p.x for p in P_), min(p.y for p in P_), max(p.y for p in P_)
    if y1_ > 7.6 and max(x1_ - x0_, y1_ - y0_) > .5:
        occ.append((x0_, x1_, y0_, y1_))
placed = []
wc = [cr, cr2, och, mat("plaster", "#c99c8c", 2.6, 1.0), mat("plaster", "#bba3a8", 2.6, 1.0)]
rcol = [redm, redD, purp, lv, roofm("pink", 3.0), roofm("#9c5f4e", 3.0), mat("plaster", "#cdb195", 2.6, 1.0), redm, redD]


def hits(x, y, r, m=.1):
    return any(x0_ - m < x + r and x1_ + m > x - r and y0_ - m < y + r and y1_ + m > y - r for x0_, x1_, y0_, y1_ in occ)


def town_house(p, w_, d_, an, rd):
    y = p.y
    z0 = floor_of_town(y, p.x)
    pxs = [C.W / 2 + C.F * (p.x + s * w_ * .6) / y for s in (-1, 1)]
    if min(pxs) > 800 and max(pxs) < 1500:
        zmax = 1.13 - (822 - 741) / 1827 * y
        h_ = rs.uniform(2.2, 3.6)
    else:
        zmax = 1.13 - (sky_px(y) + rs.uniform(-6, 26) - 741) / 1827 * y
        h_ = rs.uniform(1.6, 3.0)
    top = z0 + h_ + 1.3
    if top > zmax:
        h_ -= top - zmax
    h_ = max(h_, .6)
    e, f = Vector((math.cos(an), math.sin(an), 0)), Vector((-math.sin(an), math.cos(an), 0))
    z1 = z0 + h_
    q_ = Vector((p.x, p.y, 0))
    r0v, r1v = q_ - e * w_ / 2 + UPZ * (z1 + rd), q_ + e * w_ / 2 + UPZ * (z1 + rd)
    e0, e1 = q_ - e * w_ / 2 - f * d_ / 2 + UPZ * z1, q_ + e * w_ / 2 - f * d_ / 2 + UPZ * z1
    e2, e3 = q_ - e * w_ / 2 + f * d_ / 2 + UPZ * z1, q_ + e * w_ / 2 + f * d_ / 2 + UPZ * z1
    rm = rs.choice(rcol)
    v_ = vx(y, 2.0)
    ds = [(1.0, .10), (.3, .04), (.08, .012)] if y < 24 else [(1.0, .10), (.3, .04)] if y < 45 else [(1.0, .12)]
    slab("T_roof", [e0, e1, r1v, r0v], .2, rm, FAR, v_, ds, .03)
    slab("T_roof", [e3, e2, r0v, r1v], .2, rm, FAR, v_, ds, .03)
    i_ = .16
    wl = [q_ + e * sx_ * (w_ / 2 - i_) + f * sy_ * (d_ / 2 - i_) for sx_, sy_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    wmm = rs.choice(wc)
    hull("T_wall", [q + UPZ * (z1 + .02) for q in wl] + [q + UPZ * (z0 - 1) for q in wl] + [r0v + e * i_ - UPZ * .2, r1v - e * i_ - UPZ * .2], wmm, FAR, v_, ds[:1], .03)
    if y < 40:           # windows on the two sides turned to us
        for a_, b_, L_ in ((e, f, w_), (f, e, d_)):
            sg = -1 if b_.y > 0 else 1
            half = (d_ if b_ is f else w_) / 2 - i_
            nw = max(1, int(L_ / 1.5))
            for iw in range(nw):
                if rs.random() < .3 or h_ < 1.2:
                    continue
                c_ = q_ + b_ * sg * half + a_ * ((iw + .5) / nw - .5) * (L_ - .6) + UPZ * (z1 - rs.uniform(.55, .75))
                R_ = Matrix((a_, b_ * sg * -1, UPZ)).transposed().to_4x4()
                fr_ = mat("brick", "#8c6a50", .5, .6, haze=1)
                box("WinGlass", Matrix.Translation(c_) @ R_, .34, .05, .46, mat("floor", "#4c3c3a", .8, .1, rough=.15, spec=.5, edge=0), FAR, 0)
                for dx in (-.5, 0, .5):
                    box("WinBar", Matrix.Translation(c_) @ R_ @ Matrix.Translation((dx * .34, 0, 0)), .05 if dx else .03, .10, .52, fr_, FAR, .006)
                for dz in (-.5, 0, .5):
                    box("WinBar", Matrix.Translation(c_) @ R_ @ Matrix.Translation((0, 0, dz * .46)), .40, .098, .05 if dz else .03, fr_, FAR, .006)
    if rs.random() < .6:
        c_ = q_ + e * rs.uniform(-.3, .3) * w_ + f * rs.uniform(-.2, .2) * d_ + UPZ * (z1 + .2)
        s_ = rs.uniform(.32, .5)
        hh_ = min(rd + rs.uniform(.2, .6), zmax - z1 + (.25 if not (min(pxs) > 800 and max(pxs) < 1500) else -.12))
        if hh_ > .6:
            an2 = rs.uniform(0, 60)
            bx("T_chim", c_, s_, s_, hh_, an2, rs.choice(wc), FAR, .03, v_, [(.3, .03)], .9)
            bx("T_chimcap", c_ + UPZ * hh_, s_ * 1.15, s_ * 1.15, .10, an2, rs.choice((cr2, potm)), FAR, .02, v_, [(.3, .03)])


tries = 0
while len(placed) < 270 and tries < 24000:
    tries += 1
    near = tries < 9000
    y = rs.uniform(9.3, 30) if near else 11 + rs.random() ** 1.3 * 135
    x = rs.uniform(-.95, .9) * (y + (2 if near else 0))
    p = Vector((x, y, 0))
    w_, d_ = rs.uniform(2.2, 3.8), rs.uniform(2.0, 3.0)
    if (x + 8.6) ** 2 + (y - 17) ** 2 < 14 or hits(x, y, max(w_, d_) * .52) or any((p - q).length < (w_ + w2) * .52 + .25 for q, w2 in placed):
        continue
    placed.append((p, w_))
    town_house(p, w_, d_, math.radians(rs.uniform(-30, 30) + rs.choice((0, 90))), rs.uniform(.8, 1.4))
print("TOWN", len(placed), tries)
nb = 0
for i in range(900):
    y = 9.0 + rs.random() ** 1.5 * 70
    x = rs.uniform(-.95, .9) * (y + 2)
    mound = (x + 8.6) ** 2 + (y - 17) ** 2 < 12
    if any((Vector((x, y, 0)) - q).length < w2 * .58 for q, w2 in placed) or hits(x, y, .25, 0) or nb >= 230:
        continue
    nb += 1
    z0 = floor_of_town(y, x)
    k = mpp(y)
    H = min(rs.uniform(1.4, 3.0), max(.8, 1.13 - (sky_px(y) - 10 - 741) / 1827 * y - z0))
    if mound:
        H = .9
    q = Vector((x, y, z0)) - C.POS
    px, py = C.W / 2 + C.F * q.dot(C.RT) / q.dot(C.FW), C.H / 2 - C.F * q.dot(C.UP) / q.dot(C.FW)
    if rs.random() < .28 and not mound:
        cypress(px, py - H / k, py, H / k * .16, y, "#3b4230", .35, FAR)
    else:
        bush(px, py - .45 / k, rs.uniform(.6, 1.1) / k, y, 300, rs.choice(("#5a5f36", "#6a6238", "#4f5838")), rs.choice((None, None, "#b4668c")), 60, FAR)
for i in range(26):          # bushes that cover the mound on the left
    th, r_ = rs.uniform(0, 6.28), 2.5 * rs.random() ** .5
    x, y = -8.6 + r_ * math.cos(th), 17 + r_ * math.sin(th) * .9
    z0 = floor_of_town(y, x)
    k = mpp(y)
    q = Vector((x, y, z0 + .1)) - C.POS
    px, py = C.W / 2 + C.F * q.dot(C.RT) / q.dot(C.FW), C.H / 2 - C.F * q.dot(C.UP) / q.dot(C.FW)
    bush(px, py, rs.uniform(.6, .9) / k, y, 320, rs.choice(("#5a5f36", "#545a36", "#4f5838")), rs.choice((None, "#b4668c", "#c890a8")), 70, FAR)
# ------------------------------------------------------------------ backdrop picture (sky, sea, far islands), seen by the camera only
BD = 420.0
exec(compile(open(os.path.join(ROOT, "tools", "sunset_light.py"), encoding="utf-8").read(), "sunset_light.py", "exec"))
