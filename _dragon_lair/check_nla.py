import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
arm=bpy.data.objects['Black Dragon v2 Rig']; ad=arm.animation_data
for t in ad.nla_tracks:
    print('TRACK',t.name,'mute',t.mute,'solo',getattr(t,'is_solo',None))
    for s in t.strips:
        print(' STRIP',s.name,'action',s.action.name if s.action else None,'blend',s.blend_type,'extrap',s.extrapolation,'influence',s.influence,'scale',s.scale,'repeat',s.repeat,'frame',s.frame_start,s.frame_end,'action_frame',s.action_frame_start,s.action_frame_end,'mute',s.mute)
print('ACTIVE',ad.action.name if ad.action else None,'use_tweak',getattr(ad,'use_tweak_mode',None),'influence',getattr(ad,'action_influence',None),'blend',getattr(ad,'action_blend_type',None),'extrap',getattr(ad,'action_extrapolation',None))
print('TRACKS_COUNT',len(ad.nla_tracks))
