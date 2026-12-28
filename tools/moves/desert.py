from math import sin,cos,pi,tau
from .rig import ease,rush,bump,fall,step,strike
from .gait import scuttle,curl

def sun_scarab(m):
    L=[(f'Leg{d}{i}',d,(i%2)*.5+(.5 if d>0 else 0)) for d in (1,-1) for i in range(3)]
    def fans(m,open,flap=0):
        for d in (1,-1):
            m.turn(f'Shell{d}',yaw=d*38*open,roll=d*46*open)
            m.turn(f'Fan{d}',yaw=d*24*open,roll=d*(16*open+flap))
    def ram(m,p,s):
        # Sinks back on his legs, wing cases cracking open, then rams upwards.
        back=ease(0,.55,p); go=rush(.66,1,p); rest=ease(.3,.95,s)
        k=back*(1-go); hit=go*(1-rest)
        m.turn('Root',pitch=15*k-27*hit*(1-.4*ease(0,.2,s)),roll=2.5*sin(p*60)*k)
        m.move('Root',y=-.2*k+.27*hit,z=-.34*k+.52*hit)
        fans(m,.5*back*(1-rest)+.2*go*(1-rest),9*sin(p*80)*back*(1-go))
        for name,d,ph in L:
            i=int(name[-1])
            m.turn(name,yaw=d*(-14*k+26*hit)*(1 if i else -.6),roll=d*(13*k-8*hit+(24*hit if i==0 else 0)))
    def roll(m,p,s):
        # Rears up, kneads a small sun between his front legs and shoves it away.
        up=ease(.02,.34,p); shove=rush(.70,.84,p); rest=ease(.35,.95,s)
        k=up*(1-shove); down=shove*(1-rest)
        m.turn('Root',pitch=-34*k+17*down*(1-ease(.88,1,p)*.35))
        m.move('Root',y=.34*k-.1*down,z=-.42*k+.36*down)
        fans(m,(.25+.75*ease(.5,.7,p))*up*(1-rest),8*sin(p*95)*k)
        for name,d,ph in L:
            i=int(name[-1])
            if i==0: m.turn(name,yaw=d*(-34*k+(-20)*down)+d*13*sin(p*44+d)*k,roll=d*(34*k+9*sin(p*44+d*1.5)*k))
            else: m.turn(name,yaw=-d*12*k*(i-1),roll=d*(-17*k+6*down))
    def walk(m,t,k=1.):
        a=tau*t
        m.move('Root',y=.045*k*sin(2*a)); m.turn('Root',roll=3.2*k*sin(a),yaw=2.6*k*cos(a),pitch=2*k*sin(2*a+.8))
        scuttle(m,t,L,20*k,17*k)
        for d in (1,-1): m.turn(f'Shell{d}',roll=d*(3+3*sin(2*a+1.)))
    def die(m,t):
        # Reels, his wings burst open once, then he tips onto his back and curls up.
        reel=bump(0,.3,t); over=1-fall(.22,.56,t,.045)
        m.turn('Root',pitch=-16*reel,roll=176*over+5*sin(t*34)*bump(.55,1,t)*(1-t))
        m.move('Root',y=.45*bump(.16,.56,t)); fans(m,.9*bump(.05,.62,t)+.13*ease(.6,.8,t),0)
        curl(m,t,L,ease(.45,.9,t)); m.ground(0,ease(.3,.56,t))
    return dict(Attack=(1.4,strike(ram),0),Charge=(1.6,strike(roll),0),Walk=(1.1,walk,1),Run=(.7,lambda m,t:walk(m,t,1.35),1),Death=(1.8,die,0))

def sirocco(m):
    def hands(m,d,x=0,y=0,z=0,pitch=0,yaw=0,roll=0):
        m.move(f'Hand{d}',x=d*x,y=y,z=z); m.turn(f'Hand{d}',pitch,d*yaw,d*roll)
    def blades(m,p,s):
        # Winds both arms out behind him and claps two blades of sand across.
        back=ease(0,.5,p); rest=ease(.25,.95,s)
        for d,a in ((1,.52),(-1,.6)):
            cut=rush(a,a+.16,p,2.5)
            k=back*(1-cut); on=cut*(1-rest)
            hands(m,d,.55*k-.75*on,.6*k-.05*on,-.6*k+.95*on,-50*k+35*on,40*k-75*on,30*k)
        k=back*(1-ease(.52,.76,p)); on=ease(.52,.76,p)*(1-rest)
        m.turn('Root',pitch=-13*k+15*on,yaw=-24*k+20*on); m.move('Root',y=.18*k,z=-.2*k+.25*on)
        m.turn('Mask',pitch=10*k-12*on,yaw=20*k-18*on); m.turn('Orbit',yaw=360*ease(.3,1,p))
    def storm(m,p,s):
        # Whirls faster and faster with his arms wide, then flings the storm off.
        up=ease(0,.35,p); throw=rush(.62,.74,p,2.5); rest=ease(.35,.95,s)
        spin=1080*(.35*ease(.05,.7,p)+.65*rush(.1,.7,p,2.))
        k=up*(1-throw); on=throw*(1-rest)
        m.turn('Root',yaw=spin,pitch=0); m.move('Root',y=.5*k+.05*on,z=.3*on)
        m.turn('Mask',pitch=-16*k+16*on)
        for d in (1,-1): hands(m,d,.7*k-.35*on,.35*k+.25*on,1.15*on,-85*on,0,60*k)
        m.turn('Orbit',yaw=-2*spin)
    def walk(m,t,k=1.):
        a=tau*t
        m.move('Root',y=.09*sin(a),x=.07*sin(a+1)); m.turn('Root',pitch=11*k+2*sin(a),roll=5*sin(a+1),yaw=5*sin(a))
        m.turn('Mask',pitch=-6*k,roll=-5*sin(a+.6)); m.turn('Orbit',yaw=360*t)
        for d in (1,-1): hands(m,d,.1+.05*sin(a),.10*sin(a+d*.9),-.28*k+.2*d*sin(a),20*k+10*sin(a+d),-12,8+5*cos(a))
    def die(m,t):
        # The wind leaves him: a last wild turn, then mask and hands drop where they were.
        g=ease(0,.42,t); spin=ease(0,.5,t)
        f0=1-fall(.24,.6,t,.05); m.turn('Root',yaw=360*spin,roll=12*sin(t*22)*(1-ease(.3,.5,t)),pitch=-74*f0)
        m.move('Root',y=-1.25*(1-fall(.18,.58,t,.04))+.25*bump(0,.3,t))
        drop=1-fall(.3,.62,t,.1)
        m.move('Mask',y=.05*drop,z=.12*drop); m.turn('Mask',pitch=26*drop,roll=24*drop)
        for d,a in ((1,.26),(-1,.36)):
            f=1-fall(a,a+.26,t,.1)
            hands(m,d,.35*f,.2*bump(0,.35,t),-.3*f,25*f,30*f,34*f)
        m.turn('Orbit',yaw=360*spin); m.ground(0,ease(.4,.62,t))
    return dict(Attack=(1.4,strike(blades),0),Charge=(1.6,strike(storm),0),Walk=(1.3,walk,1),Run=(.87,lambda m,t:walk(m,t,1.8),1),Death=(1.9,die,0))

def dune_reaver(m):
    def arm(m,s,pitch=0,yaw=0,roll=0,ep=0,ey=0,er=0,wp=0,wy=0,wr=0,snap=0):
        d=1 if s=='L' else -1
        m.turn('Arm.'+s,pitch,d*yaw,d*roll); m.turn('Reach.'+s,ep,d*ey,d*er)
        m.turn('Pincer.'+s,wp,d*wy,d*wr); m.turn('Thumb.'+s,yaw=-d*snap)
    def cloth(m,a,k=1.):
        for i,s in enumerate('LR'):
            for j,n in enumerate(('Pennant','Sash','Streamer')): m.turn(f'{n}.{s}',pitch=k*7*sin(a-j*.7+i*.5),roll=k*4*sin(a*.5+j+i))
    def cut(m,p,s):
        # Spreads both scythes wide, then scissors them shut through the victim.
        back=ease(0,.56,p); go=rush(.68,1,p); rest=ease(.2,.75,s); k=back*(1-go); on=go*(1-rest)
        m.turn('Waist',pitch=-9*k+17*on); m.turn('Chest',pitch=-13*k+15*on,yaw=9*sin(p*9)*k)
        m.turn('Head',pitch=14*k-14*on); m.turn('Mandible',pitch=30*k+6*on)
        m.move('Root',y=.12*k-.12*on,z=-.2*k+.28*on)
        for q in 'LR': arm(m,q,-28*k-24*on,38*k-34*on,34*k+8*on,-24*k,30*k-32*on,0,0,18*k-20*on,0,26*k-6*on)
        cloth(m,p*8+s*8,1+2*on)
    def whirl(m,p,s):
        # Coils, then two full turns from the waist with the blades out, ending in an X.
        coil=ease(0,.34,p); rest=ease(.2,.75,s)
        spin=ease(.32,.42,p)*0+720*(.4*ease(.32,.9,p)+.6*rush(.32,.9,p,1.5))
        out=ease(.3,.42,p)*(1-ease(.84,.93,p)); up=ease(.84,.93,p)*(1-rush(.93,1,p)); on=rush(.93,1,p)*(1-rest); c=coil*(1-ease(.32,.42,p))
        m.turn('Waist',yaw=-46*c+spin,pitch=6*out+18*on-10*up); m.turn('Chest',yaw=-20*c,pitch=12*out-15*up+16*on)
        m.turn('Head',pitch=-9*out-10*on,yaw=24*c); m.turn('Mandible',pitch=26*(c+out+up))
        m.move('Root',y=-.12*c+.2*up-.16*on,z=.2*on)
        for q in 'LR':
            d=1 if q=='L' else -1
            arm(m,q,-10*c-20*out-120*up-20*on,(48*out-40*c*d)-26*on,30*out+12*up,6*out-20*up,52*out-22*on,0,0,20*out-14*on,0,10*out+20*up)
        cloth(m,p*22,1+3*out)
    def walk(m,t,k=1.):
        a=tau*t
        # Swims through the sand: a wave from the skirt up to the head, arms rowing.
        m.move('Root',y=.07*k*sin(2*a),x=.06*sin(a)); m.turn('Root',yaw=5*k*sin(a))
        m.turn('Waist',yaw=-8*k*sin(a-.5),roll=5*k*sin(a),pitch=6*k); m.turn('Chest',yaw=-7*k*sin(a-1),roll=-5*k*sin(a-.4),pitch=5*k)
        m.turn('Head',yaw=9*k*sin(a-.9),pitch=-8*k); m.turn('Mandible',pitch=6+5*sin(2*a))
        for q in 'LR':
            f=sin(a if q=='L' else a+pi); arm(m,q,-17*k*f,8*k*cos(a),6,-10*k*f,-7*k*f,0,7*f,0,0,6+5*f)
        m.turn('Tie.L',pitch=9*sin(a)); m.turn('Tie.R',pitch=-9*sin(a)); cloth(m,2*a,1.3*k)
    def die(m,t):
        # Rears with both blades up, folds at the waist and sinks into his own sand.
        up=bump(0,.42,t); f=1-fall(.24,.55,t,.05); sink=ease(.55,1,t)
        m.turn('Waist',pitch=-14*up+50*f,roll=13*f); m.turn('Chest',pitch=-18*up+38*f,yaw=12*sin(t*24)*up)
        m.turn('Head',pitch=-20*up+24*f,roll=18*f); m.turn('Mandible',pitch=34*up+16*f)
        for q in 'LR':
            j=ease(.3,.62,t); arm(m,q,-95*up-40*j,20*up+26*j,20*up-10*j,-10*up,10*j,0,18*j,0,0,24*up)
        m.move('Root',y=-.28*f-.42*sink,z=-.35*f); cloth(m,t*20,1-t*.8)
    return dict(Attack=(1.4,strike(cut,.75),0),Charge=(1.6,strike(whirl,.75),0),Walk=(1.33,walk,1),Run=(.87,lambda m,t:walk(m,t,1.45),1),Death=(1.9,die,0))
MOVES=dict(sun_scarab=sun_scarab,sirocco=sirocco,dune_reaver=dune_reaver)
