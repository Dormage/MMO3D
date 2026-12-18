import sys, bpy, bmesh, collections
from mathutils.bvhtree import BVHTree
from mathutils import Vector
sys.path.insert(0, "/home/dormage/.dsh/skills/blender-asset-qa/scripts")
import qa_check as qa
ob = bpy.data.objects["SM_Rocks"]
EPS=0.005
bm=qa._mesh_world(ob, True); bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
isl=qa._islands(bm)
groups=collections.defaultdict(list)
for i,g in enumerate(isl): groups[g].append(i)
bm_t=bm.copy(); bmesh.ops.triangulate(bm_t, faces=bm_t.faces[:]); bm_t.verts.ensure_lookup_table(); bm_t.faces.ensure_lookup_table()
verts=[v.co.copy() for v in bm.verts]; tris=[]; meta=[]
for f in bm_t.faces:
    ix=tuple(v.index for v in f.verts); tris.append(ix); meta.append((f.normal.copy(),f.material_index,isl[ix[0]]))
mats=[m.name if m else '?' for m in ob.data.materials]
bvh=BVHTree.FromPolygons(verts,tris,epsilon=0.0); sets=[set(t) for t in tris]
pairs=set()
for ti,t in enumerate(tris):
    a,b,c=(verts[i] for i in t); n=meta[ti][0]
    if n.length<.5: continue
    cen=(a+b+c)/3
    for p in (cen,cen.lerp(a,.6),cen.lerp(b,.6),cen.lerp(c,.6)):
        for _,_,tj,_ in bvh.find_nearest_range(p,EPS):
            if tj is None or tj==ti: continue
            if sets[ti]&sets[tj]: continue
            n2=meta[tj][0]; d=n.dot(n2)
            if abs(d)<.999: continue
            a2,b2,c2=(verts[i] for i in tris[tj]); q=p-n2*n2.dot(p-a2)
            if qa._point_in_tri(q,a2,b2,c2,n2): pairs.add((min(ti,tj),max(ti,tj)))
print('PAIRS',len(pairs))
for i,j in pairs:
    for tag,ti in (('A',i),('B',j)):
        g=meta[ti][2]; vs=[verts[k] for k in groups[g]]
        lo=Vector((min(v.x for v in vs),min(v.y for v in vs),min(v.z for v in vs)))
        hi=Vector((max(v.x for v in vs),max(v.y for v in vs),max(v.z for v in vs)))
        print('PAIR',i,j,tag,'mat',mats[meta[ti][1]],'island',g,'nverts',len(vs),'bbox',tuple(round(x,3) for x in lo),tuple(round(x,3) for x in hi),'normal',tuple(round(x,2) for x in meta[ti][0]),'tri',[tuple(round(x,3) for x in verts[k]) for k in tris[ti]])
