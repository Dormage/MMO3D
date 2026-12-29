"""Model the marsh plants: python3 tools/build_marsh_flora.py

Writes assets/worlds/wetlands/marsh_flora.glb, one mesh per plant and variant
(Name_0, Name_1 ...), feet at the origin, Y up, metres. tools/plant_marsh.py
decides where they stand and scripts/wetland_flora.gd draws them.
Vertex data: COLOR rgb is sRGB paint, alpha how far wind moves it; UV runs
across (-1..1) and along (0..1) a leaf; UV2.x is the surface, see
shaders/marsh_flora.gdshader.
"""
import json
import struct
from math import tau, pi
from pathlib import Path
import numpy as np

root = Path(__file__).resolve().parents[1]
BARK, LEAF, FLESH, GLOW, EYE, STONE, BONE, GRASS = range(8)
UP = np.array([0,1.,0])


def rgb(h):
    return np.array([int(h[i:i+2],16) for i in (0,2,4)])/255.


def ramp(stops,t):
    """Paint along t in 0..1 from hex colours at even distances."""
    s = np.array([rgb(c) for c in stops]) if isinstance(stops,(list,tuple)) else rgb(stops)[None]
    if len(s)==1:
        return np.broadcast_to(s[0],np.shape(t)+(3,)).copy()
    return np.stack([np.interp(t,np.linspace(0,1,len(s)),s[:,i]) for i in range(3)],-1)


def unit(v):
    return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-9)


def polar(a,r=1.,y=0.):
    return np.array([np.cos(a)*r,y,np.sin(a)*r])


def spline(points,n):
    """Catmull-Rom through the points."""
    p = np.array(points,float)
    p = np.vstack([2*p[0]-p[1],p,2*p[-1]-p[-2]])
    t = np.linspace(0,len(p)-3-1e-6,n)
    i = t.astype(int)
    f = (t-i)[:,None]
    a,b,c,d = p[i],p[i+1],p[i+2],p[i+3]
    return .5*(2*b+(c-a)*f+(2*a-5*b+4*c-d)*f**2+(3*b-a-3*c+d)*f**3)


class Plant:
    def __init__(self,seed):
        self.r = np.random.default_rng(seed)
        self.rows = [[] for _ in range(5)]
        self.faces = []
        self.count = 0

    def rand(self,a,b):
        return self.r.uniform(a,b)

    def grid(self,p,paint,kind,wind=0.,uv=None,outward=None):
        n,m = p.shape[:2]
        du = np.gradient(p,axis=0)
        dv = np.gradient(p,axis=1)
        if outward is not None:   # closed around: the seam shares its normal
            dv[:,0] = dv[:,-1] = p[:,1]-p[:,-2]
        nor = unit(np.cross(du,dv))
        flip = outward is not None and (nor*(p-outward)).sum()<0
        if flip:
            nor = -nor
        if uv is None:
            uv = np.stack(np.meshgrid(np.linspace(0,1,n),np.linspace(-1,1,m),indexing='ij')[::-1],-1)
        paint = np.broadcast_to(paint,p.shape)
        wind = np.broadcast_to(np.asarray(wind,float),(n,m)) if np.ndim(wind)!=1 else np.repeat(np.asarray(wind)[:,None],m,1)
        rows = [p,nor,np.concatenate([np.clip(paint,0,1),np.clip(wind,0,1)[...,None]],-1),uv,
                np.stack([np.full((n,m),float(kind)),np.zeros((n,m))],-1)]
        for a,b in zip(self.rows,rows):
            a.append(b.reshape(-1,b.shape[-1]))
        i = np.arange(n*m).reshape(n,m)+self.count
        a,b,c,d = i[:-1,:-1].ravel(),i[1:,:-1].ravel(),i[1:,1:].ravel(),i[:-1,1:].ravel()
        q = np.concatenate([np.stack([a,b,c],1),np.stack([a,c,d],1)])
        area = np.linalg.norm(np.cross(*(self._at(p,q-self.count,k) for k in (1,2))),axis=1)
        q = q[area>1e-9]
        self.faces.append(q[:,::-1] if flip else q)
        self.count += n*m

    @staticmethod
    def _at(p,q,k):
        f = p.reshape(-1,3)
        return f[q[:,k]]-f[q[:,0]]

    def tube(self,points,radii,paint,kind=BARK,sides=7,rows=None,wind=0.,belly=None,ridge=0.,close=True):
        """Tapered sweep; belly tints the underside, ridge flutes it."""
        rows = rows or max(4,3*(len(points)-1)+1)
        c = spline(points,rows)
        r = np.interp(np.linspace(0,1,rows),np.linspace(0,1,len(radii)),radii)
        t = unit(np.gradient(c,axis=0))
        side = unit(np.cross(t[0],[.31,.12,.94]))
        S = []
        for k in t:
            side = unit(side-k*side.dot(k))
            S.append(side)
        S = np.array(S)
        B = np.cross(t,S)
        a = np.linspace(0,tau,sides+1)
        fl = 1+ridge*np.cos(a*max(2,sides//2))
        off = S[:,None]*np.cos(a)[None,:,None]+B[:,None]*np.sin(a)[None,:,None]
        if close:
            c = np.vstack([c,c[-1]+t[-1]*r[-1]*.6]); off = np.concatenate([off,off[-1:]]); r = np.append(r,1e-4)
        p = c[:,None]+off*(r[:,None]*fl)[...,None]
        s = np.minimum(np.arange(len(c))/(rows-1),1)
        col = np.repeat(ramp(paint,s)[:,None],sides+1,1)
        if belly is not None:
            low = np.clip(-off[...,1]*.9+.1,0,1)[...,None]
            col = col*(1-low)+ramp(belly,s)[:,None]*low
        w = s*wind
        self.grid(p,col,kind,w,np.stack(np.meshgrid(s,a/tau*2-1,indexing='ij')[::-1],-1),c[:,None])
        return c

    def ball(self,center,r,paint,kind=FLESH,wind=0.,squash=(1,1,1),lump=0.,n=9,m=12,axis=None,freq=3.):
        lat = np.linspace(0,pi,n)[:,None]
        lon = np.linspace(0,tau,m+1)[None]
        d = np.stack([np.sin(lat)*np.cos(lon),np.cos(lat)*np.ones_like(lon),np.sin(lat)*np.sin(lon)],-1)
        k = self.r.uniform(-freq,freq,(5,3)); f = self.r.uniform(0,tau,5)
        bump = 1+lump*np.sin(d@k.T+f).mean(-1)*1.6
        p = d*bump[...,None]*np.array(squash)*r
        if axis is not None:
            y = unit(np.array(axis,float)); x = unit(np.cross(y,[.2,.1,.97])); z = np.cross(x,y)
            p = p[...,:1]*x+p[...,1:2]*y+p[...,2:]*z
        t = 1-lat[:,0]/pi
        col = np.repeat(ramp(paint,t)[:,None],m+1,1) if not callable(paint) else paint(d,bump)
        uv = np.stack([d[...,0],d[...,2]],-1) if kind==EYE else np.stack(np.broadcast_arrays(lon/tau*2-1,t[:,None]),-1)
        if kind==EYE:   # keep the back half off the iris
            uv = np.where(d[...,1:2]>0,uv,unit(uv+1e-6))
        self.grid(p+center,col,kind,wind,uv,np.asarray(center,float)[None,None])

    def leaf(self,points,width,inner,rim,side=None,fold=.35,rows=9,wind=(0,1),kind=LEAF,shape=None,wave=0.,across=2):
        """A blade along a curve with a raised rim: rib, half, edge on each side."""
        c = spline(points,rows)
        s = np.linspace(0,1,rows)
        t = unit(np.gradient(c,axis=0))
        if side is None:
            side = np.cross(t[0],UP)
            if np.linalg.norm(side)<.1:
                side = np.array([1.,0,0])
        S = unit(side-t*(t@unit(np.asarray(side,float)))[:,None])
        N = np.cross(S,t)
        N *= np.sign(N[:,1:2].sum()+1e-9)
        w = width*np.interp(s,np.linspace(0,1,len(shape)),shape) if shape is not None else width*np.sin(pi*s**.72)**.8
        w = np.maximum(w,.004)
        u = np.linspace(-1,1,2*across+1)
        ripple = wave*np.sin(s*17+self.rand(0,6))[:,None]*np.abs(u)
        p = c[:,None]+S[:,None]*(u*w[:,None])[...,None]+N[:,None]*((np.abs(u)**1.6*fold+ripple)*w[:,None])[...,None]
        e = (np.abs(u)**2)[None,:,None]
        col = ramp(inner,s)[:,None]*(1-e)+ramp(rim,s)[:,None]*e
        self.grid(p,col,kind,wind[0]+(wind[1]-wind[0])*s**1.5,np.stack(np.meshgrid(s,u,indexing='ij')[::-1],-1))
        return p,S,N,s

    def spike(self,base,tip,r,paint,kind=BONE,wind=0.,sides=4):
        base,tip = np.asarray(base,float),np.asarray(tip,float)
        self.tube([base,(base+tip)/2,tip],[r,r*.62,r*.06],paint,kind,sides,3,0.,close=False)
        if np.ndim(wind)==0 and wind:
            self.rows[2][-1][:,3] = wind

    def roots(self,n,reach,r,paint,rise=.25,kind=BARK):
        for i in range(n):
            a = i*tau/n+self.rand(-.3,.3)
            L = reach*self.rand(.65,1.15)
            b = a+self.rand(-.5,.5)
            self.tube([polar(a,.02,rise),polar(a,L*.35,rise*.5),polar((a+b)/2,L*.7,.03),polar(b,L,-.08)],
                      [r,r*.72,r*.4,r*.12],paint,kind,5,7)

    def data(self):
        return [np.concatenate(a).astype('f4') for a in self.rows]+[np.concatenate(self.faces).astype('u4')]


# --- the plants ------------------------------------------------------------

def watcher(q,v):
    """Curling stalks that carry rows of amber eyes."""
    q.roots(6,.9,.12,['23504f','35706a'],.2)
    n = [9,7][v]
    for i in range(n):
        a = i*tau/n+q.rand(-.25,.25)
        h = q.rand(1.5,3.)*(1 if i%2 else .72)
        out = q.rand(.8,1.5)
        curl = q.rand(-.7,.7)
        pts = [polar(a,.08,0),polar(a,out*.24,h*.55),polar(a+curl*.3,out*.62,h*.98),
               polar(a+curl*.6,out*1.12,h*.93),polar(a+curl*.9,out*1.4,h*.66)]
        c = q.tube(pts,[.13,.105,.08,.05,.012],['23585a','2c7570','3f9a80','86c987'],FLESH,7,15,.8,['6fae74','b4dc8c'])
        for k in (5,7,9,11,13):
            d = unit(c[k+1]-c[k-1]); s = unit(np.cross(d,UP))*(1 if k%4 else -1)
            o = unit(s*.8+UP*.75)
            size = .135-.0045*k
            q.ball(c[k]+o*size*.9,size*1.18,['173a3d','2a6a5d'],FLESH,.8*(k/14),n=4,m=6)
            q.ball(c[k]+o*size*1.3,size,'f4b93c',EYE,.8*(k/14),n=6,m=8,axis=o)


def fangleaf(q,v):
    """A palm of long jaws: ribbed blue leaves, plum rims, pale teeth."""
    q.roots(6,1.05,.15,['5a2c4c','7d3d58'],.3)
    top = np.array([q.rand(-.12,.12),[1.25,.8][v],q.rand(-.12,.12)])
    q.tube([[0,-.1,0],top*.5+[.09,0,.05],top],[.24,.15,.13],['45203c','6d2f50','8d3d58'],BARK,8,8,.05,ridge=.12)
    n = [7,6][v]
    for i in range(n):
        a = i*tau/n+q.rand(-.2,.2)
        L = q.rand(1.25,1.75)*[1,.85][v]
        lift = q.rand(.55,1.15)
        pts = [top,top+polar(a,L*.25,lift*.55),top+polar(a,L*.66,lift*.82),top+polar(a,L*1.02,lift*.34)]
        shape = [.12,.3,.72,1,.93,.62,.05]
        p,S,N,s = q.leaf(pts,.29,['215c78','2c8b92','3fa79a'],['7a2c52','a83e62','c9596c'],None,.42,12,(.05,.75),LEAF,shape)
        for j in range(3,11):
            for e in (0,-1):
                b = p[j,e]; o = unit(p[j,e]-p[j,2])
                q.spike(b-o*.02,b+o*.1+N[j]*.085,.028,['e2d2a4','fff3cf'],BONE,.05+.7*s[j]**1.5,3)
    q.ball(top,.19,['5e2a48','a34a62'],FLESH,.05,n=6,m=8)


def heartlotus(q,v):
    """Mottled petals around a warm glowing heart."""
    for ring,(n,L,lift,cols,rim) in enumerate([
            (7,.95,.42,['1f5a50','3a8a68','7fb776'],['2a6a58','62a873','e39a94']),
            (6,.72,.85,['7a2f55','c0587a','f0a39c'],['8f3a5e','dc7f8c','ffd9bd'])]):
        for i in range(n):
            a = (i+.5*ring)*tau/n+q.rand(-.1,.1)
            q.leaf([polar(a,.1,.05),polar(a,L*.55,lift*.35),polar(a,L*.93,lift),polar(a,L*1.02,lift*1.5)],
                   .33-.05*ring,cols,rim,None,.55,8,(0,.25),LEAF,[.35,.8,1,.85,.5,.04])
    q.ball([0,.38,0],.27,['b03a3f','f0683c','ffc15a'],GLOW,.05,(1,1.15,1),.2,8,10)
    for i in range(5):
        a = i*tau/5+.3
        q.tube([polar(a,.1,.45),polar(a,.2,.72),polar(a+.3,.24,.95+q.rand(-.1,.1))],[.055,.045,.055],['c2453f','ff9a55'],FLESH,6,6,.2)


def anemone(q,v):
    """Squat trunk under a crown of curling feelers."""
    q.roots(7,1.0,.17,['1f5654','2f7a6c'],.35)
    H = [1.15,.7][v]
    q.tube([[0,-.1,0],[.06,H*.5,.03],[0,H,0]],[.34,.21,.3],['143d43','1f625c','2f8a72'],FLESH,10,9,.05,ridge=.09)
    n = [17,12][v]
    for i in range(n):
        a = i*2.399
        k = (i+.5)/n
        out = .35+.85*k
        h = H+(1.35-.75*k)*[1,.8][v]
        c = q.rand(-1.1,1.1)
        tip = polar(a+c*.75,out*.98,h-q.rand(-.05,.4))
        pts = [polar(a,.2*k**.5,H-.05),polar(a,out*.62,H+(h-H)*.5),polar(a+c*.18,out,h),
               polar(a+c*.5,out*1.28,h+.02),tip]
        q.tube(pts,[.085,.068,.05,.036,.045],['1d6a62','2f9476','72bd6b','c6e27a'],FLESH,6,13,1.)


def lanternpod(q,v):
    """Round pod on a thin stem; its pores shine."""
    q.roots(5,.5,.05,['47583a','66793f'],.18)
    h,r = [(1.35,.46),(.8,.34)][v]
    top = np.array([q.rand(-.1,.1),h,q.rand(-.1,.1)])
    q.tube([[0,-.05,0],[.09,h*.45,-.05],top],[.075,.05,.07],['33422a','55703a'],BARK,6,8,.35)
    c = top+[0,r*.8,0]
    q.ball(c,r,['23452f','3c7341','77a54b'],FLESH,.35,(1,.92,1),.05,11,16)
    for i in range(26):
        y = 1-2*(i+.5)/26
        if y<-.6:
            continue
        a = i*2.399
        o = np.array([np.cos(a)*(1-y*y)**.5,y,np.sin(a)*(1-y*y)**.5])
        z = q.rand(.055,.088)*r/.4
        q.ball(c+o*[r,r*.92,r]*.985,z*1.35,['1c3626','2c5434'],FLESH,.35,(1,.35,1),0,4,7,o)
        q.ball(c+o*[r,r*.92,r]*1.05,z,['bfe35c','eaff9a'],GLOW,.35,(1,.35,1),0,4,6,o)


def eyebulb(q,v):
    """Pale eyes nodding on bent stems."""
    q.roots(4,.4,.05,['4a2f3f','6b4350'],.12)
    for i in range([3,1][v]):
        a = i*tau/3+q.rand(-.3,.3)
        h = q.rand(.75,1.35)*[1,.7][v]
        r = q.rand(.2,.29)
        end = polar(a,.72,h*.72)
        q.tube([[0,0,0],polar(a,.12,h*.62),polar(a,.4,h*1.08),polar(a,.7,h),end],[.06,.05,.045,.04,.05],
               ['47324a','7a5562','a98074'],BARK,6,13,.55)
        c = end-[0,r*.8,0]
        q.ball(c,r,['e8c3bd','f2ddcf','cfa3a6'],FLESH,.55,(1,.95,1),.03,8,12)
        o = unit(polar(a,1,.55)+[0,0,.5])
        q.ball(c+o*r*.28,r*.8,'59c7a4' if i%2==0 else '4f86c9',EYE,.55,n=8,m=12,axis=o)
        for k in range(5):
            b = k*tau/5
            q.leaf([end+[0,.02,0],end+polar(b,r*.7,.0),end+polar(b,r*1.05,-r*.55)],.085,['4d7a4c','6a9a58'],['3a6244','8fb865'],None,.2,4,(.55,.55))


def broadleaf(q,v):
    """Lush rosette with ribbed leaves, the everyday green of the marsh."""
    n = [11,8][v]
    for i in range(n):
        a = i*2.399+q.rand(-.15,.15)
        k = i/n
        L = (1.15-.45*k)*[1,.75][v]*q.rand(.9,1.1)
        h = (.35+.75*k)*[1,.75][v]
        tone = q.r.integers(3)
        inner = [['235f4c','3c8a58','6bac5c'],['1e5a55','2f8470','5aab79'],['2f6a43','559a4c','93bf5b']][tone]
        rim = [['1c4d45','2d7352','8fbf62'],['174a4c','246d63','74bd86'],['275a3d','44833f','b3d066']][tone]
        q.tube([polar(a,.02,0),polar(a,L*.18,h*.55),polar(a,L*.34,h*.86)],[.032,.026,.02],['2c4d38','5b8a4a'],BARK,5,5,.3,close=False)
        q.leaf([polar(a,L*.3,h*.82),polar(a,L*.6,h*1.04),polar(a,L*.95,h*.82),polar(a,L*1.18,h*.42)],
               .3*L,inner,rim,None,.24,10,(.3,.7),LEAF,[.1,.82,1,.86,.55,.02],.05)


def fern(q,v):
    """Arching fronds with paired leaflets."""
    n = [9,7][v]
    for i in range(n):
        a = i*tau/n+q.rand(-.2,.2)
        L = q.rand(.95,1.35)*[1,.72][v]
        h = q.rand(.55,.95)*[1,.8][v]
        c = q.tube([polar(a,.03,0),polar(a,L*.3,h*.8),polar(a,L*.7,h),polar(a,L*1.1,h*.45)],[.024,.018,.013,.004],
                   ['31513a','6b8f45'],BARK,4,13,.8)
        t = unit(np.gradient(c,axis=0)); s = unit(np.cross(t,UP))
        for j in range(2,13):
            k = j/12
            w = L*.3*np.sin(pi*min(1,k*.9+.12))**.8
            for e in (-1,1):
                d = s[j]*e*w+t[j]*w*.5-UP*w*.22
                q.leaf([c[j],c[j]+d*.5+UP*w*.07,c[j]+d],w*.2,['2b6b55','5aa35c'],
                       ['235646','8cc06a'],None,.15,3,(.8*k,.8*k),GRASS,[.3,1,.05],0,1)


def grass(q,v):
    tones = [['1f5145','4c8a4b','a9c75c'],['1c4b4c','2f7c68','7dbb78'],['3a4d33','8a8a45','dcc36a']][v]
    for i in range(13):
        a = i*2.399; r = q.rand(.02,.16)
        h = q.rand(.3,.72); o = q.rand(.1,.42); b = a+q.rand(-.5,.5)
        q.leaf([polar(a,r,-.03),polar(a,r+o*.25,h*.62),polar(b,r+o,h)],.03,tones,tones,polar(a+pi/2),0,4,(0,1),GRASS,[1,.9,.55,.05],0,1)


def reeds(q,v):
    """Cattails and blades for the water's edge."""
    for i in range(12):
        a = i*2.399; r = .07+.4*(i/12)**.5
        h = q.rand(1.0,1.9); o = q.rand(.1,.4)
        q.leaf([polar(a,r,-.35),polar(a,r+o*.3,h*.6),polar(a+.2,r+o,h)],.04,['1d4e4a','3b8263','8fb860'],['1a4644','337257','a9c96b'],polar(a+pi/2),0,5,(0,1),GRASS,[1,1,.75,.45,.04],0,1)
    for i in range([5,3][v]):
        a = i*2.399+1; r = q.rand(.05,.35); h = q.rand(1.6,2.35); b = polar(a,r+.14,h)
        q.tube([polar(a,r,-.35),polar(a,r+.03,h*.6),b],[.018,.015,.012],['37603f','8a9a55'],BARK,4,6,.9)
        q.tube([b-[0,.05,0],b+[0,.14,0],b+[0,.31,0]],[.045,.06,.045],['6b3a2a','a2603a','c98a4e'],BARK,7,6,0)
        self_wind(q,.9); q.spike(b+[0,.3,0],b+[.02,.5,0],.012,['d6b56a','f0d999'],BARK,.95)


def self_wind(q,w):
    q.rows[2][-1][:,3] = w


def boulder(q,v):
    """Wet slate capped with moss and gripped by red roots."""
    size = [(1.05,.85),(.62,.5),(.8,1.25)][v]
    def paint(d,b):
        base = np.array([rgb('62717a')]*1)[0]
        n = .5+.5*np.sin(d@q.r.uniform(-7,7,3)+1)
        c = base*(.72+.5*n[...,None])
        moss = np.clip((d[...,1]-.42+.6*(n-.5))*3.4,0,1)[...,None]
        return c*(1-moss)+(rgb('4d8a50')*(1-n[...,None])+rgb('8fb553')*n[...,None])*moss
    r = size[0]
    q.ball([0,size[1]*.36,0],r,paint,STONE,0,(1,size[1]/r,.82),.34,13,18,None,4.2)
    for k in range(3 if v!=1 else 1):
        a = q.rand(0,tau); s = q.rand(.3,.45)*r
        q.ball(polar(a,r*1.05,s*.3),s,paint,STONE,0,(1,.75,.85),.3,8,11,None,4)
    for i in range([6,3,5][v]):
        a = i*tau/6+q.rand(-.3,.3); w = q.rand(-.6,.6); H = size[1]
        q.tube([polar(a,r*1.35,-.05),polar(a+w*.2,r*1.0,H*.35),polar(a+w*.6,r*.78,H*.88),polar(a+w,r*.3,H*1.3)],
               [.02,.055,.045,.01],['7a2c3a','a63f45','5c2338'],BARK,5,10)


def mushrooms(q,v):
    """Shelf of glowing caps."""
    for i in range([8,5][v]):
        a = i*2.399; r = .1+.45*(i/8)**.6
        h = q.rand(.2,.62)*(1.15-.6*i/8); R = q.rand(.13,.27)*(1.1-.35*i/8)
        b = polar(a,r); t = polar(a+.2,r+.08,h)
        q.tube([b-[0,.05,0],(b+t)/2+polar(a,.03),t],[.055,.04,.045],['cdb58a','efe0b4'],FLESH,6,5,.05)
        n = 8; m = 13
        s = np.linspace(0,1,n)[:,None]; o = np.linspace(0,tau,m)[None]
        prof_r = R*np.sin(s*pi*.56); prof_y = R*.75*np.cos(s*pi*.56)
        p = np.stack([prof_r*np.cos(o),prof_y*np.ones_like(o),prof_r*np.sin(o)],-1)+t
        c = np.repeat(ramp([['ffe08a','f0a040','b3542f'],['a8ffe0','35b99a','1b6c70']][v],s[:,0])[:,None],m,1)
        q.grid(p,c,FLESH,.05,np.stack(np.broadcast_arrays(o/tau*2-1,s),-1),(t-[0,.1,0])[None,None])
        rim = np.stack([np.linspace(prof_r[-1,0],.04,3)[:,None]*np.cos(o),np.array([prof_y[-1,0],prof_y[-1,0]+.01,.0])[:,None]*np.ones_like(o),
                        np.linspace(prof_r[-1,0],.04,3)[:,None]*np.sin(o)],-1)+t
        q.grid(rim,rgb(['ffc561','6ff0d0'][v]),GLOW,.05)


def thornhusk(q,v):
    """Split seed husk bristling with thorns."""
    r = [.55,.38][v]
    q.roots(5,.6,.06,['3a2a30','59383a'],.1)
    n = 7
    for i in range(n):
        a = i*tau/n
        pts = [polar(a,r*.25,0),polar(a,r*.95,r*.55),polar(a,r*.85,r*1.35),polar(a+.12,r*.28,r*2.05)]
        p,S,N,s = q.leaf(pts,r*.45,['4a3038','8a5a48','c08a5a'],['331f2c','6a3f3c','9a6a4a'],polar(a+pi/2),.12,8,(0,.12),BARK,[.6,1,1,.75,.1])
        for j in (2,3,4,5):
            o = unit(p[j,2]-[0,r,0])
            q.spike(p[j,2]-o*.02,p[j,2]+o*r*.5+[0,.04,0],r*.075,['7a4a40','e6c48a'],BONE,.05)
    q.ball([0,r*.95,0],r*.55,['3a6a4a','9fd06a'],GLOW,0,n=7,m=9)


def bones(q,v):
    ivory = ['9a8a70','d8c8a0','f2e8c8']
    if v==0:
        q.tube([[-1.1,.06,0],[-.3,.17,.05],[.5,.15,-.03],[1.2,.03,.05]],[.05,.09,.085,.04],ivory,BONE,7,11,ridge=.15)
        for i in range(5):
            x = -.75+i*.38; h = .95-.13*abs(i-1.7)
            for e in (-1,1):
                if q.rand(0,1)<.15: continue
                q.tube([[x,.14,0],[x+.05,h*.62,e*.45],[x+.08,h,e*.42],[x+.14,h*1.12,e*.12]],[.055,.05,.04,.012],ivory,BONE,6,9)
    else:
        q.ball([0,.24,0],.27,ivory,BONE,0,(.85,.8,1.15),.1,9,12)
        for e in (-1,1):
            q.ball([e*.11,.28,.24],.075,'20222c',STONE,n=5,m=8)
            q.tube([[e*.15,.42,.05],[e*.42,.62,-.02],[e*.5,.95,.12]],[.06,.045,.008],ivory[::-1],BONE,6,8)
        q.ball([0,.12,.27],.13,ivory,BONE,0,(1,.7,1.1),.05,6,8)
        for i in range(2):
            a = 2+i*1.4
            q.tube([polar(a,.4,.04),polar(a+.3,.62,.07),polar(a+.5,.95,.04)],[.05,.03,.05],ivory,BONE,6,5)


def rootweb(q,v):
    """Creeping roots that tie a thicket together."""
    for i in range(11):
        a = i*tau/11+q.rand(-.25,.25); L = q.rand(1.3,2.7); w = q.rand(-.9,.9)
        q.tube([polar(a,.15,.06),polar(a+w*.15,L*.35,.17),polar(a+w*.5,L*.7,.03),polar(a+w*.7,L,.07),polar(a+w,L*1.2,-.07)],
               [.07,.06,.045,.03,.008],['3f4a45','55564a','6a5a4c'],BARK,5,12)


def sprigs(q,v):
    """Small meadow flowers."""
    petal = [['f0b93f','ffe58a'],['d86a92','ffc2cf'],['58bfc0','d6fff0']][v]
    for i in range(6):
        a = i*2.399; r = .05+.3*(i/6)**.6; h = q.rand(.22,.5); t = polar(a,r+.06,h)
        q.tube([polar(a,r,-.03),polar(a,r+.01,h*.6),t],[.012,.01,.009],['2f5a40','6a9a50'],BARK,3,4,.7)
        for k in range(5):
            b = k*tau/5+i
            q.leaf([t,t+polar(b,.05,.03),t+polar(b,.1,.015)],.036,petal,petal,None,.1,3,(.7,.7),GRASS,[.3,1,.4],0,1)
        q.ball(t+[0,.02,0],.024,'8a4a24' if v==0 else 'ffd35a',FLESH,.7,n=4,m=5)
        q.leaf([polar(a,r,0),polar(a+1,r+.1,.09),polar(a+1,r+.2,.05)],.04,['2f6a48','5a9a55'],['2a5a40','7db560'],None,.1,4,(0,.3),GRASS,[.2,1,.7,.05],0,1)


KIT = [(watcher,2),(fangleaf,2),(heartlotus,1),(anemone,2),(lanternpod,2),(eyebulb,2),(broadleaf,2),(fern,2),
       (grass,3),(reeds,2),(boulder,3),(mushrooms,2),(thornhusk,2),(bones,2),(rootweb,1),(sprigs,3)]


def export(path):
    blob = bytearray(); views = []; acc = []; meshes = []; nodes = []

    def push(a,kind,comp,target,norm=False):
        while len(blob)%4:
            blob.append(0)
        views.append({'buffer':0,'byteOffset':len(blob),'byteLength':a.nbytes,'target':target})
        blob.extend(a.tobytes())
        entry = {'bufferView':len(views)-1,'componentType':comp,'count':a.size if kind=='SCALAR' else len(a),'type':kind}
        if norm:
            entry['normalized'] = True
        if kind=='VEC3' and target==34962:
            entry['min'] = a.min(0).tolist(); entry['max'] = a.max(0).tolist()
        acc.append(entry)
        return len(acc)-1
    for k,(make,count) in enumerate(KIT):
        for v in range(count):
            q = Plant(4100+k*17+v)
            make(q,v)
            p,n,c,uv,uv2,f = q.data()
            name = f'{make.__name__}_{v}'
            at = {'POSITION':push(p,'VEC3',5126,34962),'NORMAL':push(n,'VEC3',5126,34962),
                  'COLOR_0':push(np.uint8(np.round(c*255)),'VEC4',5121,34962,True),
                  'TEXCOORD_0':push(uv,'VEC2',5126,34962),'TEXCOORD_1':push(uv2,'VEC2',5126,34962)}
            meshes.append({'name':name,'primitives':[{'attributes':at,'indices':push(f.ravel(),'SCALAR',5125,34963)}]})
            nodes.append({'name':name,'mesh':len(meshes)-1})
            print(f'{name:14s} {len(f):6d} triangles  height {p[:,1].max():.2f}  reach {np.hypot(p[:,0],p[:,2]).max():.2f}')
    doc = {'asset':{'version':'2.0','generator':'build_marsh_flora.py'},'scene':0,'scenes':[{'nodes':list(range(len(nodes)))}],
           'nodes':nodes,'meshes':meshes,'accessors':acc,'bufferViews':views,'buffers':[{'byteLength':len(blob)}]}
    head = json.dumps(doc,separators=(',',':')).encode()
    head += b' '*(-len(head)%4); blob += b'\0'*(-len(blob)%4)
    path.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(head)+len(blob))+struct.pack('<I4s',len(head),b'JSON')+head
                     +struct.pack('<I4s',len(blob),b'BIN\0')+blob)


if __name__=='__main__':
    export(root/'assets/worlds/wetlands/marsh_flora.glb')
