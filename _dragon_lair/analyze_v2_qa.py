import bpy, bmesh, math
from collections import defaultdict, Counter
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
ob=bpy.data.objects['Black Dragon v2']; me=ob.data
# UV zero-area by material (full mesh)
uv=me.uv_layers.active.data
mats=[m.name if m else 'NONE' for m in me.materials]
zero_by_mat=Counter(); total_by_mat=Counter(); zero_faces=[]
for p in me.polygons:
    uvs=[uv[li].uv for li in p.loop_indices]
    a2=sum(uvs[i].x*uvs[(i+1)%len(uvs)].y - uvs[(i+1)%len(uvs)].x*uvs[i].y for i in range(len(uvs)))
    mat=mats[p.material_index] if p.material_index < len(mats) else 'NONE'
    total_by_mat[mat]+=1
    if abs(a2)<1e-12:
        zero_by_mat[mat]+=1
        if len(zero_faces)<10: zero_faces.append((mat, tuple(round(x,2) for x in p.center)))
print('ZERO_UV_BY_MAT', dict(zero_by_mat))
print('TOTAL_BY_MAT', dict(total_by_mat))
print('ZERO_EXAMPLES', zero_faces)
# BMesh analyses
bm=bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table(); bm.faces.ensure_lookup_table()
# union find islands
parent=list(range(len(bm.verts)))
def find(a):
    while parent[a]!=a:
        parent[a]=parent[parent[a]]; a=parent[a]
    return a
def union(a,b):
    ra,rb=find(a),find(b)
    if ra!=rb: parent[rb]=ra
for e in bm.edges:
    union(e.verts[0].index,e.verts[1].index)
groups=defaultdict(list)
for v in bm.verts: groups[find(v.index)].append(v)
# summarize 56-vert islands
for g,vs in groups.items():
    if len(vs)==56:
        pts=[ob.matrix_world@v.co for v in vs]
        c=Vector((sum(p.x for p in pts)/len(pts),sum(p.y for p in pts)/len(pts),sum(p.z for p in pts)/len(pts)))
        ms=Counter(); nf=0
        for v in vs:
            for f in v.link_faces:
                nf+=1; ms[mats[f.material_index]]+=1
        print('ISLAND56','verts',len(vs),'center',tuple(round(x,2) for x in c),'faces',len(set(f.index for v in vs for f in v.link_faces)),'mats',dict(ms))
# nonmanifold edges
nm=[]
for e in bm.edges:
    if len(e.link_faces)>2:
        nm.append((len(e.link_faces), tuple(round(x,2) for x in e.verts[0].co), tuple(round(x,2) for x in e.verts[1].co)))
print('NONMANIFOLD',len(nm),nm[:20])
# directed edges repeated (inconsistent)
dird=defaultdict(list)
for f in bm.faces:
    for l in f.loops:
        key=(l.vert.index,l.link_loop_next.vert.index)
        dird[key].append((f, mats[f.material_index], l.vert.co.copy()))
bad=[(k,v) for k,v in dird.items() if len(v)>1]
print('INCONSISTENT_DIRECTED',len(bad))
for k,v in bad[:20]:
    print('  edge',k,'faces',[(v2[0].index,v2[1],tuple(round(x,2) for x in v2[2])) for v2 in v])
# find face materials on those
# zero area UV counts per material maybe UI
# islands centers for 56 etc
print('ISLANDS',len(groups),'VERTMAX',max(len(v) for v in groups.values()))
bm.free()
