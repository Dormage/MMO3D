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
                # The wyrm's six coils lead the head. Anticipation and contact
                # are sampled by the client, the last 20 frames are recovery.
                nova = name=='Nova'
                contact = 60 if nova else 46
                u = frame/contact
                r = max(0,(frame-contact)/20) if cast else 0
                def ease(x):
                    x = max(0,min(1,x))
                    return x*x*(3-2*x)
                def cue(begin,end):
                    return ease((u-begin)/(end-begin)) if cast else 0
                def move(lag):
                    # Draw back, then send the bend up the spine. The two
                    # strikes peak at different times to allow for spit travel.
                    if nova:
                        lift = cue(.25+lag,.55+lag)*(1-cue(.72+lag,.90+lag))
                        drive = cue(.72+lag,.91+lag)
                    else:
                        lift = cue(.01+lag,.43+lag)*(1-cue(.52+lag,.75+lag))
                        drive = cue(.5+lag,.74+lag)
                    return lift,drive*(1-ease((r-lag)/.85))
                draw,snap = move(.08)
                recoil = sin(tau*r)*(1-ease(r))
                beat = (2 if gait else 1)*w
                alive = 1-death
                pain = (smooth(0,.27)*(1-smooth(.29,1))) if name=='Hit' else 0
                rear = smooth(0,.24)*(1-smooth(.28,.59)) if name=='Death' else 0
                sink = smooth(.32,.99) if name=='Death' else 0
                dive = cue(0,.24)*(1-cue(.25,.52)) if nova else 0
                # The basalt around the burrow stays planted. Retract the
                # lowest ring through it and telescope the rest on emergence.
                pose('Burrow',up=-9.5*sink)
                for j in range(6):
                    hold,drive = move(j*.014)
                    wave = w-.89*j
                    lean = (-3.75 if nova else -2.8)*hold+(6.2 if nova else 5.1)*drive
                    # Counter-rotate the last two vertebrae back at the victim.
                    arc = (8.4 if j<3 else -7.3) * (dive if nova else hold)
                    swing = sin(w-.47*j)*(1.12+gait*2.7)*alive
                    pose('Coil'+str(j),lean+1.31*recoil+.9*sin(beat-.71*j)*alive-2*rear+3.1*death+2*dive,
                         swing+arc+pain*1.7-(1.4*drive if not nova else 0),
                         (1+2.35*gait)*sin(wave)*alive+hold*(4.4 if nova else -4.7)+2.1*death,
                         up=.018*sin(beat-.48*j)*alive+(.185 if nova else .062)*hold-.083*drive-
                            (2.12*dive if j==0 else .19*dive))
                bite = cue(.79,.94)*(1-ease(r))
                pose('Cranium',-(16 if nova else 8)*draw+(31 if nova else 14)*snap-14*recoil-9*pain-23*rear+27*death+16*dive,
                     4*sin(w)*alive-6*pain-13*draw+7*snap+8*death,3*sin(w-.9)+(12 if nova else -19)*draw-11*recoil,
                     forward=.31*snap-.18*pain)
                pose('Solar vortex',0,360*(t+cue(.22,.86)+cue(.56,1.)+cue(.72,1.)))
                gape = 1.8*sin(beat)+23*draw+23*snap-26*bite+8*rear-3*pain
                pose('Maxilla',-.62*gape)
                pose('Mandible',gape+5*recoil)
                pose('Diadem',-13*draw+14*recoil,up=.034*sin(beat)+.19*draw)
                pose('Nuchal shield',-13*draw+12*snap)
                for s,side in [(1,'L'),(-1,'R')]:
                    flare = (37 if nova else 23)*draw-19*bite+3*sin(w+.36*s)-18*dive
                    pose('Sickle.'+side,7*recoil,s*(22*snap-13*draw),s*(flare-31*death-4*pain))
                    pose('Clasp.'+side,-8*sin(beat+.4*s)-20*recoil,0,-s*.54*flare)
                    for j,part in enumerate(('Pennant.','PennantMid.','PennantTip.')):
                        hold,drive = move(.033+.045*j)
                        lag = w+.7*s-.97*j
                        pose(part+side,(9+3*j)*sin(2*lag)-8*gait+15*hold-26*drive+10*recoil,
                             8*sin(lag),s*(7*sin(lag)-16*hold+15*drive))
        track = rig.animation_data.nla_tracks.new()
        track.name = name
        track.strips.new(name,0,act)
        track.mute = name!='Idle'
        act.use_fake_user = True
        rig.animation_data.action = None
    scene.frame_start,scene.frame_end = 0,lengths['Idle']
    scene.frame_set(0)
