import bpy, bmesh, sys
from collections import defaultdict
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,'/home/dormage/.dsh/skills/blender-asset-qa/scripts')
import qa_check as qa
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
ob=bpy.data.objects['Black Dragon v2']
bm=qa._mesh_world(ob, True)
isl=qa._islands(bm); K=max(isl)+1
bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
# material names per face after triangulation? capture original polygons? Use face material_index in bm_t.
bm_t=bm.copy(); bmesh.ops.triangulate(bm_t, faces=bm_t.faces[:]); bm_t.faces.ensure_lookup_table(); bm_t.verts.ensure_lookup_table()
verts=[v.co.copy() for v in bm_t.verts]
tris=[]; meta=[]
for f in bm_t.faces:
    tris.append(tuple(v.index for v in f.verts)); meta.append((f.material_index, f.normal.copy(), f.index))
bvh=BVHTree.FromPolygons(verts, tris, epsilon=0.0)
tsets=[set(t) for t in tris]
def pintri(p,a,b,c,n):
    for u,v in ((a,b),(b,c),(c,a)):
        if (v-u).cross(p-u).dot(n) < -1e-9: return False
    return True
pairs=set(); details=[]
for ti,t in enumerate(tris):
    a,b,c=(verts[i] for i in t); n=meta[ti][1]
    if n.length<0.5: continue
    cen=(a+b+c)/3
    for p in (cen,cen.lerp(a,.6),cen.lerp(b,.6),cen.lerp(c,.6)):
        for _,_,tj,_ in bvh.find_nearest_range(p, 0.001):
            if tj is None or tj==ti: continue
            if tsets[ti]&tsets[tj]: continue
            n2=meta[tj][1]; d=n.dot(n2)
            if abs(d)<0.999: continue
            a2,b2,c2=(verts[i] for i in tris[tj]); q=p-n2*n2.dot(p-a2)
            if pintri(q,a2,b2,c2,n2):
                key=(min(ti,tj),max(ti,tj)); 
                if key not in pairs:
                    pairs.add(key)
                    details.append((key,n.dot(n2),cen.copy(),meta[ti][0],meta[tj][0],ti,tj))
print('ZF_PAIRS',len(details))
for key,doth,cen,m1,m2,ti,tj in details:
    mats=[ob.data.materials[mm].name if mm<len(ob.data.materials) else '?' for mm in (m1,m2)]
    print('ZF',key,'dot',round(doth,3),'cen',tuple(round(x,2) for x in cen),'mats',mats,'tri_centers',tuple(round(x,2) for x in sum([verts[i] for i in tris[ti]],Vector())/3),tuple(round(x,2) for x in sum([verts[i] for i in tris[tj]],Vector())/3))
# duplicate faces by rounded vertex coords (same set)
groups=defaultdict(list)
for ti,t in enumerate(tris):
    key=tuple(sorted(t))
    groups[key].append(ti)
dups=[(k,v) for k,v in groups.items() if len(v)>1]
print('EXACT_DUP_TRIS',len(dups))
for k,v in dups[:10]:
    print('DUP',v,[ob.data.materials[meta[i][0]].name for i in v],tuple(round(x,2) for x in sum([verts[j] for j in tris[v[0]]],Vector())/3))
