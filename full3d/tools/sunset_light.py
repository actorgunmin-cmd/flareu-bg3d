# Backdrop, light, cameras and render of the sunset set (executed by sunset_set.py).
bim = bpy.data.images.load(os.path.join(ROOT, "gen", "tex", "sunset_backdrop_tall.png" if CAMN == "G02" else "sunset_backdrop.png"))      # covers -600..2700 x -260..1400 of the reference space
bim.colorspace_settings.name = 'sRGB'
BX0, BX1, BY0, BY1 = -900, 3000, -360, 1420
bm = bmesh.new()
uvl = bm.loops.layers.uv.new("UVMap")
cs_ = [(BX0, BY1), (BX1, BY1), (BX1, BY0), (BX0, BY0)]
f = bm.faces.new([bm.verts.new(C.POS + ray(x, y) * BD) for x, y in cs_])
for lp_, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
    lp_[uvl].uv = uv
m, t, b, out = start("Backdrop")
ti = t.N("ShaderNodeTexImage")
ti.image, ti.interpolation, ti.extension = bim, 'Cubic', 'EXTEND'
em = t.N("ShaderNodeEmission")
t.L(ti.outputs[0], em.inputs[0])
t.L(em.outputs[0], out.inputs["Surface"])
me = bpy.data.meshes.new("Backdrop")
bm.to_mesh(me)
bm.free()
me.materials.append(m)
bd = bpy.data.objects.new("Backdrop", me)
SKY.objects.link(bd)
bd.visible_diffuse = bd.visible_shadow = False

# light: low warm key from the right and slightly behind, sky as a big soft fill, a touch of glow from the visible sun
PH, EL = math.radians(70), math.radians(23)
kd = Vector((math.sin(PH) * math.cos(EL), math.cos(PH) * math.cos(EL), math.sin(EL)))
key = sun("KEY_low_sun", kd, 8.7, 1.2, (1.0, .74, .52))
PH2, EL2 = math.radians(13), math.radians(9)
rim = sun("RIM_visible_sun", Vector((math.sin(PH2) * math.cos(EL2), math.cos(PH2) * math.cos(EL2), math.sin(EL2))), 1.2, 4.0, (1.0, .58, .34))
soft = sun("FRONT_soft", Vector((-.35, -1, .7)), .55, 50, (1.0, .74, .70))
# world: warm near the horizon, violet above
w = bpy.data.worlds.new("W")
try:
    w.use_nodes = True
except Exception:
    pass
nt = w.node_tree
bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
tc = nt.nodes.new("ShaderNodeTexCoord")
sp = nt.nodes.new("ShaderNodeSeparateXYZ")
nt.links.new(tc.outputs["Generated"], sp.inputs[0])
rp = nt.nodes.new("ShaderNodeValToRGB")
nt.links.new(sp.outputs[2], rp.inputs[0])
cr_ = rp.color_ramp
cr_.elements[0].position, cr_.elements[0].color = 0.0, (.85, .50, .40, 1)
cr_.elements[1].position, cr_.elements[1].color = 1.0, (.48, .46, .66, 1)
e_ = cr_.elements.new(.12)
e_.color = (1.0, .58, .42, 1)
e_ = cr_.elements.new(.40)
e_.color = (.80, .56, .58, 1)
nt.links.new(rp.outputs[0], bg.inputs[0])
bg.inputs[1].default_value = .56
C.sc.world = w
# two keys, same sun: the group on the right (planter, its plants, the houses behind it) is lit by its own key, which everything shadows;
# the rest of the set is lit by the main key, which that group does not block - only its hanging ivy does, for the dapple on the floor
bpy.context.view_layer.update()
right, blk, main = (bpy.data.collections.new(n) for n in ("LL_right", "LL_key_blockers", "LL_main"))
for o in bpy.data.objects:
    if o.type not in ("MESH", "CURVE") or o.name.startswith("Backdrop"):
        continue
    ww = o.matrix_world.translation
    rg = o.name.startswith(("Planter", "Soil", "IvyLeavesTop", "RoseLeavesTop", "RoseLeavesHang", "LavR", "CreamBase", "Tile", "IvyLeavesHang")) or \
        (o.name.startswith(("Chim", "Cypress", "Rose", "IvyStem")) and not o.name.startswith("RoseLeaves") and ww.x > 1.6 and ww.y < 14)
    (right if rg else main).objects.link(o)
    if not (rg and not o.name.startswith(("IvyLeavesHang", "IvyStem"))) and not o.name.startswith(("NearTwig", "T_", "Hill")):
        blk.objects.link(o)
    if o.name.startswith(("T_", "Hill")):
        blk.objects.link(o)
key.light_linking.receiver_collection = main
key.light_linking.blocker_collection = blk
key2 = sun("KEY_right", kd, 8.7, 1.2, (1.0, .74, .52))
key2.light_linking.receiver_collection = right
rim2 = sun("RIM_right", Vector((math.sin(PH2) * math.cos(EL2 * 1.6), math.cos(PH2) * math.cos(EL2 * 1.6), math.sin(EL2 * 1.6))), 3.2, 3.0, (1.0, .62, .38))
rim2.light_linking.receiver_collection = right
for o in BLOCK.objects:
    o.hide_render = CAMN != "G08"
cams = dict(G08=camera("CAM_G08", C.POS, 90, 2.05973, 2923.2, 4.6, 6.3),
            G02=camera("CAM_G02", Vector((.4237, 4.1206, 1.7949)), 92.04, 5.5087, 2923.2, 2.2, 9.0),
            G03=camera("CAM_G03", Vector((-.1715, 3.8122, 1.6464)), 102.098, -9.7717, 2923.2, 2.2, 9.0))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
C.sc.camera = cams[CAMN]
if len(a) > 5 and a[5] == "save":
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "out", "sets", "SUNSET_full3d.blend"), compress=True)
print("OBJECTS", len(bpy.data.objects))
render(OUT, cams[CAMN], PCT, SMP)
