import sys, bpy, bmesh, collections
from mathutils.bvhtree import BVHTree
sys.path.insert(0, "/home/dormage/.dsh/skills/blender-asset-qa/scripts")
import qa_check as qa
names=["SM_Cave","SM_Glyphs","SM_Ground","SM_Portal","SM_PortalProps","SM_PortalSurface","SM_Props","SM_Rocks"]
EPS=0.005
verts=[]; tris=[]; meta=[]
for oi,name in enumerate(names):
    ob=bpy.data.objects[name]
    bm=qa._mesh_world(ob, True); bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    isl=qa._islands(bm); base=len(verts)
    verts.extend(v.co.copy() for v in bm.verts)
    bm_t=bm.copy(); bmesh.ops.triangulate(bm_t, faces=bm_t.faces[:]); bm_t.verts.ensure_lookup_table(); bm_t.faces.ensure_lookup_table()
    mats=[m.name if m else '?' for m in ob.data.materials]
    for f in bm_t.faces:
        ix=tuple(base+v.index for v in f.verts); tris.append(ix)
        meta.append((f.normal.copy(), mats[f.material_index] if f.material_index<len(mats) else '?', oi, isl[f.verts[0].index]))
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
for i,j in pairs:
    if meta[i][2]==meta[j][2]: continue
    ci=(verts[tris[i][0]]+verts[tris[i][1]]+verts[tris[i][2]])/3
    cj=(verts[tris[j][0]]+verts[tris[j][1]]+verts[tris[j][2]])/3
    mid=(ci+cj)/2
    print("CROSS",names[meta[i][2]],meta[i][1],"|",names[meta[j][2]],meta[j][1],"center",tuple(round(x,3) for x in mid),"n",tuple(round(x,2) for x in meta[i][0]),"isl",meta[i][3],meta[j][3])
print("TOTAL_CROSS",sum(1 for i,j in pairs if meta[i][2]!=meta[j][2]))
