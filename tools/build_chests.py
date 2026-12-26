"""Blender 5 --background --factory-startup --python tools/build_chests.py [-- 1 6]
Build the six tiered treasure chests, or only the tiers listed after --.
Front is -Y, the origin sits on the ground under the middle of the chest.
Every tier shares the same bones, so one script can drive all of them:
Body > Lid > Lock, plus Halo and WingL/WingR on the tiers that own them.
"""
import sys, random
import bpy, bmesh, numpy as np
from mathutils import Vector as V, Matrix, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(__file__).resolve().parents[1]
art = root/'art/chests'
out = root/'assets/models/chests'
for folder in (art,out): folder.mkdir(parents=True,exist_ok=True)
(art/'.gdignore').touch()

# Seconds from the click to the lid bursting open. scripts/treasure_chest.gd
# starts its effects on the same mark (tests/test_chests.gd compares both).
BURST = [.5,.6,.75,.9,1.05,1.35]
SETTLE = 1.4
FPS = 30
# width, depth, body height, lid rise
SIZE = [(1.0,.66,.44,.17),(1.06,.7,.48,.25),(1.14,.74,.52,.3),
        (1.22,.78,.55,.33),(1.3,.84,.58,.36),(1.44,.94,.64,.4)]

# Softer than true sRGB: the game's lighting deepens saturated vertex colours.
def rgb(h): return [(k/255)**1.6 for k in bytes.fromhex(h)]

class Chest:
    def __init__(self,tier):
        self.tier=tier
        self.W,self.D,self.H,self.R=SIZE[tier-1]
        self.rng=random.Random(40+tier)
        self.verts=[]; self.faces=[]; self.mats=[]; self.tint=[]; self.soft=[]
        self.bones={}; self.weights={}
        self.materials=[]; self.names={}
        self.scene=bpy.data.scenes.new('Chest_T%d'%tier)
        self.scene.render.fps=FPS
        self.bone('Body',(0,0,0))
        self.bone('Lid',(0,self.D/2,self.H),'Body')
        self.bone('Lock',(0,-self.D/2,self.H+.1),'Lid')
        self.on('Body')

    # ---- materials, bones and raw geometry
    def material(self,name,metal,rough,glow=None,energy=0.):
        m=bpy.data.materials.new(name)
        m.use_nodes=True
        m.use_backface_culling=False
        p=m.node_tree.nodes['Principled BSDF']
        color=m.node_tree.nodes.new('ShaderNodeVertexColor')
        color.layer_name='Color'
        m.node_tree.links.new(color.outputs['Color'],p.inputs['Base Color'])
        p.inputs['Metallic'].default_value=metal
        p.inputs['Roughness'].default_value=rough
        if glow:
            p.inputs['Emission Color'].default_value=rgb(glow)+[1]
            p.inputs['Emission Strength'].default_value=energy
        self.names[name]=len(self.materials)
        self.materials.append(m)
    def bone(self,name,p,parent=None):
        self.bones[name]=(V(p),parent)
        self.weights[name]=[]
    def on(self,name): self.part=name
    def vert(self,p):
        self.weights[self.part].append(len(self.verts))
        self.verts.append(V(p))
        return len(self.verts)-1
    def face(self,ids,m,color,tone=1.,soft=False):
        self.faces.append(ids); self.mats.append(self.names[m])
        self.tint.append([c*tone for c in rgb(color)]); self.soft.append(soft)

    # ---- shapes
    def box(self,p,size,m,color,bevel=.012,turn=None,tone=1.,taper=1.):
        bm=bmesh.new()
        bmesh.ops.create_cube(bm,size=1)
        for v in bm.verts:
            k=taper if v.co.z<0 else 1
            v.co=V((v.co.x*size[0]*k,v.co.y*size[1]*k,v.co.z*size[2]))
        if bevel:
            bmesh.ops.bevel(bm,geom=bm.edges[:],offset=min(bevel,min(size)*.35),segments=1,affect='EDGES',profile=.5)
        r=Euler(turn).to_matrix() if turn else Matrix.Identity(3)
        ids={v:self.vert(r@v.co+V(p)) for v in bm.verts}
        for f in bm.faces: self.face([ids[v] for v in f.verts],m,color,tone)
        bm.free()
    def tube(self,points,radii,m,color,N=8,axis=(1,0,0),soft=False,closed=False,tone=1.):
        p=[V(q) for q in points]; a=V(axis); rings=[]
        for i,c in enumerate(p):
            if closed: t=(p[(i+1)%len(p)]-p[i-1]).normalized()
            else: t=(p[min(i+1,len(p)-1)]-p[max(0,i-1)]).normalized()
            if abs(a.dot(t))>.995: a=t.orthogonal()
            a=(a-t*a.dot(t)).normalized(); b=t.cross(a)
            r=radii[i] if isinstance(radii,list) else radii
            x,y=r if isinstance(r,tuple) else (r,r)
            rings.append([self.vert(c+a*x*cos(j*tau/N)+b*y*sin(j*tau/N)) for j in range(N)])
        pairs=list(zip(rings,rings[1:]))
        if closed: pairs.append((rings[-1],rings[0]))
        else:
            self.face(rings[0][::-1],m,color,tone); self.face(rings[-1],m,color,tone)
        for u,v in pairs:
            for j in range(N): self.face([u[j-1],u[j],v[j],v[j-1]],m,color,tone,soft)
    def ball(self,p,r,m,color,N=8,rows=5):
        r=V(r) if isinstance(r,(tuple,list)) else V((r,r,r))
        self.tube([V(p)+V((0,0,r.z*cos(i*pi/rows))) for i in range(rows+1)],
                  [(max(.0008,r.x*sin(i*pi/rows)),max(.0008,r.y*sin(i*pi/rows))) for i in range(rows+1)],m,color,N,soft=True)
    def gem(self,p,out_dir,r,color='ffffff',m='GlowGem',depth=.5,N=8):
        # A brilliant cut: girdle, crown and a flat table facing out_dir.
        p,d=V(p),V(out_dir).normalized()
        self.tube([p-d*r*.2,p+d*r*.12,p+d*r*depth],[r*.9,r,r*.52],m,color,N,axis=d.orthogonal())
    def crystal(self,p,direction,r,m='GlowGem',color='ffffff',N=6):
        p,d=V(p),V(direction)
        self.tube([p-d*.08,p+d*.62,p+d],[r*.82,r,.004],m,color,N,axis=d.orthogonal())
    def shell(self,a,out_by=0.):
        # Point on the lid arch. a runs from the front edge (0) to the hinge (pi).
        n=V((0,-cos(a)*self.R*1.15,sin(a)*self.D*.5)).normalized()
        return V((0,-cos(a)*self.D/2,self.H+.035+sin(a)*self.R))+n*out_by, n
    def arch(self,x0,x1,a0,a1,low,high,m,color,segs=8,tones=None):
        rows=[]
        for i in range(segs+1):
            a=a0+(a1-a0)*i/segs
            q,s=self.shell(a,high)[0],self.shell(a,low)[0]
            rows.append([self.vert((x,v.y,v.z)) for x,v in ((x0,s),(x0,q),(x1,q),(x1,s))])
        for i in range(segs):
            u,v=rows[i],rows[i+1]
            tone=tones[i%len(tones)] if tones else 1.
            for j in range(4): self.face([u[j],u[(j+1)%4],v[(j+1)%4],v[j]],m,color,tone)
        self.face(rows[0][::-1],m,color); self.face(rows[-1],m,color)

    # ---- the carcass every tier shares
    def carcass(self,wood,rows,lid_rows,lining,m='Wood',jitter=.16,wobble=0.):
        W,D,H=self.W,self.D,self.H
        rnd=lambda: 1+self.rng.uniform(-jitter,jitter)
        th=.05
        self.on('Body')
        self.box((0,0,.045),(W-.03,D-.03,.05),m,wood,tone=.6)
        z0=.05; pitch=(H-z0)/rows
        for r in range(rows):
            base=rnd()
            for s in range(3):  # three grain strips to a plank
                h=(pitch-.012)/3; z=z0+r*pitch+.006+h*(s+.5)
                tone=base*rnd()*(.66+.34*min(1,(z+.1)/.38))
                shift=self.rng.uniform(-wobble,wobble)
                for side in (-1,1):
                    self.box((shift,side*(D/2-th/2),z),(W-.02+shift,th,h),m,wood,0,tone=tone)
                    self.box((side*(W/2-th/2),0,z),(th,D-.02,h),m,wood,0,tone=tone*rnd())
        # Dark cavity: this is what the open lid reveals from the game camera.
        for side in (-1,1):
            self.box((0,side*(D/2-th-.006),H*.56),(W-.08,.014,H*.84),'Lining',lining,0,tone=.8)
            self.box((side*(W/2-th-.006),0,H*.56),(.014,D-.08,H*.84),'Lining',lining,0,tone=.7)
        self.box((0,0,.1),(W-.09,D-.09,.03),'Lining',lining,0,tone=.6)
        self.on('Lid')
        step=pi/lid_rows
        for r in range(lid_rows):
            base=rnd()
            self.arch(-W/2+.012,W/2-.012,r*step+.012,(r+1)*step-.012,-.04,self.rng.uniform(-.004,.004),m,wood,3,
                      [base*rnd() for _ in range(3)])
        self.arch(-W/2+.04,W/2-.04,.02,pi-.02,-.056,-.044,'Lining',lining,10)
        for side in (-1,1):
            # Solid D-shaped ends.
            rim=[self.vert((side*(W/2-.02),v.y,v.z)) for v in (self.shell(pi*i/12,-.012)[0] for i in range(13))]
            inner=[self.vert((side*(W/2-.06),self.verts[k].y,self.verts[k].z)) for k in rim]
            self.face(rim,m,wood,.78); self.face(inner[::-1],'Lining',lining,.7)
            for i in range(13): self.face([rim[i-1],rim[i],inner[i],inner[i-1]],m,wood,.7)
    def rim(self,m,color,h=.05,proud=.014):
        W,D,H=self.W,self.D,self.H
        for bone,z in (('Body',H-h/2-.002),('Lid',H+h/2+.004)):
            self.on(bone)
            for s in (-1,1):
                self.box((0,s*(D/2+proud/2-.01),z),(W+proud*2,.03,h),m,color,.007)
                self.box((s*(W/2+proud/2-.01),0,z),(.03,D+proud*2,h),m,color,.007)
    def band(self,x,width,m,color,proud=.018,stud=None,studs=5,base=True):
        D,H=self.D,self.H
        self.on('Body')
        if base:
            for s in (-1,1): self.box((x,s*(D/2+proud/2),H/2),(width,proud+.01,H-.01),m,color,.006)
        self.on('Lid')
        self.arch(x-width/2,x+width/2,.02,pi-.02,-.01,proud,m,color,12)
        if stud:
            for i in range(studs):
                q,n=self.shell(pi*(i+.7)/(studs+.4),proud)
                self.ball((x,q.y,q.z),.017,stud[0],stud[1],6,4)
            self.on('Body')
            for i in range(3): self.ball((x,-D/2-proud-.004,.09+(H-.18)*i/2),.016,stud[0],stud[1],6,4)
    def corners(self,m,color,size=.13,proud=.02,stud=None):
        W,D,H=self.W,self.D,self.H
        self.on('Body')
        for sx in (-1,1):
            for sy in (-1,1):
                for z in (size*.5,H-size*.55):
                    self.box((sx*(W/2-size/2+proud),sy*(D/2+proud/2-.004),z),(size,proud+.012,size),m,color,.008)
                    self.box((sx*(W/2+proud/2-.004),sy*(D/2-size/2+proud),z),(proud+.012,size,size),m,color,.008)
                    if stud: self.ball((sx*(W/2-size/2+proud),sy*(D/2+proud+.004),z),.019,stud[0],stud[1],6,4)
    def handles(self,m,color,r=.09,thick=.014):
        self.on('Body')
        for s in (-1,1):
            x=s*(self.W/2+.02); z=self.H*.62
            self.box((x,0,z+.012),(.035,.2,.05),m,color,.01)
            self.tube([(x+s*(.022+.03*sin(pi*i/8)),-cos(pi*i/8)*r,z-sin(pi*i/8)*r*.95) for i in range(9)],thick,m,color,6,soft=True)
    def talons(self,m,color,tip,reach=.16,r=.05):
        self.on('Body')
        for sx in (-1,1):
            for sy in (-1,1):
                c=V((sx*(self.W/2-.03),sy*(self.D/2-.03),.13))
                self.ball(c,(r*1.45,r*1.45,r*1.8),m,color)
                for k in (-1,0,1):
                    a=np.arctan2(sy,sx)+k*.62
                    u=V((cos(a),sin(a),0))
                    self.tube([c+u*.03,c+u*reach*.62+V((0,0,.02)),c+u*reach+V((0,0,-.05))],[r*.8,r*.66,r*.46],m,color,6)
                    self.tube([c+u*reach+V((0,0,-.05)),c+u*reach*1.2+V((0,0,-.09)),c+u*reach*1.28+V((0,0,-.128))],[r*.42,r*.3,.004],*tip,6)
    def blades(self,side,count,length,m,color,edge,spread=.34,lean=.5):
        # Folded plumes that flare out when the lid opens.
        x=side*(self.W/2+.035)
        for i in range(count):
            f=i/(count-1)
            a=radians(100-f*78)
            d=V((side*(.22+.1*f),cos(a)*1.,sin(a)*(1-.1*f))).normalized()
            p=V((x,-.1+f*.16,self.H*.62-f*.08))
            L=length*(1-.42*f)
            w=d.cross(V((side,0,0))).normalized()
            self.tube([p,p+d*L*.45+V((side*.045,0,0)),p+d*L*.82+V((side*.03,0,0)),p+d*L],
                      [(.018,.05),(.02,.082),(.014,.06),(.003,.004)],m,color,6,axis=(side,0,0),tone=1-.1*f)
            self.tube([p+d*L*.08+V((side*.028,0,0)),p+d*L*.5+V((side*.072,0,0)),p+d*L*.88+V((side*.036,0,0))],[.008,.011,.004],*edge,5)
    def crack(self,points,width=.011,m='GlowCore',color='ff5a1c'):
        # Shallow glowing prism over a surface polyline of (point, normal).
        rows=[]
        for i,(p,n) in enumerate(points):
            t=(points[min(i+1,len(points)-1)][0]-points[max(0,i-1)][0]).normalized()
            s=n.cross(t).normalized()*width*(.25 if i in (0,len(points)-1) else self.rng.uniform(.7,1.4))
            rows.append([self.vert(p-s-n*.006),self.vert(p+n*.007),self.vert(p+s-n*.006)])
        for u,v in zip(rows,rows[1:]):
            for j in range(2): self.face([u[j],u[j+1],v[j+1],v[j]],m,color)

# ---------------------------------------------------------------- the tiers
def tier1(c):
    c.material('Wood',0,.86); c.material('Iron',.25,.62); c.material('Lining',0,.95)
    c.carcass('8b6b4b',3,5,'2a1f18',jitter=.24,wobble=.006)
    for x in (-.3,.3): c.band(x*c.W,.06,'Iron','6d625b',.012,('Iron','9a8a7c'),4)
    c.on('Body')
    # Without a metal rim the lid needs a wooden skirt to close on the body.
    c.on('Lid')
    for s in (-1,1):
        c.box((0,s*(c.D/2-.03),c.H+.02),(c.W-.02,.05,.045),'Wood','7d5f42',.004)
        c.box((s*(c.W/2-.035),0,c.H+.02),(.05,c.D-.04,.045),'Wood','7d5f42',.004)
    c.on('Body')
    # A mended plank and rope handles: the poorest thing worth opening.
    c.box((.1,-c.D/2-.014,.2),(.34,.026,.085),'Wood','a7835b',.006,(0,.16,0))
    for x in (-.02,.22): c.ball((x,-c.D/2-.03,.2-(x-.1)*.16),.012,'Iron','53483f',6,4)
    for s in (-1,1):
        x=s*(c.W/2+.012)
        c.tube([(x+s*(.01+.05*sin(pi*i/8)),-cos(pi*i/8)*.11,.31-sin(pi*i/8)*.12) for i in range(9)],.016,'Wood','c2a271',6,soft=True)
        for y in (-.11,.11): c.ball((x+s*.012,y,.312),.026,'Wood','ab8957',6,4)
    for sx in (-1,1):
        for sy in (-1,1): c.box((sx*(c.W/2-.06),sy*(c.D/2-.06),.02),(.12,.12,.045),'Wood','664c35',.008)
    c.on('Lock')
    c.box((0,-c.D/2-.022,c.H-.0),(.1,.024,.19),'Iron','76685e',.01)
    c.box((0,-c.D/2-.044,c.H-.05),(.12,.036,.11),'Iron','544a45',.014)
    c.box((0,-c.D/2-.064,c.H-.055),(.022,.01,.042),'Lining','0d0a09',0)

def tier2(c):
    c.material('Wood',0,.62); c.material('Bronze',.34,.4); c.material('Verdigris',.12,.62)
    c.material('Lining',0,.95); c.material('GlowGem',.1,.12,'1fae45',.45)
    c.carcass('a3622f',3,6,'1c3323',jitter=.15)
    c.rim('Bronze','c08a48')
    for x in (-.31,.31): c.band(x*c.W,.09,'Bronze','bd8645',.018,('Verdigris','5fae86'),5)
    c.corners('Verdigris','4f9173',.13,.018,('Bronze','e0ac62'))
    c.handles('Bronze','c08a48')
    c.on('Lid')
    q,n=c.shell(pi*.5,.0)
    c.tube([(cos(a)*.13,sin(a)*.13,q.z+.012) for a in np.linspace(0,tau,17)[:-1]],.018,'Bronze','d49b54',6,closed=True,soft=True)
    c.ball((0,0,q.z+.0),(.085,.085,.045),'Verdigris','5fae86',10)
    c.gem((0,0,q.z+.034),(0,0,1),.042,'16b340')
    for sx in (-1,1):
        for sy in (-1,1):
            c.on('Body'); c.ball((sx*(c.W/2-.05),sy*(c.D/2-.05),.035),(.07,.07,.05),'Bronze','a87438')
    c.on('Lock')
    y=-c.D/2-.03
    c.tube([(0,y,c.H+.09),(0,y,c.H-.03),(0,y,c.H-.13)],[(.045,.012),(.098,.02),(.012,.012)],'Bronze','d49b54',8)
    c.gem((0,y-.014,c.H-.012),(0,-1,0),.046,'16b340')

def tier3(c):
    c.material('Wood',.08,.4); c.material('Steel',.38,.3); c.material('Silver',.36,.24)
    c.material('Lining',0,.95); c.material('GlowGem',.1,.08,'1668e0',.6)
    c.carcass('35609c',3,7,'101e3a',jitter=.1)
    c.rim('Steel','c0cedb',.058)
    for x in (-.34,0,.34): c.band(x*c.W,.1 if x else .15,'Steel','b2c1d0',.022,('Silver','cfdcec') if x else None,6,base=bool(x))
    c.corners('Steel','9fb1c4',.15,.024,('Silver','cfdcec'))
    c.handles('Silver','bccbdc',.1,.016)
    c.on('Lid')
    for i,a in enumerate((.2,.35,.5,.65,.8)):
        q,n=c.shell(pi*a,.02)
        big=.052 if i==2 else .034
        c.tube([q-n*.01,q+n*.014],[big*1.42,big*1.22],'Silver','cfdcec',8,axis=(1,0,0))
        c.gem(q+n*.014,n,big,'2478ea')
    # Pointed steel feet and a kite-shaped lock plate.
    for sx in (-1,1):
        for sy in (-1,1):
            c.on('Body')
            c.tube([(sx*(c.W/2-.04),sy*(c.D/2-.04),.12),(sx*(c.W/2+.02),sy*(c.D/2+.02),.05),(sx*(c.W/2+.055),sy*(c.D/2+.055),0)],[.075,.058,.03],'Steel','b2c1d0',6)
    c.on('Lock')
    y=-c.D/2-.036
    c.tube([(0,y,c.H+.13),(0,y,c.H+.015),(0,y,c.H-.21)],[(.02,.012),(.128,.024),(.008,.01)],'Silver','c3d2e3',4,axis=(1,0,0))
    c.gem((0,y-.018,c.H-.0),(0,-1,0),.066,'2478ea',depth=.7)

def tier4(c):
    c.material('Wood',.22,.32); c.material('Violet',.36,.3); c.material('Silver',.36,.24)
    c.material('Lining',0,.95); c.material('GlowGem',.05,.1,'7d18d8',.7)
    c.carcass('4a2a70',3,7,'1d0b33',jitter=.12)
    c.rim('Silver','ab95d2',.062,.018)
    for x in (-.36,.36): c.band(x*c.W,.13,'Violet','8a6fc4',.026,('Silver','cdb8ea'),6)
    c.corners('Violet','775cb0',.17,.028,('GlowGem','9a3cf0'))
    c.talons('Violet','6f55a6',('Silver','cbb8ea'),.13,.042)
    c.handles('Silver','ab95d2',.1,.017)
    # Amethyst has grown through the crown of the lid.
    c.on('Lid')
    q,_=c.shell(pi*.5)
    c.tube([(cos(a)*.21,sin(a)*.17,q.z+.004) for a in np.linspace(0,tau,17)[:-1]],.024,'Silver','b9a2de',6,closed=True,soft=True)
    c.crystal((0,0,q.z-.02),(.0,-.03,.34),.066)
    for i in range(7):
        a=i*tau/7+.3; k=c.rng.uniform(.75,1.2)
        c.crystal((cos(a)*.085,sin(a)*.075,q.z-.03),(cos(a)*.17*k,sin(a)*.15*k,.2*k),.04*k,color='a650ee' if i%2 else '8a30e0')
    for sx in (-1,1):
        for a in (.2,.8):
            q,n=c.shell(pi*a,.03)
            for j in range(3):
                d=V((sx*(.05+.05*j),0,0))+n*(.17-.045*j)
                c.crystal((sx*(c.W*.36+.0+j*.045),q.y,q.z-.01),d,.03-.004*j,color='a045ee')
    c.on('Body')
    for sx in (-1,1):
        for j in range(4):
            c.crystal((sx*(c.W/2-.16-j*.075),-c.D/2-.02,.03),(sx*.035*(2-j),-.07,.2-.035*abs(j-1)),.032,color='8f36e6' if j%2 else 'a650ee')
    c.on('Lock')
    y=-c.D/2-.04
    for k,s in ((0,1),(pi/4,.78)):
        c.box((0,y+.006*(k>0),c.H+.0),(.2*s,.026,.2*s),'Silver','b9a2de',.01,(0,pi/4+k,0))
    c.gem((0,y-.018,c.H),(0,-1,0),.082,'9a3cf0',depth=.8)

def tier5(c):
    c.material('Wood',.12,.3); c.material('Gold',.42,.28); c.material('Bright',.36,.2)
    c.material('Lining',0,.95); c.material('GlowGem',.05,.1,'ff8a00',.7)
    c.carcass('bfa67a',2,6,'5a1420',jitter=.05)
    c.rim('Gold','e8a62e',.07,.022)
    for x in (-.37,.37): c.band(x*c.W,.15,'Gold','e2a02a',.03,('Bright','eec25a'),6)
    c.band(0,.11,'Gold','e2a02a',.024)
    c.corners('Gold','d08d1e',.18,.032,('GlowGem','ff9d18'))
    c.talons('Gold','dc9826',('Bright','f2d27a'),.15,.05)
    # Raised scrollwork on the ivory panels.
    for s in (-1,1):
        c.on('Body')
        for k in (-1,1):
            c.tube([(s*(.155+.016*i)+k*0,-c.D/2-.012,c.H*.46+k*(.02+.085*sin(i*.45))) for i in range(9)],[.012-.0009*i for i in range(9)],'Bright','ffd25e',5)
        c.gem((s*.225,-c.D/2-.012,c.H*.46),(0,-1,0),.036,'ff9d18')
        c.on('Lid')
        for a in (.27,.73):
            q,n=c.shell(pi*a,.004)
            c.tube([(s*(.13+.018*i),q.y+.045*sin(i*.7),q.z+.006-.02*abs(sin(i*.7))*(.5-a)) for i in range(9)],.011,'Bright','ffd25e',5)
    # The sun crowns the lid, where the camera looks.
    c.on('Lid')
    q,_=c.shell(pi*.5,.03)
    c.tube([(0,0,q.z-.012),(0,0,q.z+.03)],[.19,.165],'Gold','e8a62e',20)
    for i in range(16):
        a=i*tau/16; L=.37 if i%2==0 else .27
        u=V((cos(a),sin(a)*.86,0))
        c.tube([V((0,0,q.z+.012))+u*.13,V((0,0,q.z+.028))+u*.21,V((0,0,q.z-.03 if i%8 else q.z+.02))+u*L],[(.03,.016),(.034,.016),(.002,.004)],'Bright','ffd766',4,axis=(0,0,1))
    c.gem((0,0,q.z+.03),(0,0,1),.115,'ff8f10',depth=.55,N=12)
    for s,name in ((-1,'WingR'),(1,'WingL')):
        c.bone(name,(s*(c.W/2+.02),0,c.H*.55),'Body'); c.on(name)
        c.blades(s,5,.56,'Gold','f0b43c',('Bright','f2d27a'))
        c.gem((s*(c.W/2+.07),0,c.H*.58),(s,0,0),.058,'ff9d18')
    # A slow armillary ring with eight rays.
    c.bone('Halo',(0,0,.42)); c.on('Halo')
    c.tube([(cos(a)*1.06,sin(a)*1.06,.42) for a in np.linspace(0,tau,49)[:-1]],[(.012,.02)]*48,'Bright','ffd766',6,closed=True,axis=(0,0,1),soft=True)
    for i in range(8):
        a=i*tau/8; u=V((cos(a),sin(a),0)); p=u*1.06+V((0,0,.42))
        c.tube([p-u*.07,p,p+u*(.16 if i%2 else .1)],[.003,(.02,.04),.003],'Bright','ffe9a4',4,axis=(0,0,1))
        c.gem(p+V((0,0,.012)),(0,0,1),.026,'ff9d18')
    c.on('Lock')
    y=-c.D/2-.046
    c.tube([(0,y+.02,c.H-.02),(0,y-.008,c.H-.02)],[.15,.125],'Gold','e8a62e',16,axis=(1,0,0))
    for i in range(12):
        a=i*tau/12; u=V((cos(a),0,sin(a))); p=V((0,y,c.H-.02))
        c.tube([p+u*.1,p+u*.15,p+u*(.23 if i%3==0 else .19)],[(.012,.022),(.012,.026),.003],'Bright','ffd766',4,axis=(0,1,0))
    c.gem((0,y-.01,c.H-.02),(0,-1,0),.092,'ff8f10',depth=.75,N=12)

def tier6(c):
    c.material('Wood',.3,.26); c.material('Obsidian',.32,.22); c.material('Bone',.2,.35); c.material('Gold',.42,.26)
    c.material('Lining',0,.95); c.material('GlowGem',.0,.1,'ff1a04',1.2); c.material('GlowCore',.0,.4,'ff2a06',2.0)
    W,D,H=c.W,c.D,c.H
    dark,edge='2a2230','453647'
    c.carcass(dark,2,6,'3c0508',jitter=.18)
    c.rim('Obsidian',edge,.075,.026)
    for x in (-.37,.37): c.band(x*W,.17,'Obsidian',edge,.034,('Gold','e6a33a'),6)
    c.corners('Obsidian','3b2f40',.2,.036,('GlowGem','ff6a3c'))
    c.talons('Obsidian','43344a',('Bone','f3d9c0'),.21,.066)
    # Scales overlap down both halves of the lid.
    c.on('Lid')
    for s in (-1,1):
        for r in range(8):
            a=pi*(.1+.8*r/7)
            for k in range(3):
                x=s*(.13+k*.105+(.05 if r%2 else 0))
                if abs(x)>W*.37-.09: continue
                q,n=c.shell(a,.004); q2,_=c.shell(a-.36 if a<pi/2 else a+.36,.02)
                mid=(q+q2)/2+n*.022
                c.tube([(x,q.y,q.z),(x,mid.y,mid.z),(x,q2.y,q2.z)],[(.05,.008),(.054,.014),(.004,.004)],'Obsidian','4a3a50' if (r+k)%2 else '35293b',6,axis=(1,0,0))
    # Molten seams break the panels.
    def front(x,z): return V((x,-D/2-.002,z)),V((0,-1,0))
    def side(s,y,z): return V((s*(W/2+.0),y,z)),V((s,0,0))
    for s in (-1,1):
        c.on('Body')
        for k in range(3):
            x=s*(.13+.1*k); z=.1; path=[]
            while z<H-.06:
                path.append(front(x,z)); z+=c.rng.uniform(.05,.09); x+=c.rng.uniform(-.045,.045)
            c.crack(path,.013)
            if len(path)>3:
                p=path[len(path)//2][0]
                c.crack([front(p.x,p.z),front(p.x+s*.05,p.z+.05),front(p.x+s*.08,p.z+.045)],.009)
        for k in range(4):
            y=-.3+.19*k; z=.1; path=[]
            while z<H-.06:
                path.append(side(s,y,z)); z+=c.rng.uniform(.06,.1); y+=c.rng.uniform(-.045,.045)
            c.crack(path,.013)
    # A dragon's spine rides the middle of the lid over a burning channel.
    c.on('Lid')
    c.arch(-.085,.085,.05,pi-.05,-.01,.022,'Obsidian',edge,14)
    c.arch(-.034,.034,.1,pi-.1,.0,.032,'GlowCore','ff5a1c',14)
    for i in range(8):
        a=pi*(.09+.82*i/7); q,n=c.shell(a,.02)
        L=.13+.17*sin(pi*(i+.6)/7.8)
        back=V((0,.55,0))*L
        for s in (-1,1):
            c.tube([q+V((s*.05,0,0)),q+n*L*.6+back*.3+V((s*.034,0,0)),q+n*L+back+V((s*.01,0,0))],[(.022,.05),(.02,.036),(.002,.003)],'Obsidian','584660',5,axis=(1,0,0))
        c.tube([q+n*.0,q+n*L*.72+back*.45,q+n*L*1.12+back*1.2],[(.016,.04),(.014,.026),(.002,.002)],'Bone','f0cdb0',5,axis=(1,0,0))
    for s in (-1,1):
        # Swept horns over the front corners, gold at the root.
        p=V((s*W*.37,-D*.36,H+.21))
        pts=[p,p+V((s*.07,-.07,.13)),p+V((s*.17,-.05,.28)),p+V((s*.23,.07,.42)),p+V((s*.2,.21,.52))]
        c.tube(pts,[.075,.066,.05,.031,.003],'Bone','d9b79c',8,soft=False)
        c.tube([p-V((0,0,.02)),p+V((s*.026,-.026,.048))],[.092,.084],'Gold','e6a33a',8)
        for k in (1,2):
            c.tube([pts[k]-(pts[k+1]-pts[k])*.06,pts[k]+(pts[k+1]-pts[k])*.08],[.074-.018*k,.071-.018*k],'GlowGem','ff6a3c',8)
        p=V((s*W*.37,D*.3,H+.24))
        c.tube([p,p+V((s*.08,.05,.11)),p+V((s*.12,.17,.2))],[.052,.038,.003],'Bone','d9b79c',7)
    # Interlocking fangs: the chest is a mouth.
    for i in range(9):
        x=(i-4)*.118
        if i!=4:
            c.on('Lid')
            L=.17 if i in (1,7) else .115
            c.tube([(x,-D/2-.026,H+.03),(x,-D/2-.052,H-.02),(x,-D/2-.036,H-L)],[.032,.026,.002],'Bone','f6dfc8',6)
        if i<8 and i not in (3,4):
            c.on('Body')
            x+=.059
            c.tube([(x,-D/2-.03,H-.05),(x,-D/2-.05,H+.01),(x,-D/2-.03,H+.085)],[.027,.022,.002],'Bone','e7c7ac',6)
    for s,name in ((-1,'WingR'),(1,'WingL')):
        c.bone(name,(s*(W/2+.03),0,H*.55),'Body'); c.on(name)
        c.blades(s,6,.78,'Obsidian','4d3c55',('GlowCore','ff5a1c'))
        c.gem((s*(W/2+.085),0,H*.58),(s,0,0),.07,'ff5a30')
    # Eight shards hang in the air around it.
    c.bone('Halo',(0,0,.55)); c.on('Halo')
    for i in range(8):
        a=(i+.5)*tau/8; u=V((cos(a),sin(a),0)); k=1.15 if i%2 else .8
        p=u*1.28+V((0,0,.5+.12*(i%2)))
        d=V((-u.y*.09,u.x*.09,.26))*k
        c.tube([p-d,p-d*.1,p+d*.9],[.003,(.052*k,.036*k),.003],'Obsidian','4a3a50',5,axis=u)
        c.tube([p-d*.72+u*.024,p+u*.044,p+d*.62+u*.024],[.003,(.018,.014),.003],'GlowCore','ff5a1c',4,axis=u)
    # The lock is an eye with a slit pupil.
    c.on('Lock')
    y=-D/2-.05; z=H+.015
    c.ball((0,y+.02,z),(.15,.05,.125),'Obsidian','4d3c55',14,8)
    c.ball((0,y-.012,z),(.108,.05,.084),'GlowGem','ffb060',14,8)
    c.ball((0,y-.05,z),(.017,.018,.07),'Lining','090305',8,6)
    for up in (-1,1):
        c.tube([(-.16,y-.0,z-.005*up),(-.09,y-.045,z+up*.066),(0,y-.058,z+up*.093),(.09,y-.045,z+up*.066),(.16,y,z-.005*up)],
               [.012,.027,.032,.027,.012],'Gold','e6a33a',6)

# ---------------------------------------------------------------- assembly
def curve(t,*keys):
    return float(np.interp(t,[k[0] for k in keys],[k[1] for k in keys]))
def ease(x): x=min(1,max(0,x)); return x*x*(3-2*x)

def assemble(c):
    key='chest_t%d'%c.tier
    bpy.context.window.scene=c.scene
    link=c.scene.collection.objects.link
    # Taper the body towards the floor.
    for i in c.weights['Body']:
        v=c.verts[i]
        k=.93+.07*min(1,max(0,v.z/c.H)); v.x*=k; v.y*=k
    mesh=bpy.data.meshes.new(key)
    mesh.from_pydata(c.verts,[],c.faces)
    for m in c.materials: mesh.materials.append(m)
    col=mesh.color_attributes.new('Color','FLOAT_COLOR','CORNER')
    mesh.color_attributes.active_color=col
    for p,m,t,s in zip(mesh.polygons,c.mats,c.tint,c.soft):
        p.material_index=m; p.use_smooth=s
        for l in p.loop_indices: col.data[l].color=[min(1,x) for x in t]+[1]
    bm=bmesh.new(); bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:]); bm.to_mesh(mesh); bm.free()
    assert not mesh.validate(), 'Invalid geometry'
    obj=bpy.data.objects.new('Mesh_'+key,mesh); link(obj)
    for name,ids in c.weights.items():
        if ids: obj.vertex_groups.new(name=name).add(ids,1.,'REPLACE')
    arm=bpy.data.armatures.new(key); rig=bpy.data.objects.new(key,arm); link(rig)
    obj.parent=rig
    obj.modifiers.new('Rig','ARMATURE').object=rig
    bpy.context.view_layer.objects.active=rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for name,(p,parent) in c.bones.items():
        b=arm.edit_bones.new(name); b.head=p; b.tail=p+V((0,0,.25))
        if parent: b.parent=arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.animation_data_create()
    power=(c.tier-1)/5
    burst=BURST[c.tier-1]
    for b in rig.pose.bones: b.rotation_mode='XYZ'
    def pose(frame,name,x=0,y=0,z=0,up=0,forward=0,scale=(1,1,1)):
        # x tips back/forward, z turns, y rolls. Scale is width, depth, height.
        if name not in rig.pose.bones: return
        b=rig.pose.bones[name]
        b.rotation_euler=tuple(map(radians,(x,z,-y))); b.location=(0,up,forward)
        b.scale=(scale[0],scale[2],scale[1])
        for field in ('rotation_euler','location','scale'): b.keyframe_insert(field,frame=frame)
    def opened(frame,w):
        breath=sin(w)
        pose(frame,'Body'); pose(frame,'Lid',-106+1.2*power*breath); pose(frame,'Lock',34)
        for name,s in (('WingL',1),('WingR',-1)): pose(frame,name,y=s*(38+3*breath))
        pose(frame,'Halo',z=degrees_turn(w,1),up=.34+.03*breath,scale=(1.12,1.12,1.12))
    def degrees_turn(w,turns): return turns*360*w/tau
    clips=[('Idle',round(FPS*(8 if c.tier>4 else 4))),('Open',round(FPS*(burst+SETTLE))),('Opened',FPS*8)]
    for name,length in clips:
        act=bpy.data.actions.new(key+'_'+name); rig.animation_data.action=act
        for frame in range(length+1):
            t=frame/FPS; w=tau*frame/length
            if name=='Idle':
                # Higher tiers breathe. Something inside knocks now and then.
                knock=0. if c.tier<4 else max(0,1-abs(frame/length-.72)/.05)*sin(frame*2.3)
                pose(frame,'Body',y=.9*knock,z=.7*knock)
                pose(frame,'Lid',-(1.4*abs(knock)+(.9*(.5-.5*cos(2*w)) if c.tier==6 else 0)))
                pose(frame,'Lock',scale=(1,1,1+.07*sin(2*w)) if c.tier==6 else (1,1,1))
                for wing,s in (('WingL',1),('WingR',-1)): pose(frame,wing,y=s*(2+2.4*sin(2*w)))
                pose(frame,'Halo',z=degrees_turn(w,1),x=5*sin(w),up=.035*sin(2*w))
            elif name=='Open':
                p=min(1,t/burst); after=max(0,t-burst)
                grow=ease(p)**1.6
                shake=grow*sin(t*(38+14*p))*(1 if after==0 else 0)
                hop=curve(after,(0,0),(.1,.05+.05*power),(.24,0),(.31,.018),(.4,0),(9,0))
                squash=curve(t-burst,(-.18,0),(-.02,.11),(.07,-.1),(.24,.05),(.36,0),(9,0))
                pose(frame,'Body',x=1.1*shake,y=(1.6+1.2*power)*shake,z=1.4*grow*sin(t*29)*(after==0),up=hop,scale=(1+squash*.5,1+squash*.5,1-squash))
                leak=(4+3*power)*grow*abs(sin(t*19))*(after==0)
                fling=-curve(after,(0,3),(.09,62),(.18,122),(.3,112),(.42,99),(.56,108.5),(.7,105),(.9,106),(9,106))
                pose(frame,'Lid',-leak if after==0 else fling)
                pose(frame,'Lock',curve(t-burst,(-.12,0),(.0,-12),(.12,75),(.34,20),(.55,40),(.75,34),(9,34)),
                     scale=(1+.16*grow*(after==0),)*3)
                flare=curve(t-burst,(-burst,2),(-.12,-7),(.1,54),(.3,34),(.5,40),(.7,38),(9,38))
                for wing,s in (('WingL',1),('WingR',-1)): pose(frame,wing,y=s*flare)
                q=frame/length
                pull=curve(t-burst,(-burst,1),(-.05,.8),(.14,1.34),(.6,1.12),(9,1.12))
                pose(frame,'Halo',z=360*(q+ (1-q)*q*1.1),up=curve(t-burst,(-burst,0),(-.05,-.06),(.2,.44),(.7,.34),(9,.34)),scale=(pull,)*3)
            else: opened(frame,w)
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for f in bag.fcurves:
                        for k in f.keyframe_points: k.interpolation='LINEAR'
        track=rig.animation_data.nla_tracks.new(); track.name=name
        track.strips.new(name,0,act); track.mute=name!='Idle'
        act.use_fake_user=True; rig.animation_data.action=None
    c.scene.frame_start=0; c.scene.frame_end=clips[0][1]; c.scene.frame_set(0)
    glb=out/(key+'.glb')
    bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',use_active_scene=True,
        export_animation_mode='NLA_TRACKS',export_anim_single_armature=False,export_force_sampling=True,
        export_frame_range=False,export_optimize_animation_size=True,export_vertex_color='MATERIAL')
    bpy.data.libraries.write(str(art/(key+'.blend')),{c.scene},fake_user=True,compress=True)
    mesh.calc_loop_triangles()
    co=np.array([v.co for v in mesh.vertices])
    print('CHEST',key,dict(triangles=len(mesh.loop_triangles),surfaces=len(c.materials),bones=len(c.bones),
        kb=glb.stat().st_size//1024,low=co.min(0).round(2).tolist(),high=co.max(0).round(2).tolist()))

wanted=[int(a) for a in sys.argv[sys.argv.index('--')+1:]] if '--' in sys.argv else []
for tier in wanted or range(1,7):
    chest=Chest(tier)
    globals()['tier%d'%tier](chest)
    assemble(chest)
