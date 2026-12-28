from math import sin,cos,pi,tau
from .rig import ease,rush,bump,fall,step,strike
from .gait import feet,stand,wave,bend

def gloamstalker(m):
    L=[(f'{d}_{i}Hip',f'{d}_{i}Shin',f'{d}_{i}Foot',(i%2)*.5+(.5 if d>0 else 0)) for d in (1,-1) for i in range(2)]
    for h,k,f,_ in L: m.adopt(h,'Body'); m.adopt(k,h); m.adopt(f,k)
    T=[f'Tail{i}' for i in range(6)]
    def gills(m,a,open=0):
        for d in (1,-1):
            for i in range(3): m.turn(f'Gill{d}_{i}',yaw=d*(20*open+4*sin(a-i)),roll=d*(26*open+5*sin(a-i*.8)))
    def whip(m,p,s):
        # Winds up away from the victim, then spins right round behind his own tail.
        wind=ease(0,.5,p); a=rush(.56,1,p,2.6); b=1-(1-ease(0,.6,s))**1.6; rest=ease(.45,.8,s)
        yaw=-42*wind*(1-ease(.5,.8,p))+180*a+180*b; hop=bump(.6,1.,p)*.26+.14*bump(0,.55,s)
        low=.2*wind*(1-a)
        m.move('Body',y=-low+hop,z=-.15*low); m.turn('Body',yaw=yaw,roll=-9*a*(1-b),pitch=4*low)
        stand(m,L,yaw,tuck=hop*1.1,spread=.09*wind*(1-rest))
        m.turn('Head',yaw=40*wind*(1-a)-34*a*(1-b),pitch=-8*wind*(1-rest)); m.turn('Jaw',pitch=22*a*(1-rest))
        swing=-70*wind*(1-ease(.6,.86,p))+64*rush(.72,1,p)*(1-ease(0,.5,s))
        bend(m,T,pitch=26*wind*(1-a)-8*a*(1-b),yaw=swing); gills(m,p*20+s*20,wind*(1-rest))
    def pounce(m,p,s):
        # Sinks down staring while his reflections form, then leaps with them.
        low=ease(0,.4,p); go=ease(.66,1,p); land=ease(0,.18,s); back=ease(.3,.8,s)
        k=low*(1-ease(.62,.76,p)); air=bump(.64,1.04,p)*(s<=0)+0
        m.move('Body',y=-.32*k+.55*air-.16*bump(0,.4,s),z=-.22*k+.3*go*(1-back)); m.turn('Body',pitch=-5*k-24*air*(1-go)+16*go*(1-land),roll=2*sin(p*70)*k)
        for h,q,f,_ in L:
            e=m.P[m.name[f]]; front=e[2]>0
            m.leg(h,q,f,y=(.62 if front else .4)*air,z=(.42 if front else -.34)*air+.3*go*(1-back),pitch=(-30 if front else 40)*air)
        m.turn('Head',pitch=10*k-16*air); m.turn('Jaw',pitch=34*ease(.68,.9,p)*(1-ease(.02,.12,s))+6*k)
        bend(m,T,pitch=-20*k+30*air,yaw=30*sin(p*16)*k); gills(m,p*26,low*(1-back))
    def walk(m,t,k=1.):
        a=tau*t; run=k>1; dt=.6 if run else .95; du=.46 if run else .64
        feet(m,t,L,m.stride(dt,du,2.8 if run else 1.1),.2+.1*run,du)
        m.move('Body',y=-.05+.03*k*sin(2*a+.6)); m.turn('Body',yaw=5*sin(a),roll=2.5*sin(a+.5),pitch=2*k*sin(2*a))
        m.turn('Head',yaw=-6*sin(a-.4),pitch=3*sin(2*a+.8)); m.turn('Jaw',pitch=4+3*sin(2*a))
        wave(m,T,a-.8,yaw=9*k,pitch=0,lag=.65,grow=1.08); bend(m,T,pitch=8); gills(m,2*a,.12)
    def die(m,t):
        # Front legs buckle, he skids onto his side and the tail settles last.
        k=ease(.03,.24,t); f=1-fall(.24,.52,t,.05)
        m.move('Body',y=-.34*k*(1-f)); m.turn('Body',pitch=17*k*(1-f),roll=-92*f,yaw=16*f)
        plant=1-ease(.24,.34,t)
        if plant>0: stand(m,L,spread=.18*k)
        else:
            for i,(h,q,_,_) in enumerate(L):
                d=1 if h[0]!='-' else -1; j=ease(.34,.8,t); m.turn(h,pitch=(-1 if i%2 else 1)*26*j,roll=8*d*j); m.turn(q,pitch=(26 if i%2 else -20)*j+6*sin(t*50+i)*bump(.5,.8,t))
        m.turn('Head',pitch=16*k-12*f,roll=10*f); m.turn('Jaw',pitch=16*f)
        bend(m,T,yaw=50*f*sin(1.2+t*3),pitch=22*bump(.3,.85,t)+4*f); gills(m,0,-.6*ease(.4,.9,t)); m.ground(0,ease(.2,.4,t))
    return dict(Attack=(1.4,strike(whip,.8),0),Charge=(1.5,strike(pounce,.8),0),Walk=(.95,walk,1),Run=(.6,lambda m,t:walk(m,t,1.6),1),Death=(1.8,die,0))

def cinderclasp(m):
    L=[(f'{d}_{i}Hip',f'{d}_{i}Shin',f'{d}_{i}Foot',(i%2)*.5+(.5 if d>0 else 0)) for d in (1,-1) for i in range(3)]
    for h,k,f,_ in L: m.adopt(h,'Body'); m.adopt(k,h); m.adopt(f,k)
    def claws(m,arm=0,lift=0,claw=0,snap=0,only=None):
        for d in (1,-1):
            if only and d!=only: continue
            m.turn(f'Arm{d}',pitch=-lift,yaw=d*arm); m.turn(f'Claw{d}',pitch=-lift*.3,yaw=d*claw); m.turn(f'Thumb{d}',yaw=-d*snap)
    def snap(m,p,s):
        # Sinks with both claws drawn wide, then scuttles in and shuts them like a trap.
        k=ease(0,.5,p)*(1-rush(.68,1,p)); go=rush(.68,1,p); rest=ease(.3,.85,s); on=go*(1-rest)
        m.move('Body',y=-.16*k+.06*on,z=-.3*k+.34*on); m.turn('Body',pitch=-8*k+9*on,roll=2.5*sin(p*70)*k)
        stand(m,L,z=.16*on,spread=.06*k); claws(m,44*k-26*on,20*k+4*on,26*k-22*on,44*k-16*on)
        bite=on*sin(min(s,.3)*50)*6; claws(m,0,0,0,bite)
        m.turn('Crown',pitch=-6*k+8*on); 
        for d in (1,-1): m.turn(f'Eye{d}',pitch=-14*k+10*on)
    def quake(m,p,s):
        # Rears on his back legs, claws overhead, and drives them into the ground.
        up=ease(0,.42,p); d_=rush(.6,.74,p,3); rest=ease(.42,.9,s); k=up*(1-d_); on=d_*(1-rest)
        m.move('Body',y=.42*k-.24*on,z=-.36*k+.12*on); m.turn('Body',pitch=-32*k+13*on,roll=3*sin(p*60)*k)
        for h,q,f,_ in L:
            i=int(f[f.index('_')+1]); m.leg(h,q,f,y=[.75,.12,0][i]*k,z=[-.1,0,0][i]*k)
        claws(m,10*k-14*on,86*k-24*on,14*k-10*on,30*k+34*on*(1-ease(.95,1,p))-10*on*ease(.95,1,p))
        m.turn('Crown',pitch=9*k)
        for d in (1,-1): m.turn(f'Eye{d}',pitch=-20*k+14*on)
    def walk(m,t,k=1.):
        a=tau*t; run=k>1; dt=.55 if run else .9; du=.5 if run else .6
        feet(m,t,L,m.stride(dt,du,2.8 if run else 1.1)*.9,.24,du,flex=0)
        m.move('Body',y=.035*sin(2*a),x=.05*sin(a)); m.turn('Body',roll=3*sin(a),yaw=4*k*cos(a),pitch=2*sin(2*a+1))
        for d in (1,-1): claws(m,5+4*sin(a+d),9+7*sin(2*a+d*.8),4*sin(a),9+8*sin(2*a+d),d); m.turn(f'Eye{d}',roll=5*sin(2*a+d))
        m.turn('Crown',roll=-2*sin(a-.5))
    def die(m,t):
        # Legs slide out from under him one after another; the crown thumps down last.
        w=bump(0,.34,t); f=1-fall(.2,.46,t,.08)
        m.move('Body',y=-.42*f+.12*w); m.turn('Body',roll=13*sin(t*26)*w-9*f,pitch=-12*w+7*f)
        for i,(h,q,ft,_) in enumerate(L):
            d=1 if h[0]!='-' else -1; j=ease(.12+.05*(i%3)+(.06 if d>0 else 0),.42+.05*(i%3),t)
            m.leg(h,q,ft,x=d*.55*j,y=.03+.10*bump(.45,.62,t)*(i%2),z=(.3 if i%3==0 else -.3*(i%3-1))*j)
        for d,x in ((1,.24),(-1,.33)):
            j=1-fall(x,x+.24,t,.12); claws(m,26*w+24*j,58*w-20*j,18*j,30*w+26*j,d); m.turn(f'Eye{d}',pitch=26*j,roll=d*12*j)
        m.turn('Crown',pitch=9*(1-fall(.42,.6,t,.2)),roll=-6*f)
    return dict(Attack=(1.4,strike(snap,.9),0),Charge=(1.6,strike(quake,.9),0),Walk=(.9,walk,1),Run=(.55,lambda m,t:walk(m,t,1.5),1),Death=(1.7,die,0))
MOVES=dict(gloamstalker=gloamstalker,cinderclasp=cinderclasp)
