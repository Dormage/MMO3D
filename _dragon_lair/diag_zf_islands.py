import sys, bpy, bmesh
from mathutils import Vector
sys.path.insert(0, "/home/dormage/.dsh/skills/blender-asset-qa/scripts")
import qa_check as qa
ob = bpy.data.objects["Black Dragon"]
rig = bpy.data.objects["Black Dragon Rig"]
print("POSE_POSITION", rig.data.pose_position, "action", rig.animation_data.action, "frame", bpy.context.scene.frame_current)
bm = qa._mesh_world(ob, True)
bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
isl = qa._islands(bm)
islands = {}
for i, g in enumerate(isl):
    islands.setdefault(g, []).append(i)
for g in (139, 140, 141, 142):
    vs = [bm.verts[i].co for i in islands[g]]
    lo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    hi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    print("ISLAND", g, "verts", len(vs), "lo", tuple(round(x,3) for x in lo), "hi", tuple(round(x,3) for x in hi), "center", tuple(round(x,3) for x in (lo+hi)/2))
# print pair triangle coords
bm_t = bm.copy(); bmesh.ops.triangulate(bm_t, faces=bm_t.faces[:]); bm_t.verts.ensure_lookup_table(); bm_t.faces.ensure_lookup_table()
tris = []
for f in bm_t.faces:
    tris.append(tuple(v.index for v in f.verts))
for ti in (5562, 17961):
    print("TRI", ti, [tuple(round(x,3) for x in bm.verts[i].co) for i in tris[ti]], "island", isl[tris[ti][0]])
