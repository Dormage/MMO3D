"""Arm and leg posing shared by the monsters that fight with their fists.

Used by build_cindermaw.py, build_golems.py and, for its arms, build_vampire_countess.py. Forward is -Y, `s` is -1 for the
right side, and targets are in root space, so subtract the root's own movement.
"""
from math import cos, exp, pi, radians, sin, tau
import numpy as np
from mathutils import Euler, Matrix, Vector as V

def ease(a,b,x):
    x=min(1,max(0,(x-a)/(b-a)))
    return x*x*(3-2*x)
def rush(x,k=3):
    x=min(1,max(0,x))
    return (exp(k*x)-1)/(exp(k)-1)
def about(axis,degrees): return Matrix.Rotation(radians(degrees),3,axis)
def side(s): return '.R' if s<0 else '.L'

# The game plays the windup through creature_motion.gd's [hold, power] profile and
# slows the recovery down. Undo both, so clips are keyed on real time.
HOLD,POWER,CONTACT,FRAMES=.5,1.3,30,60
_ticks=np.linspace(0,1,801)
_phases=[.52*ease(0,HOLD,c)+.48*max(0,(c-HOLD)/(1-HOLD))**POWER for c in _ticks]
def windup(frame): return float(np.interp(min(1,frame/CONTACT),_phases,_ticks))
def recovery(frame): return 1-(1-max(0,(frame-CONTACT)/(FRAMES-CONTACT)))**(1/1.55)

# Seconds after the damage tick. Shared with scripts/brawler_fx.gd.
PUNCH,LEFT=.9,.3

def _frame(a,b):
    a=a.normalized(); c=a.cross(b).normalized()
    return Matrix((a,c,a.cross(c))).transposed()

class Brawler:
    def __init__(self,rig,joints,knuckles,hub='Chest'):
        self.rig,self.joints,self.knuckles=rig,joints,knuckles
        self.hub=joints[hub][0]
        self.frame=0

    def key(self,b,q):
        b.rotation_mode='QUATERNION'
        if self.frame and q.dot(b.rotation_quaternion)<0: q.negate()
        b.rotation_quaternion=q
        b.keyframe_insert('rotation_quaternion',frame=self.frame)

    def pose(self,name,x=0,y=0,z=0,up=0,forward=0):
        b=self.rig.pose.bones[name]
        self.key(b,Euler(tuple(map(radians,(x,z,-y)))).to_quaternion())
        b.location=(0,up,forward)
        b.keyframe_insert('location',frame=self.frame)

    def turn(self,name,rotation,parent=None):
        """Key an armature-space rotation, relative to an already turned parent."""
        b=self.rig.pose.bones[name]
        rest=b.bone.matrix_local.to_3x3()
        self.key(b,(rest.inverted()@((parent.inverted() if parent else Matrix.Identity(3))@rotation)@rest).to_quaternion())

    def on_chest(self,p,chest): return self.hub+chest@(V(p)-self.hub)

    def _limb(self,upper,lower,a0,b0,c0,a,target,pole,parent):
        """Two-bone IK from the moved joint `a`. Returns the lower bone's rotation and direction."""
        d=target-a
        u,v=(b0-a0).length,(c0-b0).length
        l=min(max(d.length,abs(u-v)+.1),(u+v)*.99); d.normalize()
        along=(u*u+l*l-v*v)/(2*l)
        out=(pole-d*pole.dot(d)).normalized()
        e=a+d*along+out*max(0,u*u-along*along)**.5
        h=a+d*l
        n,m=(c0-a0).cross(b0-a0),(h-a).cross(e-a)
        first=_frame(e-a,m)@_frame(b0-a0,n).transposed()
        second=_frame(h-e,m)@_frame(c0-b0,n).transposed()
        self.turn(upper,first,parent)
        self.turn(lower,second,first)
        return second,(h-e).normalized()

    def arm(self,s,hand,pole,chest,twist=0):
        a0,b0=self.joints['Bicep'+side(s)][0],self.joints['Forearm'+side(s)][0]
        c0=V((self.knuckles[0]*s,*self.knuckles[1:]))
        lower,way=self._limb('Bicep'+side(s),'Forearm'+side(s),a0,b0,c0,self.on_chest(a0,chest),hand,pole,chest)
        self.turn('Fist'+side(s),Matrix.Rotation(radians(twist),3,way)@lower,lower)

    def hang(self,s,chest):
        """Resting hand position and elbow direction."""
        return self.on_chest((self.knuckles[0]*s,*self.knuckles[1:]),chest),chest@V((.7*s,.85,.1))

    def leg(self,s,ankle,pitch=0,pelvis=None):
        """The knee points forward. The sole is level unless `pitch` lifts the heel (or, below 0, the toes)."""
        a0,b0,c0=(self.joints[n+side(s)][0] for n in ('Thigh','Shin','Boot'))
        root=self.joints['Root'][0]
        hip=root+pelvis@(a0-root) if pelvis else a0
        lower,_=self._limb('Thigh'+side(s),'Shin'+side(s),a0,b0,c0,hip,ankle,V((.15*s,-1,0)),pelvis)
        self.turn('Boot'+side(s),about('X',pitch),lower)

    def stride(self,t,length,duty,lift,drop,bob,yaw,sway,toe,heel):
        """One moment of a gait cycle: a planted foot travels `length` straight back at a
        constant speed for `duty` of the cycle, so the ground speed is exact. Feet pivot on
        the `toe` and `heel` edges (distances from the ankle). Returns each side's phase."""
        phase={1:t%1,-1:(t+.5)%1}
        reach=cos(tau*phase[1])
        pelvis=about('Z',-yaw*reach)
        lean=cos(tau*(phase[1]-duty/2))
        # Weight sinks onto each foot as it lands.
        sink=sum(ease(0,.12,phase[s])*(1-ease(.12,.4,phase[s])) for s in (-1,1))
        moved=V((sway*lean,0,-drop+bob*cos(2*tau*(phase[1]-duty/2))-.045*sink))
        self.pose('Root')
        self.turn('Root',pelvis)
        b=self.rig.pose.bones['Root']
        b.location=(moved.x,moved.z,-moved.y)
        b.keyframe_insert('location',frame=self.frame)
        for s,p in phase.items():
            rest=self.joints['Boot'+side(s)][0]
            front,back=-length/2,length/2
            if p<duty:
                u=p/duty
                y=front+length*u
                pitch=-13*(1-ease(0,.2,u))+27*ease(.62,1,u)
                up=0
            else:
                u=(p-duty)/(1-duty)
                speed=length/duty*(1-duty)
                # Leaves and meets the ground at the ground's own speed.
                y=(2*u**3-3*u*u+1)*back+(u**3-2*u*u+u)*speed+(3*u*u-2*u**3)*front+(u**3-u*u)*speed
                pitch=27+20*sin(pi*min(1,u*1.6))*(u<.625)
                pitch=pitch*(1-ease(.2,.9,u))-13*ease(.45,1,u)
                up=lift*sin(pi*u)**1.2
            edge=V((0,-toe if pitch>0 else heel,-rest.z))
            ankle=rest+V((-.06*s,y,up))+edge-about('X',pitch)@edge
            self.leg(s,ankle-moved,pitch,pelvis)
        return phase,pelvis,lean

    def punches(self,ribs,low,guard,blow,lift=0,drive=1):
        """Right fist on the damage tick, left fist LEFT seconds later, with the
        shoulders behind both. The four spots are written for the left side.
        Returns the root's movement and how closed each fist is."""
        p,k=windup(self.frame),recovery(self.frame)*PUNCH
        home=ease(LEFT+.12,PUNCH-.04,k)
        cock=ease(0,.5,p)
        right=rush((p-.5)/.5)
        swap=rush((k-.07)/(LEFT-.07),2.4)
        # Shoulder line: right side back, right side through, left side through.
        yaw=(-34*cock+84*right-102*swap)*(1-home)
        lean=(-5*cock+21*right-7*sin(pi*swap)+3*swap)*(1-home)
        roll=(5*cock-11*right+16*swap)*(1-home)
        chest=about('X',lean)@about('Z',yaw)@about('Y',roll)
        up=lift+(-.1*cock+.02*right-.10*sin(pi*swap))*(1-home)
        forward=drive*(-.32*cock+.86*right+.16*swap)*(1-home)
        self.pose('Root',up=up,forward=forward)
        self.turn('Chest',chest)
        self.turn('Head',about('X',lean*.5)@about('Z',yaw*.3),chest)
        fists={}
        for s in (-1,1):
            at_side=lambda q: V((q[0]*s,*q[1:]))
            rest,pole=self.hang(s,chest)
            back=self.on_chest(at_side(ribs),chest)
            hit=at_side(blow)
            if s<0:
                at=rest.lerp(back,cock).lerp(hit,right).lerp(back,ease(.05,LEFT*.85,k))
                fists[s]=ease(0,.35,p)*(1-home)
            else:
                at=rest.lerp(self.on_chest(at_side(guard),chest),cock)
                at=at.lerp(self.on_chest(at_side(low),chest),ease(.45,.95,p))
                at=at.lerp(back,ease(0,.13,k)).lerp(hit,rush((k-.11)/(LEFT-.11)))
                fists[s]=ease(.05,.5,p)*(1-home)
            behind=chest@V((.45*s,1,-.25))
            self.arm(s,at.lerp(rest,home),pole.lerp(behind,max(cock,.01)*(1-home)),chest)
        return V((0,-forward,up)),fists
