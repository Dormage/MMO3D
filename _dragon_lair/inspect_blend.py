import bpy, sys, json
p = sys.argv[sys.argv.index('--')+1]
bpy.ops.wm.open_mainfile(filepath=p)
out = {}
for s in bpy.data.scenes:
    out[s.name] = {
        'objs': [(o.name,o.type) for o in s.objects][:40],
        'cams': [o.name for o in s.objects if o.type=='CAMERA'],
    }
print('@@', json.dumps({'file':p,'current':bpy.data.filepath,'scenes':out,'actions':[a.name for a in bpy.data.actions],'images':[i.name for i in bpy.data.images]}, indent=1))
