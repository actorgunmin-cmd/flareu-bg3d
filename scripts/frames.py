# Pull first / middle / last frame of every shot and lay them out as contact sheets (read-only on the footage).
# Run: blender -b --python scripts/frames.py -- <footage_dir> <out_dir> [width] [name_filter]
import bpy, sys, os, glob
import numpy as np

a = sys.argv[sys.argv.index("--") + 1:]
src, out = a[0], a[1]
Wd = int(a[2]) if len(a) > 2 else 640
flt = a[3] if len(a) > 3 else ""
os.makedirs(out, exist_ok=True)
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = Wd, Wd * 9 // 16, 100
sc.render.image_settings.file_format = 'PNG'
sc.view_settings.view_transform = 'Standard'
ed = sc.sequence_editor_create()
strips = ed.strips if hasattr(ed, "strips") else ed.sequences
rows = []
for f in sorted(glob.glob(os.path.join(src, "*.m*"))):
    nm = os.path.splitext(os.path.basename(f))[0]
    if flt and flt not in nm:
        continue
    for s in list(strips):
        strips.remove(s)
    st = strips.new_movie(nm, f, 1, 1)
    n = st.frame_final_duration
    try:
        st.transform.scale_x = st.transform.scale_y = Wd / st.elements[0].orig_width
    except Exception as e:
        print("scale skipped", e)
    tiles = []
    for fr in (1, max(1, n // 2), n):
        sc.frame_set(fr)
        p = os.path.join(out, "%s_f%04d.png" % (nm, fr))
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(p)
        tiles.append(np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4))
        bpy.data.images.remove(im)
    rows.append((nm, n, np.concatenate(tiles, axis=1)))
    print("SHOT", nm, "frames", n)
per = 4
for i in range(0, len(rows), per):
    grp = rows[i:i + per]
    sheet = np.concatenate([r[2] for r in reversed(grp)], axis=0)
    o = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0], alpha=True)
    o.pixels.foreach_set(sheet.ravel())
    o.filepath_raw = os.path.join(out, "sheet_%02d_%s.png" % (i // per, "_".join(r[0].split("-")[-1][:3] for r in grp)))
    o.file_format = 'PNG'
    o.save()
    print("SHEET", o.filepath_raw, [r[0] for r in grp])
