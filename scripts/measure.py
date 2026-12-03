# Grab one full-resolution frame of a movie, optionally save gridded crops for measuring pixel positions.
# Run: blender -b --python scripts/measure.py -- <movie> <frame> <out_prefix> [x0,y0,x1,y1[,zoom] ...]
# Grid: thin white every 50 px, black every 100 px, thick black every 500 px (source pixels).
import bpy, sys, os
import numpy as np

a = sys.argv[sys.argv.index("--") + 1:]
mov, fr, pre = a[0], int(a[1]), a[2]
sc = bpy.context.scene
ed = sc.sequence_editor_create()
strips = ed.strips if hasattr(ed, "strips") else ed.sequences
st = strips.new_movie("m", mov, 1, 1)
W, H = st.elements[0].orig_width, st.elements[0].orig_height
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'
sc.view_settings.view_transform = 'Standard'
sc.frame_set(fr if fr > 0 else st.frame_final_duration + fr)
full = pre + "_full.png"
sc.render.filepath = full
bpy.ops.render.render(write_still=True)
print("GRAB", W, H, st.frame_final_duration)
if len(a) > 3:
    im = bpy.data.images.load(full)
    px = np.array(im.pixels[:], dtype=np.float32).reshape(H, W, 4)[::-1].copy()
    g = px.copy()
    for x in range(0, W, 50):
        g[:, x:x + (3 if x % 500 == 0 else 1)] = (0, 0, 0, 1) if x % 100 == 0 else (1, 1, 1, 1)
    for y in range(0, H, 50):
        g[y:y + (3 if y % 500 == 0 else 1), :] = (0, 0, 0, 1) if y % 100 == 0 else (1, 1, 1, 1)
    for i, spec in enumerate(a[3:]):
        v = [int(t) for t in spec.split(",")]
        z = v[4] if len(v) > 4 else 1
        c = g[v[1]:v[3], v[0]:v[2]]
        c = np.repeat(np.repeat(c, z, axis=0), z, axis=1)
        o = bpy.data.images.new("c", c.shape[1], c.shape[0], alpha=True)
        o.pixels.foreach_set(np.ascontiguousarray(c[::-1]).ravel())
        o.filepath_raw = "%s_crop%d_x%d_y%d_z%d.png" % (pre, i, v[0], v[1], z)
        o.file_format = 'PNG'
        o.save()
