import bpy, numpy as np
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/BlackDragon.blend')
ob=bpy.data.objects['Black Dragon']; me=ob.data
coords=np.array([tuple(v.co) for v in me.vertices])
print('V1 bbox',coords.min(axis=0),coords.max(axis=0))
# per-material triangle centroids / vertices
for mi,mat in enumerate(me.materials):
    polys=[p for p in me.polygons if p.material_index==mi]
    vs=set()
    for p in polys: vs.update(p.vertices)
    if not vs: continue
    c=coords[list(vs)]
    print('MAT',mat.name,'verts',len(vs),'bbox',np.round(c.min(axis=0),2),np.round(c.max(axis=0),2))
# cross-sections based on Obsidian scales + Belly plate (exclude wings/spikes)
vs=set()
for p in me.polygons:
    if me.materials[p.material_index].name in ('Obsidian scales','Belly plate','Deep obsidian'):
        vs.update(p.vertices)
c=coords[list(vs)]
print('BODY bbox',np.round(c.min(axis=0),2),np.round(c.max(axis=0),2))
for y in np.arange(-10,18,1.0):
    sel=c[(c[:,1]>=y)&(c[:,1]<y+1.0)]
    if len(sel)==0: 
        print(f'y={y:5.1f} none'); continue
    # restrict to axial x<3.2 to exclude wing arms
    sel2=sel[np.abs(sel[:,0])<3.2]
    if len(sel2)==0: continue
    print(f'y={y:5.1f} n={len(sel2):4d} x [{sel2[:,0].min():.2f},{sel2[:,0].max():.2f}] z [{sel2[:,2].min():.2f},{sel2[:,2].max():.2f}]')
