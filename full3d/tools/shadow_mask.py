# Where the performers' real shadows may land: coverage masks of the block and of the floor as the camera sees them.
# blender -b <set.blend> --python tools/shadow_mask.py -- <project_dir> <name> <block collection> <floor collection>
import bpy, sys, os
a = sys.argv[sys.argv.index("--") + 1:]
root, name = a[0], a[1]
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, 100
sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.use_adaptive_sampling = 16, False, False
sc.cycles.max_bounces = 0
sc.cycles.device = 'CPU'
sc.render.film_transparent = True
im = sc.render.image_settings
im.file_format, im.color_mode, im.color_depth = 'PNG', 'RGBA', '8'
if len(a) > 4:
    sc.camera = bpy.data.objects[a[4]]
print('CAMS', [o.name for o in bpy.data.objects if o.type == 'CAMERA'])
sc.camera.data.dof.use_dof = False
print("COLLS", [(c.name, len(c.objects)) for c in bpy.data.collections], "CAM", sc.camera.name)
for cn in (a[5].split(',') if len(a) > 5 else []):      # pieces that get their own plate on top
    for nm in [o.name for o in bpy.data.collections[cn].all_objects]:
        bpy.data.objects[nm].hide_render = True
for tag, cn in (("block", a[2]), ("floor", a[3])):
    keep = set(o.name for o in bpy.data.objects if o.name.startswith(cn[5:])) if cn.startswith('name:') else set(o.name for o in bpy.data.collections[cn].all_objects)
    for o in bpy.data.objects:
        if o.type in ('MESH', 'CURVE'):
            o.is_holdout = o.name not in keep
            if o.name.startswith(("Backdrop", "Sky")):
                o.hide_render = True
    sc.render.filepath = os.path.join(root, "gen", "shadow", "mask_%s_%s.png" % (name, tag))
    bpy.ops.render.render(write_still=True)
