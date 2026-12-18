import bpy, bmesh
from collections import defaultdict, Counter
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
ob=bpy.data.objects['Black Dragon v2']; me=ob.data; mats=[m.name if m else '?' for m in me.materials]
print('MESH_SCALE',tuple(ob.matrix_world.to_scale()),'parent',ob.parent.name if ob.parent else None)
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
rows=[]
for vs in groups.values():
    if len(vs)!=56: continue
    pts=[ob.matrix_world@v.co for v in vs]
    lo=Vector((min(p.x for p in pts),min(p.y for p in pts),min(p.z for p in pts)))
    hi=Vector((max(p.x for p in pts),max(p.y for p in pts),max(p.z for p in pts)))
    c=(lo+hi)/2
    ms=Counter(mats[f.material_index] for v in vs for f in v.link_faces)
    rows.append(((c-target).length,c,ms))
for dist,c,ms in sorted(rows)[:8]:
    print('ISLAND56_BBOX',round(dist,3),tuple(round(x,3) for x in c),dict(ms))
print('N56',len(rows))
# also check if any 56-vert group bbox near target with tolerance .3
