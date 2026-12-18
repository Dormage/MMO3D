import sys, bpy, bmesh, collections
from mathutils.bvhtree import BVHTree
from mathutils import Vector
sys.path.insert(0, "/home/dormage/.dsh/skills/blender-asset-qa/scripts")
import qa_check as qa

names = ["SM_Cave","SM_Glyphs","SM_Ground","SM_Portal","SM_PortalProps","SM_PortalSurface","SM_Props","SM_Rocks"]
# ---- degenerate faces and zero-area UVs on the base meshes ----
for name in names:
    ob = bpy.data.objects[name]; me = ob.data
    mats = [m.name if m else "?" for m in me.materials]
    deg = []; uvzero = []
    uvl = me.uv_layers.active
    for p in me.polygons:
        area = p.area
        if area < 1e-10:
            c = ob.matrix_world @ p.center
            deg.append((mats[p.material_index] if mats else "?", tuple(round(x,3) for x in c)))
        if uvl is not None:
            pts = [uvl.data[li].uv for li in p.loop_indices]
            a2 = 0.0
            for i in range(len(pts)):
                x1,y1 = pts[i]; x2,y2 = pts[(i+1)%len(pts)]
                a2 += x1*y2 - x2*y1
            if abs(a2)*0.5 < 1e-10:
                c = ob.matrix_world @ p.center
                uvzero.append((mats[p.material_index] if mats else "?", tuple(round(x,3) for x in c), round(area,6)))
    print("DEGEN", name, len(deg), deg[:6])
    print("UVZERO", name, len(uvzero), uvzero[:6])

# ---- coplanar z-fighting pairs per object (same eps as QA) ----
EPS = 0.005
for name in names:
    ob = bpy.data.objects[name]
    bm = qa._mesh_world(ob, True)
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    isl = qa._islands(bm)
    bm_t = bm.copy(); bmesh.ops.triangulate(bm_t, faces=bm_t.faces[:]); bm_t.verts.ensure_lookup_table(); bm_t.faces.ensure_lookup_table()
    verts = [v.co.copy() for v in bm.verts]
    tris=[]; meta=[]
    for f in bm_t.faces:
        idxs=tuple(v.index for v in f.verts)
        tris.append(idxs); meta.append((f.normal.copy(), f.material_index, isl[idxs[0]]))
    mats = [m.name if m else "?" for m in ob.data.materials]
    bvh = BVHTree.FromPolygons(verts, tris, epsilon=0.0)
    sets=[set(t) for t in tris]
    pairs=set()
    for ti,t in enumerate(tris):
        a,b,c=(verts[i] for i in t); n=meta[ti][0]
        if n.length < .5: continue
        cen=(a+b+c)/3
        for p in (cen,cen.lerp(a,.6),cen.lerp(b,.6),cen.lerp(c,.6)):
            for _,_,tj,_ in bvh.find_nearest_range(p, EPS):
                if tj is None or tj==ti: continue
                if sets[ti] & sets[tj]: continue
                n2=meta[tj][0]; d=n.dot(n2)
                if abs(d)<.999: continue
                a2,b2,c2=(verts[i] for i in tris[tj]); q=p-n2*n2.dot(p-a2)
                if qa._point_in_tri(q,a2,b2,c2,n2):
                    pairs.add((min(ti,tj),max(ti,tj)))
    agg=collections.Counter()
    for i,j in pairs:
        mi=meta[i][1]; mj=meta[j][1]
        ci=(verts[tris[i][0]]+verts[tris[i][1]]+verts[tris[i][2]])/3
        cj=(verts[tris[j][0]]+verts[tris[j][1]]+verts[tris[j][2]])/3
        mid=(ci+cj)/2
        agg[(mats[mi] if mi<len(mats) else mi, mats[mj] if mj<len(mats) else mj)] += 1
        if agg[(mats[mi] if mi<len(mats) else mi, mats[mj] if mj<len(mats) else mj)] <= 3:
            print("ZPAIR", name, "mats", mats[mi] if mi<len(mats) else mi, "|", mats[mj] if mj<len(mats) else mj,
                  "center", tuple(round(x,3) for x in mid), "n", tuple(round(x,2) for x in meta[i][0]),
                  "isl", meta[i][2], meta[j][2])
    print("ZFPAIRCOUNT", name, len(pairs), dict(agg))
