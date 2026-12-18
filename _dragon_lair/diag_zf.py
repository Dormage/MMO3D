import sys, bpy, bmesh, collections
from mathutils.bvhtree import BVHTree
sys.path.insert(0, "/home/dormage/.dsh/skills/blender-asset-qa/scripts")
import qa_check as qa

ob = bpy.data.objects["Black Dragon"]
EPS = 0.001
bm = qa._mesh_world(ob, True)
bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
isl = qa._islands(bm)
# original vertex group info (armature modifier keeps vertex order)
vgroups = []
for v in ob.data.vertices:
    gs = [(g.group, g.weight) for g in v.groups if g.weight > 1e-4]
    vgroups.append(sorted(gs, key=lambda x: -x[1]))
names = [g.name for g in ob.vertex_groups]

bm_t = bm.copy()
bmesh.ops.triangulate(bm_t, faces=bm_t.faces[:])
bm_t.verts.ensure_lookup_table(); bm_t.faces.ensure_lookup_table()
verts = [v.co.copy() for v in bm.verts]
tris = []
meta = []
for f in bm_t.faces:
    idxs = tuple(v.index for v in f.verts)
    tris.append(idxs)
    meta.append((f.normal.copy(), f.material_index, isl[idxs[0]], idxs))

def bonemap(idxs):
    out = collections.Counter()
    for i in idxs:
        for gi, w in vgroups[i]:
            out[names[gi]] += w
    return out.most_common(3)

mats = [m.name if m else "?" for m in ob.data.materials]
bvh = BVHTree.FromPolygons(verts, tris, epsilon=0.0)
tri_sets = [set(t) for t in tris]
pairs = set()
for ti, t in enumerate(tris):
    a, b, c = (verts[i] for i in t)
    n = meta[ti][0]
    if n.length < 0.5: continue
    cen = (a + b + c) / 3
    for p in (cen, cen.lerp(a, .6), cen.lerp(b, .6), cen.lerp(c, .6)):
        for _, _, tj, _ in bvh.find_nearest_range(p, EPS):
            if tj is None or tj == ti: continue
            if tri_sets[ti] & tri_sets[tj]: continue
            n2 = meta[tj][0]
            d = n.dot(n2)
            if abs(d) < 0.999: continue
            a2, b2, c2 = (verts[i] for i in tris[tj])
            q = p - n2 * n2.dot(p - a2)
            if qa._point_in_tri(q, a2, b2, c2, n2):
                pairs.add((min(ti,tj), max(ti,tj)))

print("ZFPAIRCOUNT", len(pairs))
agg = collections.Counter()
for i, j in pairs:
    mi, mj = meta[i][1], meta[j][1]
    ci = (verts[tris[i][0]] + verts[tris[i][1]] + verts[tris[i][2]]) / 3
    cj = (verts[tris[j][0]] + verts[tris[j][1]] + verts[tris[j][2]]) / 3
    mid = (ci + cj) / 2
    bi = bonemap(meta[i][3])
    bj = bonemap(meta[j][3])
    agg[(mats[mi], mats[mj], bi[0][0] if bi else "?", bj[0][0] if bj else "?")] += 1
    print("PAIR", i, j, "mats", mats[mi], "|", mats[mj],
          "center", tuple(round(x,3) for x in mid),
          "n", tuple(round(x,2) for x in meta[i][0]),
          "area_i", round((verts[tris[i][1]]-verts[tris[i][0]]).cross(verts[tris[i][2]]-verts[tris[i][0]]).length/2,5),
          "area_j", round((verts[tris[j][1]]-verts[tris[j][0]]).cross(verts[tris[j][2]]-verts[tris[j][0]]).length/2,5),
          "bones", bi, "|", bj,
          "islands", meta[i][2], meta[j][2])
print("AGG")
for k, v in agg.most_common():
    print(v, k)
