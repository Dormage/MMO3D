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
        lengths = {'Idle':120, 'Walk':60, 'Run':38, 'Hit':16, 'Death':72,
                   'Attack':66, 'Nova':80}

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
            # Siltmaw and Khepra contact at 60%. The wyrm has its own clocks.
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
                # Drive the two takes from their authored contact frames. The
                # game can shorten anticipation without speeding up recovery.
                u = frame/(60 if nova else 46)
                r = (frame-(60 if nova else 46))/20
                def ease(x):
                    x = max(0,min(1,x))
                    return x*x*(3-2*x)
                def cue(begin,end):
                    return ease((u-begin)/(end-begin)) if cast else 0
                def pulse(delay):
                    hold = cue(.03+delay,.51+delay)*(1-cue(.63+delay,.91+delay))
                    drive = cue((.74 if nova else .59)+delay,(.94 if nova else .81)+delay)
                    return hold,drive*(1-ease((r-.01-delay)/.81))
                draw,snap = pulse(.05)
                recoil = sin(tau*max(0,r))*(1-ease(r)) if cast else 0
                beat = (2 if gait else 1)*w
                alive = 1-death
                pain = (smooth(0,.27)*(1-smooth(.29,1))) if name=='Hit' else 0
                rear = smooth(0,.24)*(1-smooth(.28,.59)) if name=='Death' else 0
                sink = smooth(.32,.99) if name=='Death' else 0
                pose('Burrow',up=-9.5*sink)
                for j in range(6):
                    hold,drive = pulse(j*.017)
                    wave = w-.89*j
                    lean = (-2.65 if nova else -1.65)*hold+(3.8 if nova else 2.45)*drive
                    pose('Coil'+str(j),lean+.64*recoil+.78*sin(beat-.71*j)*alive-2*rear+3.1*death,
                         (1+gait)*sin(w-.47*j)*alive+hold*(2 if nova else -1.7)+pain*1.7,
                         (1+1.7*gait)*sin(wave)*alive+hold*3.1*sin(j*.81)+2.1*death,
                         up=.018*sin(beat-.48*j)*alive+.048*hold-.036*drive)
                pose('Cranium',-11*draw+(18 if nova else 4)*snap-11*recoil-9*pain-23*rear+27*death,
                     4*sin(w)*alive-6*pain-6*draw+8*death,3*sin(w-.9)+5*draw-8*recoil,
                     forward=.23*snap-.18*pain)
                # Integer turns close each loop exactly. Accelerate before ejection.
                pose('Solar vortex',0,360*(t+cue(.31,.91)+cue(.65,1.08)))
                gape = 1.8*sin(beat)+14*draw+6*cue(.58,.75)*(1-ease(r))-.7*snap+8*rear-3*pain
                pose('Maxilla',-.56*gape)
                pose('Mandible',gape+2.6*recoil)
                pose('Diadem',-7*draw+9*recoil,up=.034*sin(beat)+.12*draw)
                pose('Nuchal shield',-6*draw+6*snap)
                for s,side in [(1,'L'),(-1,'R')]:
                    flare = (22 if nova else 12)*draw-10*snap+3*sin(w+.36*s)
                    pose('Sickle.'+side,3*recoil,s*(14*snap-8*draw),s*(flare-31*death-4*pain))
                    pose('Clasp.'+side,-8*sin(beat+.4*s)-13*recoil,0,-s*.54*flare)
                    for j,part in enumerate(('Pennant.','PennantMid.','PennantTip.')):
                        hold,drive = pulse(.04+.092*j)
                        lag = w+.7*s-.97*j
                        pose(part+side,(9+3*j)*sin(2*lag)-8*gait+10*hold-19*drive,
                             8*sin(lag),s*(7*sin(lag)-11*hold+9*drive))
        track = rig.animation_data.nla_tracks.new()
        track.name = name
        track.strips.new(name,0,act)
        track.mute = name!='Idle'
        act.use_fake_user = True
        rig.animation_data.action = None
    scene.frame_start,scene.frame_end = 0,lengths['Idle']
    scene.frame_set(0)
