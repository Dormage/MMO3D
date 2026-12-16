"""Bake local-space actions for the three articulated Sobioor rigs."""
from math import sin, tau, pi, radians
import bpy


def animate(rig):
    scene = bpy.context.scene
    scene.render.fps = 30
    rig.animation_data_create()
    lengths = {'Idle':96, 'Walk':48, 'Run':30, 'Hit':12, 'Death':54,
               'Attack':{'Vorrakh':72, 'Siltmaw':45, 'Khepra':60}[rig.name]}
    if rig.name == 'Vorrakh':
        lengths['Nova'] = 84

    def pose(key, pitch=0, yaw=0, roll=0, up=0, forward=0):
        b = rig.pose.bones[key]
        b.rotation_mode = 'XYZ'
        b.rotation_euler = tuple(map(radians,(pitch,yaw,roll)))
        b.location = (0,up,forward)
        for field in ('rotation_euler','location'):
            b.keyframe_insert(field,frame=frame)

    def smooth(a,b):
        u = max(0,min(1,(t-a)/(b-a)))
        return u*u*(3-2*u)

    for name,length in lengths.items():
        act = bpy.data.actions.new(name)
        rig.animation_data.action = act
        for frame in range(length+1):
            t = frame/length
            w = tau*t
            gait = {'Walk':1,'Run':1.5}.get(name,0)
            hit = sin(pi*t) if name=='Hit' else 0
            death = smooth(.08,1) if name=='Death' else 0
            cast = name in ('Attack','Nova')
            # All three contact poses land at 60% of the clip.
            draw = smooth(0,.35)*(1-smooth(.36,.6)) if cast else 0
            snap = smooth(.36,.6)*(1-smooth(.62,1)) if cast else 0
            if rig.name=='Siltmaw':
                dive = smooth(.02,.31)*(1-smooth(.33,.56)) if cast else 0
                pose('Burrow',up=-1.87*dive+.18*snap-1.9*death,forward=.81*snap-.18*hit)
                for j in range(12):
                    wave = sin(w-.71*j)
                    pose('Ring'+str(j),(.8+gait)*wave, (1.3+4*gait)*wave,3*hit*wave)
                pose('Skull',18*draw-19*snap-10*hit)
                pose('Jaw',6+4*sin(w)+31*draw-6*snap)
                for s in [-1,1]:
                    pose('Pincer'+str(s),0,s*(29*draw-16*snap+3*sin(w)))
            elif rig.name=='Khepra':
                pose('Hover',8*gait+51*death,4*sin(w),up=.082*sin(w)-.97*death,forward=.19*snap-.12*hit)
                pose('Chest',-15*draw+18*snap-11*hit,6*sin(w))
                pose('Skull',-7*snap-12*draw+25*death,5*sin(w-.4))
                pose('Tabard',-7-10*gait+6*sin(w))
                for s in [-1,1]:
                    side = str(s)
                    pose('Arm'+side,-19*draw-24*snap,s*(-35*snap+18*draw),s*(7*sin(w)+29*draw-32*death))
                    pose('Forearm'+side,-30*draw+14*snap,s*(-17*snap),s*7*sin(w))
                    pose('Claws'+side,16*draw-20*snap,s*12*sin(w))
                    pose('Sash'+side,-14*gait+13*sin(w+s),0,s*(8*sin(w)+19*draw))
                    pose('Linen'+side,12*sin(w)-19*gait,0,s*13*draw)
            else:
                nova = name=='Nova'
                pose('Burrow',up=-8.8*death+.07*sin(w)+.28*draw)
                for j in range(6):
                    pose('Coil'+str(j),.52*sin(w-j*.5)-1.9*draw+(-1 if nova else 3)*snap,
                         (1+gait)*sin(w-.45*j),hit*1.6)
                pose('Cranium',-9*draw+8*snap-7*hit,4*sin(w))
                pose('Solar vortex',0,360*t*(2 if cast else 1))
                gape = 2*sin(w)+13*draw+6*snap
                pose('Maxilla',-gape)
                pose('Mandible',gape)
                for s,side in [(-1,'L'),(1,'R')]:
                    pose('Sickle.'+side,0,s*9*snap,s*(14*draw-8*snap+3*sin(w)))
                    pose('Pennant.'+side,11*sin(w+s)-23*snap,0,9*sin(w))
        track = rig.animation_data.nla_tracks.new()
        track.name = name
        track.strips.new(name,0,act)
        track.mute = name!='Idle'
        act.use_fake_user = True
        rig.animation_data.action = None
    scene.frame_start,scene.frame_end = 0,96
    scene.frame_set(0)
