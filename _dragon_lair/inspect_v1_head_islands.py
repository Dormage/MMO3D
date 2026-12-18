import bpy,bmesh
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/BlackDragon.blend')
ob=bpy.data.objects['Black Dragon']; me=ob.data
bm=bmesh.new(); bm.from_mesh(me); seen=set(); rows=[]
for f in bm.faces:
    if f.index in seen: continue
    stack=[f]; seen.add(f.index); faces=[]
    while stack:
        g=stack.pop(); faces.append(g)
        for e in g.edges:
            for h in e.link_faces:
                if h.index not in seen: seen.add(h.index); stack.append(h)
    mats=set(me.materials[ff.material_index].name for ff in faces)
    xs=[v.co.x for ff in faces for v in ff.verts]; ys=[v.co.y for ff in faces for v in ff.verts]; zs=[v.co.z for ff in faces for v in ff.verts]
    if min(ys)<-5.0 or (min(ys)<-4.0 and max(zs)>8.5):
        rows.append((min(ys),len(faces),min(xs),max(xs),min(ys),max(ys),min(zs),max(zs),','.join(sorted(mats))))
rows.sort()
for r in rows:
    print('HEADISLAND ymin=%.2f faces=%d x[%.2f,%.2f] y[%.2f,%.2f] z[%.2f,%.2f] mats=%s'%r)
