# Review 12-04 evening (user: "the ribbon floats, it needs a starting point"): in the saved H01 town set the banner is raised until its top
# runs .01 m up into the cap of the block, so it hangs from under the cap's overhang as in the reference (same as town3d.hang_banner).
#   blender -b out/sets/TOWN_full3d_H01.blend --python tools/town_h01_banner.py
import bpy
ob = bpy.data.objects["Banner"]
cap = [o for o in bpy.data.objects if o.name.startswith("Block_cap")]
bpy.context.view_layer.update()
V = [o.matrix_world @ v.co for o in cap for v in o.data.vertices]
c = sum(V, V[0] * 0) / len(V)
R = max((v - c).to_2d().length for v in V)
z_cap = min(v.z for v in V if (v - c).to_2d().length > .97 * R)          # underside of the overhang (outer ring; the well inside goes lower)
top = max((ob.matrix_world @ v.co).z for v in ob.data.vertices)
ob.location.z += z_cap + .010 - top
print("BANNER raised", round(z_cap + .010 - top, 4), "m; cap underside", round(z_cap, 4))
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath, compress=True)
print("SAVED", bpy.data.filepath)
