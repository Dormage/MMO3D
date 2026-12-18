import bpy,bmesh
from collections import defaultdict
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/BlackDragon.blend')
ob=bpy.data.objects['Black Dragon']; me=ob.data
bm=bmesh.new(); bm.from_mesh(me)
# islands via faces
seen=set(); islands=[]
for f in bm.faces:
    if f.index in seen: continue
    stack=[f]; seen.add(f.index); faces=[]
    while stack:
        g=stack.pop(); faces.append(g)
        for e in g.edges:
            for h in e.link_faces:
                if h.index not in seen:
                    seen.add(h.index); stack.append(h)
    islands.append(faces)
print('islands',len(islands))
rows=[]
for faces in islands:
    mats=set(me.materials[f.material_index].name for f in faces)
    # bbox
    xs=[v.co.x for f in faces for v in f.verts]; ys=[v.co.y for f in faces for v in f.verts]; zs=[v.co.z for f in faces for v in f.verts]
    rows.append((len(faces),min(xs),max(xs),min(ys),max(ys),min(zs),max(zs),','.join(sorted(mats))))
rows.sort(reverse=True)
for r in rows[:80]:
    print('ISLAND faces=%d x[%.2f,%.2f] y[%.2f,%.2f] z[%.2f,%.2f] mats=%s'%r)
