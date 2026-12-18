import bpy, json
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/BlackDragon.blend')
sc=bpy.context.scene; rig=bpy.data.objects['Black Dragon Rig']; obj=bpy.data.objects['Black Dragon']
print('@@ file scene', sc.name, 'frame', sc.frame_current)
print('@@ nla', [(t.name,t.mute) for t in rig.animation_data.nla_tracks])
print('@@ active action', rig.animation_data.action.name if rig.animation_data.action else None)
for mode in ['as_saved','nla_off_idle']:
    if mode=='nla_off_idle':
        rig.animation_data.use_nla=False
        for t in rig.animation_data.nla_tracks: t.mute=True
        a=bpy.data.actions['Idle']; rig.animation_data.action=a
        try: rig.animation_data.action_slot=a.slots[0]
        except Exception as e: print('slot err', e)
    for f in [0,30,60]:
        sc.frame_set(f)
        dg=bpy.context.evaluated_depsgraph_get(); dg.update()
        me=obj.evaluated_get(dg).to_mesh()
        zs=[v.co.z for v in me.vertices]
        ys=[v.co.y for v in me.vertices]
        print('@@', mode, 'frame', f, 'minz', round(min(zs),3), 'maxz', round(max(zs),3), 'miny', round(min(ys),2), 'maxy', round(max(ys),2))
        obj.evaluated_get(dg).to_mesh_clear()
        if f==30:
            for b in ['Body','UpperFront.L','LowerFront.L','FootFront.L','UpperHind.L','FootHind.L','Wing.L','Wing.R','Head','Jaw']:
                pb=rig.pose.bones[b]
                print('   ',b,'rot',[round(x,1) for x in pb.rotation_euler],'loc',[round(x,2) for x in pb.location])
        if mode=='nla_off_idle' and f==0: pass
