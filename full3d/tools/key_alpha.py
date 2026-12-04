# Alpha of the keyed plates as small grey PNG sequences (the keyed movies are only read).
# blender -b --python tools/key_alpha.py -- <key_dir> <out_dir> <codes,comma>
import bpy, sys, os, glob
import numpy as np
a = sys.argv[sys.argv.index("--") + 1:]
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 960, 540, 100
sc.render.image_settings.file_format, sc.render.image_settings.color_mode = 'PNG', 'RGBA'
sc.render.film_transparent = True
sc.view_settings.view_transform = 'Standard'
ed = sc.sequence_editor_create()
strips = ed.strips if hasattr(ed, "strips") else ed.sequences
for code in a[2].split(","):
    f = glob.glob(os.path.join(a[0], "FlareU_A-%s*.mov" % code))[0]
    for s in list(strips):
        strips.remove(s)
    st = strips.new_movie(code, f, 1, 1)
    st.blend_type = 'ALPHA_OVER'
    st.transform.scale_x = st.transform.scale_y = 960 / st.elements[0].orig_width
    d = os.path.join(a[1], code)
    os.makedirs(d, exist_ok=True)
    sc.frame_start, sc.frame_end = 1, st.frame_final_duration
    sc.render.filepath = os.path.join(d, "a_")
    bpy.ops.render.render(animation=True)
    print("ALPHA", code, st.frame_final_duration)
