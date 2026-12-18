import bpy, math
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/home/dormage/code/MMO3D2/_dragon_lair/vinish/shadow-dragon.glb')
obj=bpy.data.objects['Shadow_Dragon_Body']; me=obj.data; uv=me.uv_layers.active.data
for mi,mat in enumerate(me.materials):
    faces=[p for p in me.polygons if p.material_index==mi]
    if not faces: continue
    uvs=[]
    area3=0; area2=0
    for p in faces:
        area3+=p.area
        cu=[]; cv=[]
        for li in p.loop_indices:
            u,v=uv[li].uv; uvs.append((u,v)); cu.append(u); cv.append(v)
        # polygon area in UV
        a=0
        for i in range(len(cu)):
            j=(i+1)%len(cu); a+=cu[i]*cv[j]-cu[j]*cv[i]
        area2+=abs(a)*0.5
    umin=min(u for u,v in uvs); umax=max(u for u,v in uvs); vmin=min(v for u,v in uvs); vmax=max(v for u,v in uvs)
    print('MAT',mat.name if mat else None,'faces',len(faces),'uv',tuple(round(x,3) for x in (umin,umax,vmin,vmax)),'area3',round(area3,2),'area2',round(area2,3),'density',round(math.sqrt(area3/(area2+1e-9)),2) if area2 else None)
