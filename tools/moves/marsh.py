from math import sin,cos,pi,tau
from .rig import ease,rush,bump,fall,step,strike
from .gait import wave,bend

def mire_harrower(m):
    R=[f'Rag{i}' for i in range(13)]
    def arm(m,d,pitch=0,yaw=0,roll=0,hand=0,claw=0):
        m.turn(f'Arm{d}',pitch,d*yaw,d*roll); m.turn(f'Hand{d}',hand)
        for i in range(4): m.turn(f'Talon{d}_{i}',pitch=claw,yaw=d*(i-1.5)*(-.3*claw if claw<0 else 0))
    def wings(m,lift=0,sweep=0,tip=0):
        for d in (1,-1): m.turn(f'Wing{d}',pitch=tip,yaw=d*sweep,roll=d*lift)
    def rags(m,a,blow=0,k=1.):
        for i,n in enumerate(R): m.turn(n,pitch=blow+7*k*sin(a-i*.9),roll=5*k*sin(a*.8+i))
    def rake(m,p,s):
        # Opens both arms wide behind his head and rakes them down across each other.
        k=ease(0,.52,p)*(1-rush(.66,1,p)); go=rush(.66,1,p); rest=ease(.3,.95,s); on=go*(1-rest)
        m.move('Root',y=.26*k-.22*on,z=-.22*k+.34*on); m.turn('Root',pitch=-15*k+22*on); m.turn('Skull',pitch=8*k-14*on,yaw=8*sin(p*13)*k); m.turn('Jaw',pitch=26*k+18*on)
        arm(m,1,-116*k-46*on,30*k-40*on,40*k,-24*k-14*on,-26*k+16*on); arm(m,-1,-126*k-40*on,30*k-46*on,40*k,-24*k-14*on,-26*k+16*on)
        wings(m,24*k-16*on,-26*k+30*on,-10*k+12*on); rags(m,p*16+s*14,-12*k+26*on)
    def dive(m,p,s):
        # Crouches, throws himself into the air, folds, and comes down claws first.
        low=bump(0,.3,p); up=ease(.2,.52,p)*(1-rush(.72,1,p,2.4)); go=rush(.72,1,p,2.4); rest=ease(.36,.95,s); on=go*(1-rest)
        m.move('Root',y=-.34*low+2.1*up-.85*on); m.turn('Root',pitch=14*low-14*up+58*bump(.66,1.02,p)*(s<=0)+16*on); m.turn('Skull',pitch=-14*low+18*up-30*bump(.7,1.02,p)-8*on); m.turn('Jaw',pitch=34*(up+on*.6))
        for d in (1,-1): arm(m,d,30*low-128*up*(1-go)-84*on,14*up-18*on,46*up*(1-go)+6*on,-20*up-16*on,-30*up+22*on)
        flap=sin(p*30)*ease(.2,.3,p)*(1-ease(.6,.72,p)); fold=bump(.7,1.,p) if s<=0 else 0
        wings(m,-22*low+34*up*(1-fold)+22*flap-10*fold+30*on*(1-rest),40*fold-16*on,20*fold); rags(m,p*24+s*10,34*go*(1-rest)+20*up); m.turn('Halo',yaw=360*ease(0,1,p))
    def walk(m,t,k=1.):
        a=tau*t
        # Hangs from slow wingbeats, dropping a little between them.
        m.move('Root',y=.13*k*sin(a-1.2),z=.04*cos(a)); m.turn('Root',pitch=11*k+3*sin(a),roll=3*sin(a*1+.6)); m.turn('Skull',pitch=-9*k-2*sin(a-.6),yaw=5*sin(a)); m.turn('Jaw',pitch=5+4*sin(a))
        wings(m,6+25*sin(a),-9*cos(a),-13*cos(a)); rags(m,a,15*k,1.2); m.turn('Halo',yaw=360*t)
        for d in (1,-1): arm(m,d,16*k+8*sin(a-.8+d*.4),0,6+5*sin(a-.5),-14-8*sin(a-1),-8+8*sin(a+d))
    def die(m,t):
        # One wing fails, he spirals down on it, lands on his knees and pitches over.
        w=ease(0,.18,t); f=1-fall(.12,.46,t,.05); b=1-fall(.54,.76,t,.04)
        m.move('Root',y=.3*bump(0,.26,t)-.7*f); m.turn('Root',yaw=140*ease(.05,.46,t),pitch=-12*w*(1-f)+24*f*(1-b)+80*b,roll=-24*w*(1-f)+6*b)
        m.turn('Skull',pitch=-26*w*(1-f)+18*f*(1-b)-8*b,roll=16*b); m.turn('Jaw',pitch=30*w*(1-b)+10*b)
        m.turn('Wing1',roll=(20+30*sin(t*46))*w*(1-f)-34*f+14*b,yaw=30*f); m.turn('Wing-1',roll=52*w*(1-f)+38*f-16*b,yaw=-44*f,pitch=20*f)
        arm(m,1,-90*w*(1-f)-10*f-60*b,20*w,26*w,-20*w,-16*w); arm(m,-1,-60*w*(1-f)-14*f-70*b,-10*w,30*w,-20*w,-16*w); rags(m,t*20,-20*f+8*b); m.ground(0,ease(.3,.46,t))
    return dict(Attack=(1.4,strike(rake),0),Charge=(1.8,strike(dive),0),Walk=(1.1,walk,1),Run=(.75,lambda m,t:walk(m,t,1.7),1),Death=(1.9,die,0))

def cinder_eye(m):
    m.adopt('Iris','Root'); W=[f'Wisp{i}' for i in range(9)]
    def look(m,pitch=0,yaw=0): m.turn('Iris',pitch,yaw)
    def wisps(m,a,k=1.,blow=0,flare=0):
        for i,n in enumerate(W): e=m.P[m.name[n]]; b=i*tau/9; m.turn(n,pitch=blow+9*k*sin(a-i*.8)-flare*cos(b+2.),roll=9*k*sin(a*.8+i)+flare*sin(b+2.))
    def embers(m,p,s):
        # Narrows on the victim, then flinches as each ember leaves.
        k=ease(0,.45,p)*(1-ease(.6,.7,p)); rest=ease(.3,.95,s); h=ease(0,.4,p)*(1-rest); kick=bump(.62,.72,p)+bump(.71,.81,p)+bump(.80,.92,p)
        m.move('Root',y=.10*k,z=-.12*k-.17*kick+.1*h); m.turn('Root',pitch=-9*k-9*kick+6*h,roll=9*sin(p*20)*k); look(m,7*k+8*kick*0-3*h,24*sin(p*8)*k*(1-ease(.4,.6,p)))
        m.turn('Orbit',roll=260*ease(0,1,p),yaw=0); wisps(m,p*18+s*12,1.4,-14*k,30*h)
    def gaze(m,p,s):
        # Rolls back, swells with heat, snaps level and drags the beam forward.
        k=ease(.02,.4,p)*(1-ease(.6,.68,p)); on=ease(.6,.68,p)*(1-ease(.4,.9,s)); sh=ease(.2,.6,p)*(1-ease(.62,.7,p))+.5*on
        sweep=ease(.68,1,p)
        m.move('Root',y=.3*k+.12*on+.012*sin(p*170+s*150)*sh,z=-.24*k-.2*on+.05*on*sweep,x=.014*sin(p*140+s*130)*sh); m.turn('Root',pitch=-26*k+(26-16*sweep)*on,roll=3*sin(p*120)*sh)
        look(m,-10*k+(10-8*sweep)*on,0); m.turn('Orbit',roll=720*rush(0,1,p,2)+240*s); wisps(m,p*26+s*24,1.2+on,20*k-46*on,60*k)
    def walk(m,t,k=1.):
        a=tau*t
        # Bobs along like a jellyfish: a push from the tendrils, then a glide. It keeps looking about.
        m.move('Root',y=.12*k*sin(a),z=.06*cos(a),x=.05*sin(a+.9)); m.turn('Root',pitch=9*k+5*sin(a-1),roll=5*sin(a+.7)); look(m,-7*k-3*sin(a-1),15*sin(a)*(1 if k<1.5 else .4)); m.turn('Orbit',roll=360*t)
        for i,n in enumerate(W): m.turn(n,pitch=26*k+22*sin(a-.9-i*.12),roll=6*sin(a+i))
    def die(m,t):
        # The light gutters, he falls like a ball, bounces, and rolls over to stare upwards.
        w=ease(0,.2,t); y=fall(.16,.42,t,.24); f=1-y; r=ease(.4,.85,t)
        m.move('Root',y=.16*bump(0,.2,t)-.72*f+(.0),z=-.5*r); m.turn('Root',pitch=16*sin(t*60)*w*(1-ease(.2,.42,t))-58*r,roll=12*sin(t*44)*w*(1-r)+20*r); look(m,-30*ease(.3,.7,t),26*sin(t*40)*w*(1-ease(.4,.7,t)))
        m.move('Orbit',y=-.35*f); m.turn('Orbit',roll=300*ease(0,.5,t)); wisps(m,t*16,1.6*(1-r),-30*f*(1-r),96*r); m.ground(0,ease(.52,.8,t))
    return dict(Attack=(1.5,strike(embers),0),Charge=(1.8,strike(gaze),0),Walk=(1.3,walk,1),Run=(.8,lambda m,t:walk(m,t,1.7),1),Death=(1.9,die,0))

def vesper_owl(m):
    def wings(m,lift=0,sweep=0,twist=0):
        for d in (1,-1): m.turn(f'Wing{d}',pitch=twist,yaw=d*sweep,roll=d*lift)
    def stoop(m,p,s):
        # Climbs on two beats, tips over and rakes through with his feet forward.
        up=ease(0,.5,p)*(1-rush(.62,1,p,2.6)); go=rush(.62,1,p,2.6); rest=ease(.3,.95,s); on=go*(1-rest); beat=sin(p*25)*ease(0,.1,p)*(1-ease(.5,.6,p)); d_=bump(.55,.92,p)
        m.move('Root',y=.75*up-.42*on+.08*beat,z=-.3*up+.42*on); m.turn('Root',pitch=-10*up+34*d_-44*on); m.turn('Head',pitch=16*up-24*d_+40*on,roll=14*sin(p*9)*up)
        wings(m,10*up+34*beat+40*d_+46*on,30*d_-24*on,-14*beat+26*on)
    def gather_(m,p,s):
        # Wraps himself in his wings, spins, and flings them open; the feathers obey, then return.
        wrap=ease(0,.26,p)*(1-ease(.4,.5,p)); spin=ease(.08,.5,p); hold=ease(.42,.52,p)*(1-rush(.88,1,p)); clap=rush(.88,1,p)*(1-ease(.35,.95,s))
        m.move('Root',y=.2*wrap+.5*hold-.05*clap,z=.12*clap); m.turn('Root',yaw=720*spin,pitch=-4*hold+12*clap); m.turn('Head',pitch=16*wrap-10*hold-6*clap,roll=-26*hold*sin(p*7))
        wings(m,-26*wrap+34*hold+8*sin(p*52)*hold-16*clap,-74*wrap+12*hold-62*clap,10*clap)
    def walk(m,t,k=1.):
        a=tau*t; f=sin(a)+.25*sin(2*a+.6)
        m.move('Root',y=-.14*k*sin(a-1.),z=.04*cos(a)); m.turn('Root',pitch=16*k-6*cos(a),roll=3*sin(a)); m.turn('Head',pitch=-15*k+5*cos(a),yaw=7*sin(a+1)); wings(m,8+34*f,-13*cos(a),-22*cos(a))
    def die(m,t):
        # Loses the air, cartwheels down and lands on his back with his wings out.
        f=1-fall(.12,.48,t,.05); w=ease(0,.14,t)
        m.move('Root',y=.24*bump(0,.24,t)-.95*f); m.turn('Root',roll=360*ease(.08,.48,t),pitch=-20*w*(1-f)-84*f,yaw=30*f); m.turn('Head',pitch=26*w*(1-f)+6*f,roll=24*f)
        for d in (1,-1): m.turn(f'Wing{d}',roll=d*((46+34*sin(t*56+d))*w*(1-f)-6*f+10*bump(.5,.72,t)),yaw=d*(-18*f),pitch=8*f)
        m.ground(0,ease(.36,.5,t))
    return dict(Attack=(1.4,strike(stoop),0),Charge=(1.7,strike(gather_),0),Walk=(.9,walk,1),Run=(.55,lambda m,t:walk(m,t,1.5),1),Death=(1.7,die,0))

def knellwing(m):
    def wings(m,shut=0,sweep=0,tip=0):
        for d in (1,-1): m.turn(f'Wing{d}',pitch=tip,yaw=d*shut,roll=d*sweep); m.turn(f'Train{d}',pitch=.5*tip,yaw=d*.6*shut,roll=d*.5*sweep)
    def ring(m,a,k): m.turn('Bell',pitch=k*sin(a)); m.turn('Clapper',pitch=-1.9*k*sin(a-.7))
    def toll(m,p,s):
        # Swings the bell back twice, higher each time, and throws the third stroke forward.
        k=ease(0,.4,p); go=rush(.66,.8,p); rest=ease(.4,.95,s); on=go*(1-rest)
        ring(m,p*tau*2.2,(14+18*p)*k*(1-go)); m.turn('Bell',pitch=-54*on); m.turn('Clapper',pitch=40*on*cos(max(0,p-.8)*50+s*16))
        m.move('Root',y=.14*k*(1-go)+.05*sin(p*28)*k,z=-.18*k*(1-go)+.24*on); m.turn('Root',pitch=11*k*(1-go)-15*on); wings(m,24*k*(1-go)+9*sin(p*28)*k-34*on,10*k*(1-go)-6*on,-8*on)
    def knell(m,p,s):
        # Folds shut like a coffin lid, opens at the top of his climb, and tolls once.
        c=ease(0,.28,p)*(1-ease(.36,.5,p)); o=ease(.36,.5,p)*(1-rush(.84,1,p)); on=rush(.84,1,p)*(1-ease(.5,.95,s)); up=ease(.1,.5,p)*(1-rush(.84,1,p))
        m.move('Root',y=.1*c+.62*up-.16*on); m.turn('Root',pitch=6*c-8*o+15*on); wings(m,76*c-26*o+6*sin(p*46)*o+26*on,-6*c+16*o-14*on,4*sin(p*46)*o)
        ring(m,p*tau*3,20*ease(.3,.5,p)*(1-rush(.84,1,p))); m.turn('Bell',pitch=30*on*cos(s*15)); m.turn('Clapper',pitch=-52*on*cos(s*15-.8))
    def walk(m,t,k=1.):
        a=tau*t
        # Flutters: two beats to one slow swing of the bell.
        m.move('Root',y=.07*k*sin(2*a-1)+.05*sin(a),x=.07*sin(a)); m.turn('Root',pitch=7*k,roll=5*sin(a)); wings(m,14+25*sin(2*a),5*cos(2*a),7*cos(2*a)); ring(m,a+.6,11*k); m.turn('Bell',roll=-6*sin(a-.4))
    def die(m,t):
        # The bell cracks loose, drags him down, tips over and rolls; the wings settle on top.
        w=ease(0,.18,t); f=1-fall(.14,.42,t,.08); b=1-fall(.46,.66,t,.05)
        m.move('Root',y=.2*bump(0,.24,t)-.6*f); m.turn('Root',pitch=10*sin(t*40)*w*(1-f)+8*f*(1-b)-74*b,roll=8*sin(t*33)*w*(1-b)+16*b); m.turn('Bell',pitch=16*sin(t*30)*(1-ease(.6,1,t)),roll=9*sin(t*24)*(1-ease(.7,1,t))); m.turn('Clapper',pitch=30*sin(t*30-.8)*(1-ease(.6,1,t))-20*b)
        wings(m,(30+36*sin(t*50))*w*(1-f)-10*f+18*b,-14*f*(1-b)+4*b,0); m.ground(0,ease(.3,.46,t))
    return dict(Attack=(1.5,strike(toll),0),Charge=(1.9,strike(knell),0),Walk=(1.3,walk,1),Run=(.85,lambda m,t:walk(m,t,1.6),1),Death=(1.9,die,0))

def crystal_crocodile(m):
    T=[f'Tail{i}' for i in range(7)]; L=(('L',1),('R',-1))
    def feet(m,l=0,r=0,ly=0,ry=0,wide=0,lp=0,rp=0):
        for q,d,z,y,pt in (('L',1,l,ly,lp),('R',-1,r,ry,rp)): m.leg('Thigh.'+q,'Shin.'+q,'Foot.'+q,x=d*wide,y=y,z=z,pitch=pt)
    def arm(m,q,pitch=0,yaw=0,roll=0,elbow=0,hand=0):
        d=1 if q=='L' else -1; m.turn('Arm.'+q,pitch,d*yaw,d*roll); m.turn('Forearm.'+q,elbow); m.turn('Hand.'+q,hand)
    def snap(m,p,s):
        # Hunches with his jaws gaping, then drives up off both legs and claps them shut.
        k=ease(0,.52,p)*(1-rush(.66,1,p)); go=rush(.66,1,p); rest=ease(.28,.88,s); on=go*(1-rest)
        m.move('Hips',y=-.26*k-.04*on,z=-.24*k+.4*on); m.turn('Hips',pitch=4*k+15*on); m.turn('Spine',pitch=-9*k+20*on,yaw=-11*k+8*on); m.turn('Neck',pitch=-18*k+14*on); m.turn('Skull',pitch=-13*k-32*on,roll=10*k-12*on)
        m.turn('Jaw',pitch=46*ease(.05,.5,p)*(1-ease(.92,1,p))+7*on); feet(m,.2*k+.36*on,-.18*k-.26*on,wide=.07*(k+on))
        for q,d in L: arm(m,q,30*k-46*on,16*k-10*on,30*k+6*on,-24*k-30*on,16*k)
        bend(m,T,yaw=46*k-54*on,pitch=-9*k+16*on)
    def roll_(m,p,s):
        # Leaps, bites on the hit, then rolls twice in the air with it before letting go.
        k=ease(0,.42,p)*(1-ease(.5,.62,p)); go=ease(.5,1,p); fly=go*(1-ease(.56,.8,s)); on=go*(1-ease(.56,.88,s)); spin=720*ease(.03,.58,s)
        m.move('Hips',y=-.32*k+.62*bump(.5,1.4,p+min(s,.6)*1.0)*fly+.12*fly,z=-.24*k+.1*fly); m.turn('Hips',pitch=8*k+66*fly); m.turn('Hips',yaw=-spin)
        m.turn('Spine',pitch=9*k+6*fly); m.turn('Neck',pitch=-20*k-10*fly); m.turn('Skull',pitch=-14*k-16*fly); m.turn('Jaw',pitch=44*ease(.1,.45,p)*(1-ease(.93,1,p))+9*on)
        if fly<.02: feet(m,.1*k,-.1*k,wide=.09*k)
        else:
            for q,d in L: m.turn('Thigh.'+q,pitch=36*fly,roll=d*8*fly); m.turn('Shin.'+q,pitch=20*fly); m.turn('Foot.'+q,pitch=30*fly)
        for q,d in L: arm(m,q,26*k-60*fly,10*k-22*fly,30*k+8*fly,-30*k-40*fly,0)
        bend(m,T,pitch=-12*k-34*fly,yaw=40*sin(p*9)*k+26*sin(s*22)*fly)
    def walk(m,t,k=1.):
        a=tau*t; run=k>1; dt,du=(.75,.45) if run else (1.35,.62); far=m.stride(dt,du,2.8 if run else 1.1)*(.62 if run else .9)
        for q,d,ph in (('L',1,.5),('R',-1,0)):
            f,up=step(t+ph,du); m.leg('Thigh.'+q,'Shin.'+q,'Foot.'+q,z=far*f,y=.26*up,pitch=26*up*(1 if f<0 else -.8))
        # Heavy: his weight rolls onto each foot and the tail answers.
        m.move('Hips',y=-.08+.055*cos(2*a+.3)*k,x=-.07*sin(a)); m.turn('Hips',yaw=9*sin(a),roll=5*sin(a),pitch=5*k); m.turn('Spine',yaw=-15*sin(a),roll=-6*sin(a),pitch=5*k+2*sin(2*a)); m.turn('Neck',yaw=6*sin(a-.3),pitch=-5*k); m.turn('Skull',yaw=5*sin(a-.6),pitch=-3+3*sin(2*a)); m.turn('Jaw',pitch=9+5*sin(2*a+1))
        for q,d in L: w=sin(a)*d; arm(m,q,20*w,0,5,-12-9*w,6*w)
        wave(m,T,a+2.4,yaw=7*k,lag=.55,grow=1.06)
    def die(m,t):
        # Totters back a step, drops to his knees, and crashes down on his belly.
        w=bump(0,.3,t); k=1-fall(.2,.38,t,.05); f=1-fall(.42,.62,t,.05)
        m.turn('Hips',pitch=-9*w+8*k*(1-f)+76*f,roll=6*sin(t*22)*w+5*f); m.turn('Spine',pitch=-13*w+13*k*(1-f)+9*f); m.turn('Neck',pitch=-16*w+16*k*(1-f)-15*f); m.turn('Skull',pitch=-14*w+12*k*(1-f)-46*f,yaw=15*f,roll=13*f); m.turn('Jaw',pitch=40*w+18*f+12*bump(.62,.8,t))
        for q,d in L:
            m.turn('Thigh.'+q,pitch=(-16*w if d>0 else 16*w)-34*k*(1-f)+16*f,roll=d*10*k); m.turn('Shin.'+q,pitch=92*k*(1-f)+14*f); m.turn('Foot.'+q,pitch=30*k); arm(m,q,-50*w+12*k*(1-f)+6*f,0,26*w+46*f,-30*w-20*f,30*f)
        bend(m,T[:3],pitch=-26*w-78*f); bend(m,T,yaw=42*sin(t*9)*(1-ease(.6,1,t))+22*f); m.ground(0)
    return dict(Attack=(1.3,strike(snap,.88),0),Charge=(1.8,strike(roll_,.88),0),Walk=(1.35,walk,1),Run=(.75,lambda m,t:walk(m,t,1.5),1),Death=(1.8,die,0))

def crystal_serpent(m):
    H=('Left','Right','Crown')
    def neck(m,h,base=0,mid=0,top=0,head=0,jaw=0,yaw=0,roll=0,hy=0):
        m.turn(h+'0',base*.6,yaw*.5,roll*.5); m.turn(h+'1',base*.4,yaw*.5,roll*.5); m.turn(h+'2',mid); m.turn(h+'3',top); m.turn(h+'Head',head,hy); m.turn(h+'Jaw',jaw)
    def triple(m,p,s):
        # Left, right, then the crowned head: each rears as the last one strikes.
        for h,hit,side in (('Left',.8,1),('Right',.9,-1),('Crown',1.,0)):
            k=ease(hit-.72,hit-.3,p)*(1-rush(hit-.2,hit,p)); go=rush(hit-.2,hit,p); after=s+(1-p)*0+max(0,p-hit)*.7; on=go*(1-ease(.18,.62,after))
            neck(m,h,-20*k+36*on,-16*k+26*on,-6*k+14*on,30*k-50*on,40*k*1.0+44*rush(hit-.2,hit-.02,p)*(1-ease(hit-.02,hit,p))+4*on,-side*(10*k+20*on),side*8*k,side*-6*on)
        m.turn('Coil',yaw=6*sin(p*9)*(1-ease(.3,.8,s)),pitch=5*ease(.6,1,p)*(1-ease(.2,.8,s))); m.move('Coil',z=.12*ease(.6,1,p)*(1-ease(.2,.8,s)))
    def braid(m,p,s):
        # All three weave together, throw their heads back, and spit as one.
        k=ease(0,.5,p)*(1-rush(.6,.74,p)); go=rush(.6,.74,p); rest=ease(.35,.8,s); on=go*(1-rest); sh=ease(.5,.6,p)*(1-ease(.3,.6,s))
        for i,(h,side) in enumerate((('Left',1),('Right',-1),('Crown',0))):
            q=sin(p*15+i*2.1)*k; neck(m,h,-19*k+17*on+3*q,-15*k+13*on,-7*k+8*on,26*k-30*on+1.5*sin(p*160+s*150+i)*sh,30*k*ease(.3,.5,p)+42*on,-side*(5*k+27*on)+7*q,side*(-4*k-9*on),side*-3*on)
        m.move('Coil',y=-.05*k,z=-.1*k+.1*on); m.turn('Coil',yaw=9*sin(p*8)*k,pitch=-3*k+5*on)
    def walk(m,t,k=1.):
        a=tau*t
        m.move('Coil',x=.13*sin(a),z=.05*sin(2*a),y=.025*sin(2*a)); m.turn('Coil',yaw=13*k*sin(a+.8),roll=2.5*sin(a))
        for i,(h,side) in enumerate((('Left',1),('Right',-1),('Crown',0))):
            q=a-i*2.09; neck(m,h,7*k+5*sin(q),4*sin(q-.7),4*sin(q-1.3),-11*k-7*sin(q-1.),7+6*sin(2*q),-8*k*sin(a-.4)-4*side,3*sin(q+1),5*sin(q-1.6))
    def die(m,t):
        # The heads go down one at a time; the crowned one looks round before it follows.
        for h,side,a0,a1 in (('Left',1,.06,.34),('Right',-1,.22,.5),('Crown',0,.48,.78)):
            f=1-fall(a0,a1,t,.05); w=ease(0,.1,t)*(1-f); q=sin(t*30+side*2)
            neck(m,h,-10*w+64*f,-8*w+34*f+4*q*w,16*f,14*w-52*f+(10*q if side==0 else 6*q)*w,26*w+20*f,side*(30*f)+(22*sin(t*13)*w if side==0 else 0),side*-16*f+(20*f if side==0 else 0),side*16*f+(16*f if side==0 else 0))
        m.turn('Coil',roll=3*sin(t*20)*(1-ease(.3,.8,t)),pitch=0); m.move('Coil',y=-.03*ease(.4,.8,t))
    return dict(Attack=(1.5,strike(triple,.8),0),Charge=(1.6,strike(braid,.8),0),Walk=(1.3,walk,1),Run=(.8,lambda m,t:walk(m,t,1.5),1),Death=(1.9,die,0))
MOVES=dict(mire_harrower=mire_harrower,cinder_eye=cinder_eye,vesper_owl=vesper_owl,knellwing=knellwing,crystal_crocodile=crystal_crocodile,crystal_serpent=crystal_serpent)
