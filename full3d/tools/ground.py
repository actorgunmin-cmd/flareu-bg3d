# Paper-craft ground for the sets: low torn-paper soil mounds, crumbs, small grass tufts, moss pieces and fallen petals,
# so stems grow out of something instead of standing on a bare floor. Uses the kit in pc.py.
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, noise
from pc import obj, paper, mixhex, coll, blade_mesh, solid, UPZ, PAPER

SOIL = dict(top="#d6a882", mid="#c4936f", crumb=("#a8775a", "#c9997a", "#dab394", "#93674f"))
GRASS = ("#86b845", "#9aca50", "#72a648", "#aacb5c", "#66994a")


def _soil(hexs):
    f, t, m = PAPER["fibre"], PAPER["tooth"], PAPER["mottle"]
    PAPER.update(fibre=2.6, tooth=2.4, mottle=2.4)
    mt = paper(hexs, bump=1.1, rough=.95, key="soil")
    PAPER.update(fibre=f, tooth=t, mottle=m)
    return mt


def mound(name, x, y, rx, ry, h, hexs, co, rnd, rot=0.0, n=220, rings=30, z0=0.0, ragged=.16):
    """one torn sheet of pulp: ragged outline, soft uneven top, thin edge on the floor"""
    sd = Vector((rnd.uniform(-50, 50), rnd.uniform(-50, 50), 0))
    n = int(n * 1.5 * (.5 + .5 * max(rx, ry) / min(rx, ry)))
    bm = bmesh.new()
    rows = []
    for i in range(1, rings + 1):
        r = (i / rings) ** .85
        row = []
        for j in range(n):
            a = 2 * math.pi * j / n
            d = Vector((math.cos(a), math.sin(a), 0))
            w = 1 + ragged * noise.noise(d * 1.6 + sd)
            e = Vector((d.x * rx, d.y * ry, 0)) / min(rx, ry)          # torn edge: same tooth size all round, also at the narrow ends
            hi = (ragged * .40 * noise.noise(e * 5.0 + sd * 1.3) + ragged * .20 * noise.noise(e * 15.0 + sd * .7)) * min(rx, ry)
            px, py = r * (w * rx + hi) * d.x, r * (w * ry + hi) * d.y
            q = Vector((px, py, 0))
            prof = max(0.0, 1 - r ** 2.6) ** .75
            bump = .32 * noise.noise(q * 7 + sd) + .22 * noise.noise(q * 19 + sd) + .12 * noise.noise(q * 47 + sd)
            z = h * prof * (1 + bump * 1.2) + .004 * (1 - r ** 8)
            row.append(bm.verts.new((px, py, max(z, .0012))))
        rows.append(row)
    c = bm.verts.new((0, 0, h))
    for j in range(n):
        bm.faces.new((c, rows[0][j], rows[0][(j + 1) % n]))
    for i in range(rings - 1):
        for j in range(n):
            bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][(j + 1) % n], rows[i][(j + 1) % n]))
    low = [bm.verts.new((v.co.x * 1.004, v.co.y * 1.004, -.004)) for v in rows[-1]]
    for j in range(n):
        bm.faces.new((rows[-1][j], low[j], low[(j + 1) % n], rows[-1][(j + 1) % n]))
    for f in bm.faces:
        f.smooth = True
    ob = obj(name, bm, co, [_soil(hexs)], loc=Vector((0, 0, 0)))
    ob.location = (x, y, z0)
    ob.rotation_euler = (0, 0, rot)
    return ob


def _in(rnd, x, y, rx, ry, rot, r0, r1):
    a, r = rnd.uniform(0, 2 * math.pi), math.sqrt(rnd.uniform(r0 * r0, r1 * r1))
    u, v = r * rx * math.cos(a), r * ry * math.sin(a)
    return Vector((x + u * math.cos(rot) - v * math.sin(rot), y + u * math.sin(rot) + v * math.cos(rot), 0)), r


def crumbs(name, x, y, rx, ry, n, co, rnd, rot=0.0, size=(.004, .013), cols=None, r0=.2, r1=1.18, z0=0.0, h=.02):
    cols = cols or SOIL["crumb"]
    by = {}
    for i in range(n):
        p, r = _in(rnd, x, y, rx, ry, rot, r0, r1)
        if r > 1 and rnd.random() < (r - 1) * 2.4:
            continue
        s = rnd.uniform(*size) * (1 if r < 1 else .7)
        z = z0 + (h * max(0.0, 1 - r * r) if r < 1 else 0) + s * .3
        bm = by.setdefault(rnd.choice(cols), bmesh.new())
        m = Matrix.Translation((p.x, p.y, z)) @ Matrix.Rotation(rnd.uniform(0, 6.3), 4, 'Z') @ Matrix.Rotation(rnd.uniform(-.5, .5), 4, 'X') @ Matrix.Diagonal((s * rnd.uniform(.8, 1.5), s * rnd.uniform(.7, 1.1), s * rnd.uniform(.45, .8), 1))
        k = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1, matrix=m)
        for v in k["verts"]:
            v.co += (v.co - Vector((p.x, p.y, z))) * .28 * noise.noise(v.co * 160)
    for hx, bm in by.items():
        for f in bm.faces:
            f.smooth = True
        obj(name + "_crumb", bm, co, [_soil(hx)], loc=Vector((0, 0, 0)))


def tuft(p, n, h0, h1, co, rnd, cols=GRASS, spread=58, wr=.15, z0=0.0, prof=None):
    """small cut-paper grass: narrow folded blades from one root"""
    for i in range(n):
        L = rnd.uniform(h0, h1)
        a = math.radians((i + .5) / n * 2 * spread - spread + rnd.uniform(-9, 9))
        lean = math.radians(rnd.uniform(-8, 34))
        bm = bmesh.new()
        M = Matrix.Rotation(a, 4, 'Y') @ Matrix.Rotation(lean, 4, 'X') @ Matrix.Rotation(math.pi / 2, 4, 'X')
        blade_mesh(bm, M, L, L * wr, prof or (lambda t: 0.0 if t >= 1 else (.62 + .38 * math.sin(math.pi * min(1, t * 1.6) / 2)) * (1 - t ** 2.2) ** .9), rows=14, cols=2, crease=.30, curl=rnd.uniform(.02, .16))
        hx = rnd.choice(cols)
        o = obj("Grass", bm, co, [paper(hx, thin=.2), paper(mixhex(hx, "#f4ffd0", .3))], loc=Vector((0, 0, 0)))
        o.location = p + Vector((rnd.uniform(-.012, .012), rnd.uniform(-.012, .012), z0 - .004))
        o.rotation_euler = (0, 0, rnd.uniform(-.5, .5))
        solid(o, .0016)


def petals(x, y, rx, ry, n, co, rnd, cols, size=(.03, .055), rot=0.0):
    """a few fallen paper petals"""
    for i in range(n):
        p, r = _in(rnd, x, y, rx, ry, rot, .8, 1.5)
        L = rnd.uniform(*size)
        bm = bmesh.new()
        blade_mesh(bm, Matrix.Rotation(rnd.uniform(-.25, .25), 4, 'X') @ Matrix.Rotation(rnd.uniform(-.3, .3), 4, 'Y'), L, L * .62, lambda t: 0.0 if t >= 1 else .2 + .8 * math.sin(math.pi * min(1, t / .74) / 2) * (math.sqrt(max(0, 1 - ((t - .74) / .26) ** 2)) if t > .74 else 1), rows=18, cols=3, crease=-.2, curl=.14)
        hx = rnd.choice(cols)
        o = obj("FallenPetal", bm, co, [paper(hx, thin=.1), paper(mixhex(hx, "#ffffff", .25))], loc=Vector((0, 0, 0)))
        o.location = (p.x, p.y, .006)
        o.rotation_euler = (0, 0, rnd.uniform(0, 6.3))
        solid(o, .0015)


def bed(name, x, y, rx, ry, co, seed, rot=0.0, h=.030, grass=10, blades=(4, 7), gh=(.035, .085), crumb=90, petal=0, petal_cols=(), soil=None, cols=GRASS, z0=0.0, second=True, size=(.004, .013)):
    """soil bed: two torn sheets, crumbs, tufts round the rim"""
    rnd = random.Random(seed)
    S = soil or SOIL
    DUST.append((x, y, rx, ry, rot))
    mound(name + "_soil", x, y, rx, ry, h, S["top"], co, rnd, rot, z0=z0)
    if second:
        mound(name + "_soil2", x + rnd.uniform(-.1, .1) * rx, y + rnd.uniform(-.05, .15) * ry, rx * .70, ry * .66, h * 1.55, S["mid"], co, rnd, rot, z0=z0)
    crumbs(name, x, y, rx, ry, crumb, co, rnd, rot, cols=S["crumb"], z0=z0, h=h, size=size)
    for i in range(grass):
        p, r = _in(rnd, x, y, rx, ry, rot, .55, 1.08)
        tuft(p, rnd.randint(*blades), gh[0], gh[1], co, rnd, cols, z0=z0 + (h * .6 * max(0, 1 - r * r)))
    if petal:
        petals(x, y, rx, ry, petal, co, rnd, petal_cols, rot=rot)


DUST = []      # ellipses (x, y, rx, ry, rot) where the floor takes on some of the soil colour


def row(name, p0, p1, nrm, co, seed, depth=.10, h=.020, gap=.26, gh=(.04, .10), size=(.005, .014), crumb=26, fill=.8, blades=(3, 6)):
    """broken strip of soil and grass along the foot of something that stands on the floor: from p0 to p1, nrm points to the viewer side"""
    rnd = random.Random(seed)
    d = p1 - p0
    L = d.length
    d = d / L
    rot = math.atan2(d.y, d.x)
    t = 0.0
    while t < L:
        w = rnd.uniform(.40, .95) * max(.6, depth / .1)
        if rnd.random() < fill:
            c = p0 + d * min(L, t + w / 2) + nrm * depth * rnd.uniform(.05, .55)
            rx, ry = w * rnd.uniform(.5, .7), depth * rnd.uniform(.7, 1.25)
            mound(name + "_soil", c.x, c.y, rx, ry, h * rnd.uniform(.6, 1.2), rnd.choice((SOIL["top"], SOIL["top"], SOIL["mid"])), co, rnd, rot + rnd.uniform(-.12, .12), n=150, rings=20)
            crumbs(name, c.x, c.y, rx, ry, int(crumb * w), co, rnd, rot, size=size, h=h)
            DUST.append((c.x, c.y, rx, ry, rot))
        t += w * rnd.uniform(.8, 1.1)
    t = rnd.uniform(0, gap)
    while t < L:
        for k in range(rnd.choice((1, 1, 2, 3))):
            q = p0 + d * min(L, max(0, t + rnd.uniform(-.5, .5) * gap * .5)) + nrm * depth * rnd.uniform(.12, .9)
            tuft(q, rnd.randint(*blades), gh[0], gh[1], co, rnd)
        t += gap * rnd.uniform(.5, 1.8)


def floor_dust(floor, col="#cf9f7d", amount=.62):
    """soil worked into the floor round the beds: soft uneven stain, so the soil does not end like a sticker"""
    from pc import lin
    mt = floor.data.materials[0]
    nt = mt.node_tree
    N, L = nt.nodes.new, nt.links.new
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    src = b.inputs["Base Color"].links[0].from_socket
    geo = N("ShaderNodeNewGeometry")
    ns = []
    for sc, de in ((2.6, 5), (14, 5)):
        n = N("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = sc, de
        L(geo.outputs["Position"], n.inputs["Vector"])
        ns.append(n.outputs[0])

    def m(op, x, y=None, z=None):
        q = N("ShaderNodeMath")
        q.operation = op
        for i, v in enumerate((x, y, z)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                q.inputs[i].default_value = v
            else:
                L(v, q.inputs[i])
        return q.outputs[0]
    wob = m('ADD', m('MULTIPLY', m('SUBTRACT', ns[0], .5), 1.5), m('MULTIPLY', m('SUBTRACT', ns[1], .5), .8))
    tot = None
    for x, y, rx, ry, rot in DUST:
        mp = N("ShaderNodeMapping")
        mp.vector_type = 'TEXTURE'
        mp.inputs["Location"].default_value = (x, y, 0)
        mp.inputs["Rotation"].default_value = (0, 0, rot)
        mp.inputs["Scale"].default_value = (rx + .12, ry + .12, 1)
        L(geo.outputs["Position"], mp.inputs[0])
        ln = N("ShaderNodeVectorMath")
        ln.operation = 'LENGTH'
        L(mp.outputs[0], ln.inputs[0])
        v = ln.outputs["Value"]
        tot = v if tot is None else m('SMOOTH_MIN', tot, v, .25)
    if tot is None:
        return
    mr = N("ShaderNodeMapRange")
    mr.interpolation_type = 'SMOOTHERSTEP'
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 2.1, .75
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 0, amount
    L(m('ADD', tot, wob), mr.inputs["Value"])
    mx = N("ShaderNodeMix")
    mx.data_type = 'RGBA'
    L(mr.outputs[0], mx.inputs[0])
    L(src, mx.inputs[6])
    mul = N("ShaderNodeHueSaturation")
    mul.inputs["Color"].default_value = lin(col) + [1]
    L(m('ADD', m('MULTIPLY', m('SUBTRACT', ns[1], .5), .7), 1.0), mul.inputs["Value"])
    L(mul.outputs[0], mx.inputs[7])
    L(mx.outputs[2], b.inputs["Base Color"])