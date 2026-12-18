import bpy,numpy as np
# v1core
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/v1core.blend')
# find the remeshed core object: the visible mesh other than original
cands=[o for o in bpy.data.objects if o.type=='MESH' and o.name!='Black Dragon']
print('V1CORE cands',[(o.name,len(o.data.vertices)) for o in cands])
ob=max(cands,key=lambda o:len(o.data.vertices))
co=np.array([tuple(v.co) for v in ob.data.vertices])
print('V1CORE ob',ob.name,'bbox',co.min(0),co.max(0))
for y in np.arange(-6.6,-4.9,.2):
    sel=co[(co[:,1]>=y)&(co[:,1]<y+.2)]
    if len(sel)==0: print('y',round(y,2),'none'); continue
    # since core is unified, at y in head/neck includes maybe both neck and lower jaw; limit maybe x<2,z>5
    print('y',round(y,2),'n',len(sel),'x',round(sel[:,0].min(),2),round(sel[:,0].max(),2),'z',round(sel[:,2].min(),2),round(sel[:,2].max(),2))
# v2 body head/neck slices
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/proto_v2c.blend')
ob2=bpy.data.objects['DragonBody_v2c']; co2=np.array([tuple(v.co) for v in ob2.data.vertices])
print('V2 body bbox',co2.min(0),co2.max(0))
for y in np.arange(-6.2,-4.4,.2):
    sel=co2[(co2[:,1]>=y)&(co2[:,1]<y+.2)]
    if len(sel)==0: print('y',round(y,2),'none'); continue
    print('V2y',round(y,2),'n',len(sel),'x',round(sel[:,0].min(),2),round(sel[:,0].max(),2),'z',round(sel[:,2].min(),2),round(sel[:,2].max(),2))
