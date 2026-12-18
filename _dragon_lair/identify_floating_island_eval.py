import bpy, bmesh
from collections import defaultdict, Counter
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
s=bpy.context.scene; s.frame_set(0); bpy.context.view_layer.update()
ob=bpy.data.objects['Black Dragon v2']; dg=bpy.context.evaluated_depsgraph_get(); ev=ob.evaluated_get(dg); me=ev.to_mesh()
mats=[m.name if m else '?' for m in me.materials]
bm=bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
parent=list(range(len(bm.verts)))
def find(a):
    while parent[a]!=a:
        parent[a]=parent[parent[a]]; a=parent[a]
    return a
for e in bm.edges:
    ra,rb=find(e.verts[0].index),find(e.verts[1].index)
    if ra!=rb: parent[rb]=ra
groups=defaultdict(list)
for v in bm.verts: groups[find(v.index)].append(v)
target=Vector((-0.028,-5.419,7.209))
best=None
for vs in groups.values():
    if len(vs)!=56: continue
    pts=[ob.matrix_world@v.co for v in vs]
    lo=Vector((min(p.x for p in pts),min(p.y for p in pts),min(p.z for p in pts)))
    hi=Vector((max(p.x for p in pts),max(p.y for p in pts),max(p.z for p in pts)))
    c=(lo+hi)/2; d=(c-target).length
    if best is None or d<best[0]:
        ms=Counter(mats[f.material_index] for v in vs for f in v.link_faces)
        best=(d,c,ms)
print('CLOSEST_EVAL',round(best[0],4),tuple(round(x,3) for x in best[1]),dict(best[2]))
ev.to_mesh_clear(); bm.free()
