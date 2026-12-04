# Which parts of the set the key light reaches (white = lit, black = already in a shadow of the set or facing away).
# blender -b <set.blend> --python tools/lit_pass.py -- <project> <name> <camera object> [collections whose pieces the camera does not see]
import bpy, sys, os
a = sys.argv[sys.argv.index("--") + 1:]
root, name, cam = a[0], a[1], a[2]
hid = a[3].split(",") if len(a) > 3 else []
sc = bpy.context.scene
m = bpy.data.materials.new("WHITE")
try:
    m.use_nodes = True
except Exception:
    pass
nt = m.node_tree
nt.nodes.clear()
d, out = nt.nodes.new("ShaderNodeBsdfDiffuse"), nt.nodes.new("ShaderNodeOutputMaterial")
d.inputs[0].default_value = (1, 1, 1, 1)
nt.links.new(d.outputs[0], out.inputs[0])
bpy.context.view_layer.material_override = m
no = set(o.name for c in hid if c in bpy.data.collections for o in bpy.data.collections[c].all_objects)
for o in bpy.data.objects:
    if o.type in ('MESH', 'CURVE'):
        o.visible_camera = o.name not in no and not o.name.startswith("Gobo")
        if o.name.startswith(("Backdrop",)):
            o.hide_render = True
    if o.type == 'LIGHT':
        o.hide_render = not o.name.startswith("KEY")
        if not o.hide_render:
            o.data.energy = 3.14159
if sc.world:
    sc.world = None
sc.camera = bpy.data.objects[cam]
sc.camera.data.dof.use_dof = False
r = sc.render
r.engine = 'CYCLES'
r.resolution_x, r.resolution_y, r.resolution_percentage, r.film_transparent = 1920, 1080, 100, False
cy = sc.cycles
cy.samples, cy.use_adaptive_sampling, cy.use_denoising, cy.max_bounces = 32, False, False, 0
cy.device = 'CPU'
sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure, sc.view_settings.gamma = 'Raw', 'None', 0, 1
im = r.image_settings
im.file_format, im.color_mode, im.color_depth = 'PNG', 'BW', '16'
r.filepath = os.path.join(root, "gen", "shadow", "lit_%s.png" % name)
bpy.ops.render.render(write_still=True)
print("LIT", r.filepath)