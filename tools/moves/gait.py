"""Walks and falls shared by monsters with the same build."""
from math import sin,cos,pi,tau
from .rig import ease,bump,fall,step
def scuttle(m,t,legs,sweep=17,lift=15,duty=.55):
    """Legs that are a single joint each, sticking out sideways. legs: (name, side, phase)."""
    for name,d,ph in legs:
        f,up=step(t+ph,duty)
        m.turn(name,yaw=-d*sweep*f,roll=d*lift*up)
def curl(m,t,legs,k,fold=62):
    """The same legs drawn in, trembling a little."""
    for i,(name,d,_) in enumerate(legs):
        shake=5*sin(t*70+i*2)*bump(.35,.8,t)
        m.turn(name,roll=-d*(fold*k+shake))

def feet(m,t,legs,stride,lift,duty=.62,sway=0,flex=22):
    """Planted steps. legs: (hip, knee, foot, phase)."""
    for hip,knee,foot,ph in legs:
        f,up=step(t+ph,duty); m.leg(hip,knee,foot,z=stride*f,y=lift*up,x=sway*up,pitch=flex*up*(1 if f<0 else -.7))
def stand(m,legs,yaw=0,y=0,z=0,spread=0,tuck=0,gather=0):
    """All feet planted, turned with the body, pulled up by `tuck`, or in by `gather`."""
    for q in legs:
        hip,knee,foot=q[:3]; e=m.P[m.name[foot]]; d=1 if e[0]>0 else -1
        m.leg(hip,knee,foot,x=d*spread-e[0]*gather,y=y+tuck,z=z-e[2]*gather,yaw=yaw)
def wave(m,names,a,pitch=0,yaw=0,roll=0,lag=.7,grow=1.):
    """A travelling wave down a chain."""
    for i,n in enumerate(names):
        k=grow**i; w=sin(a-i*lag); m.turn(n,pitch*k*w,yaw*k*w,roll*k*w)
def bend(m,names,pitch=0,yaw=0,roll=0):
    """One even curve along a chain; the angles are the total."""
    for n in names: m.turn(n,pitch/len(names),yaw/len(names),roll/len(names))

def pegs(m,t,legs,seconds,duty,length,speed=1.1,lift=.2,reach=1.):
    """Upright legs of a single joint each. legs: (name, side, phase)."""
    from math import degrees,asin
    w=degrees(asin(min(.6,m.stride(seconds,duty,speed)/length*reach)))
    for n,d,ph in legs:
        f,up=step(t+ph,duty); m.turn(n,pitch=-w*f,roll=d*9*up); m.move(n,y=lift*up)
