# Contact sheet. Run: blender -b --python scripts/sheet.py -- <out.png> <cols> <tile_w> <img|imgA+imgB> ...
# "A+B" tiles are a 50/50 blend of two images (plate over render, to check alignment).
import bpy, sys
import numpy as np

a = sys.argv[sys.argv.index("--") + 1:]
out, cols, tw = a[0], int(a[1]), int(a[2])
th = tw * 9 // 16


def load(p):
    im = bpy.data.images.load(p)
    im.scale(tw, th)
    arr = np.array(im.pixels[:], dtype=np.float32).reshape(th, tw, 4)[::-1].copy()
    arr[..., 3] = 1
    return arr


tiles = []
for spec in a[3:]:
    parts = spec.split("+")
    t = load(parts[0])
    if len(parts) > 1:
        t = t * 0.5 + load(parts[1]) * 0.5
    tiles.append(t)
while len(tiles) % cols:
    tiles.append(np.zeros((th, tw, 4), np.float32))
rows = [np.concatenate(tiles[i:i + cols], axis=1) for i in range(0, len(tiles), cols)]
sheet = np.concatenate(rows, axis=0)
o = bpy.data.images.new("s", sheet.shape[1], sheet.shape[0], alpha=True)
o.pixels.foreach_set(np.ascontiguousarray(sheet[::-1]).ravel())
o.filepath_raw = out
o.file_format = 'PNG'
o.save()
