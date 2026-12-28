"""Pose a finished monster GLB and write clips back into it.

Axes are the model's own: +X its left, +Y up, +Z forward. Joints rotate about those
axes, carried along by their parents. Pitch + leans forward, yaw + turns left, roll +
lifts the left side.
"""
import json, struct
from math import sin, cos, pi, tau, exp, radians, sqrt
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
UP=np.array([0,1.,0]); FPS=30

def ease(a,b,x):
    x=min(1,max(0,(x-a)/(b-a)))
    return x*x*(3-2*x)
def rush(a,b,x,k=3.5):
    """Slow start, then faster and faster."""
    x=min(1,max(0,(x-a)/(b-a)))
    return (exp(k*x)-1)/(exp(k)-1)
def bump(a,b,x):
    """0 to 1 and back between a and b."""
    x=min(1,max(0,(x-a)/(b-a)))
    return sin(pi*x)
def fall(a,b,x,bounce=.12):
    """1 to 0 like something dropped, with one small bounce."""
    if x<=a: return 1
    u=(x-a)/(b-a)
    if u<1: return 1-u*u
    return bounce*sin(pi*min(1,(u-1)/.55))
def turn(pitch=0,yaw=0,roll=0):
    x,y,z=map(radians,(pitch,yaw,roll))
    X=np.array([[1,0,0],[0,cos(x),-sin(x)],[0,sin(x),cos(x)]])
    Y=np.array([[cos(y),0,sin(y)],[0,1,0],[-sin(y),0,cos(y)]])
    Z=np.array([[cos(z),-sin(z),0],[sin(z),cos(z),0],[0,0,1]])
    return Y@X@Z
def quat_to(q):
    x,y,z,w=q
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def to_quat(m):
    k=np.array([[m[0,0]-m[1,1]-m[2,2],0,0,0],[m[0,1]+m[1,0],m[1,1]-m[0,0]-m[2,2],0,0],
        [m[0,2]+m[2,0],m[1,2]+m[2,1],m[2,2]-m[0,0]-m[1,1],0],[m[2,1]-m[1,2],m[0,2]-m[2,0],m[1,0]-m[0,1],m.trace()]])/3
    w,v=np.linalg.eigh(k)
    return v[:,3]
def frame(along,pole):
    a=along/np.linalg.norm(along); b=pole-a*(a@pole); b/=np.linalg.norm(b)+1e-9
    return np.array([a,b,np.cross(a,b)]).T
# Undo creature_motion.gd's [.5,1.3] timing so a clip is keyed on the real windup.
_g=np.linspace(0,1,801); _h=np.clip(_g/.5,0,1)
_phase=.52*_h*_h*(3-2*_h)+.48*np.clip((_g-.5)/.5,0,1)**1.3
def windup(f): return float(np.interp(f,_phase,_g))

class Rig:
    def __init__(self,key):
        self.key=key; self.path=ROOT/f'assets/models/monsters/{key}.glb'
        d=self.path.read_bytes(); n=struct.unpack('<I',d[12:16])[0]
        self.doc=json.loads(d[20:20+n]); self.bin=d[28+n:]
        N=self.doc['nodes']; self.parent={c:i for i,q in enumerate(N) for c in q.get('children',[])}
        self.ids=self.doc['skins'][0]['joints']; self.name={N[i]['name']:i for i in self.ids}
        self.names=[N[i]['name'] for i in self.ids]
        self.R={}; self.P={}
        def rest(i):
            if i in self.R: return
            t=np.array(N[i].get('translation',[0,0,0]),float); r=quat_to(N[i].get('rotation',[0,0,0,1]))
            p=self.parent.get(i)
            if p is None: self.R[i],self.P[i]=r,t
            else: rest(p); self.R[i],self.P[i]=self.R[p]@r,self.P[p]+self.R[p]@t
        for i in range(len(N)): rest(i)
        self.held=dict(self.parent); self.sort()
        self.scale,self.speed=1.,1.35
        for f in (ROOT/'data').glob('*_monsters.json'):
            for row in json.loads(f.read_text()).get('actors',[]):
                if row.get('key')==key: self.scale=row.get('scale') or 1.; self.speed=row.get('speed',1.35)
        self._skin()
        self.reset()
    def _get(self,i):
        a=self.doc['accessors'][i]; v=self.doc['bufferViews'][a['bufferView']]
        kind={5126:'<f4',5123:'<u2',5121:'u1',5125:'<u4'}[a['componentType']]; k={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
        o=v.get('byteOffset',0)+a.get('byteOffset',0); size=np.dtype(kind).itemsize*k; step=v.get('byteStride',size)
        if step==size: return np.frombuffer(self.bin,kind,a['count']*k,o).reshape(-1,k)
        return np.array([np.frombuffer(self.bin,kind,k,o+j*step) for j in range(a['count'])])
    def _skin(self):
        V,J,W=[],[],[]
        for q in self.doc['nodes']:
            if 'mesh' not in q or 'skin' not in q: continue
            for p in self.doc['meshes'][q['mesh']]['primitives']:
                a=p['attributes']; V.append(self._get(a['POSITION'])); J.append(self._get(a['JOINTS_0']))
                w=self._get(a['WEIGHTS_0']).astype(float); W.append(w/w.sum(1,keepdims=True))
        self.V,self.J,self.W=np.concatenate(V).astype(float),np.concatenate(J).astype(int),np.concatenate(W)
        ibm=self._get(self.doc['skins'][0]['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
        self.ibm=ibm.astype(float)
    def reset(self):
        self.D={}; self.O={}; self.legs=[]; self.lift=np.zeros(3); self.want=None
    def sort(self):
        depth=lambda i:0 if i not in self.held else 1+depth(self.held[i])
        self.order=sorted(self.ids,key=depth)
    def adopt(self,child,parent):
        """Let a joint without a parent in the file follow another one."""
        self.held[self.name[child]]=self.name[parent]; self.sort()
    def stride(self,seconds,duty,speed=1.1):
        """Half a step in model units, so that the feet do not slide at `speed` m/s."""
        return speed*duty*seconds/2/self.scale
    # Posing -----------------------------------------------------------------
    def turn(self,name,pitch=0,yaw=0,roll=0):
        i=self.name[name]; self.D[i]=self.D.get(i,np.eye(3))@turn(pitch,yaw,roll)
    def move(self,name,x=0,y=0,z=0):
        i=self.name[name]; self.O[i]=self.O.get(i,0)+np.array([x,y,z],float)
    def leg(self,hip,knee,foot,x=0,y=0,z=0,pitch=0,yaw=0,pole=None,held=False):
        """Bend hip and knee so the foot lands at its rest place plus (x,y,z), all
        turned by `yaw` about the model's middle. `foot` is a joint, or a point in rest
        space where the chain has none. With `held` that place moves with the hip's
        parent, which suits hands."""
        self.legs.append((hip,knee,foot,np.array([x,y,z],float),pitch,yaw,pole,held))
    def sole(self,joint):
        """Where the lowest part of a joint's own mesh touches the ground."""
        j=self.J[np.arange(len(self.J)),self.W.argmax(1)]; v=self.V[j==self.names.index(joint)]
        low=v[v[:,1]<v[:,1].min()+.12]; return np.array([low[:,0].mean(),v[:,1].min()+.05,low[:,2].mean()])
    def ground(self,height=0.,power=1.):
        """Move the whole body so that its lowest point is this high."""
        self.want=(height,power)
    def solve(self):
        G={}
        def local(i):
            p=self.held.get(i); d=self.D.get(i,np.eye(3)); o=self.O.get(i,np.zeros(3))
            if p is None or p not in self.D_all:
                base=np.eye(3) if p is None else self.R[p]
                return d@self.R[i],self.P[i]+o+self.lift
            gr,gp=G[p]; carry=gr@self.R[p].T
            return carry@d@self.R[i],gp+carry@(self.P[i]-self.P[p]+o)
        self.D_all=set(self.ids)
        for i in self.order: G[i]=local(i)
        for hip,knee,foot,off,pitch,yaw,pole,held in self.legs:
            h,k=self.name[hip],self.name[knee]; f=self.name.get(foot) if isinstance(foot,str) else None
            end=self.P[f] if f is not None else np.array(foot,float)
            start=G[h][1]; round_=turn(yaw=yaw); goal=round_@end+off
            if held:
                c=self.held[h]; gr,gp=G[c]; round_=gr@self.R[c].T; goal=gp+round_@(end+off-self.P[c])
            a,b=np.linalg.norm(self.P[k]-self.P[h]),np.linalg.norm(end-self.P[k])
            way=goal-start; far=np.linalg.norm(way); reach=min(max(far,abs(a-b)+1e-3),(a+b)*.999); way/=far+1e-9
            rest=end-self.P[h]; rest/=np.linalg.norm(rest)
            bend=np.array(pole,float) if pole is not None else (self.P[k]-self.P[h])-rest*((self.P[k]-self.P[h])@rest)
            if np.linalg.norm(bend)<.02: bend=np.array([0,0,1.])
            side=round_@bend; side=side-way*(way@side); side/=np.linalg.norm(side)+1e-9
            along=(a*a-b*b+reach*reach)/(2*reach); out=sqrt(max(0,a*a-along*along))
            mid=start+way*along+side*out; tip=start+way*reach
            r1=frame(mid-start,side)@frame(self.P[k]-self.P[h],bend).T
            r2=frame(tip-mid,side)@frame(end-self.P[k],bend).T
            G[h]=(r1@self.R[h],start); G[k]=(r2@self.R[k],mid)
            if f is not None: G[f]=(turn(pitch,yaw)@self.R[f],tip)
            done={h,k,f}
            for i in self.order:
                q=self.held.get(i)
                if i in done or q not in done: continue
                gr,gp=G[q]; rel=gr@self.R[q].T
                G[i]=(rel@self.D.get(i,np.eye(3))@self.R[i],gp+rel@(self.P[i]-self.P[q]+self.O.get(i,np.zeros(3)))); done.add(i)
        return G
    def lowest(self,G):
        M=[]
        for i in self.ids:
            m=np.eye(4); m[:3,:3],m[:3,3]=G[i]; M.append(m)
        M=np.array(M)@self.ibm
        y=np.einsum('ij,ijk->ik',self.W,M[self.J,1,:])
        return float((y[:,:3]*self.V).sum(1).__add__(y[:,3]).min())
    def capture(self):
        G=self.solve()
        if self.want:
            for _ in range(2):
                self.lift[1]+=(self.want[0]-self.lowest(G))*self.want[1]; G=self.solve()
        out={}
        for i in self.ids:
            r,t=G[i]; p=self.parent.get(i)
            if p is None: q=(r,t)
            elif p in G: q=(G[p][0].T@r,G[p][0].T@(t-G[p][1]))
            else: q=(self.R[p].T@r,self.R[p].T@(t-self.P[p]))
            out[i]=(to_quat(q[0]),q[1])
        return out
    def weapon(self,name,grip,pivot,pick):
        """Give the loose pieces in a hand their own joint, once. pick(materials, vertex
        count, low corner, high corner) says which of the pieces bound to `grip`."""
        if name in self.name: return
        g=self.names.index(grip); new=len(self.ids); data=bytearray(self.bin)
        for q in self.doc['nodes']:
            if 'mesh' not in q or 'skin' not in q: continue
            P,J,M,T,at=[],[],[],[],[]; n=0
            for p in self.doc['meshes'][q['mesh']]['primitives']:
                v=self._get(p['attributes']['POSITION']); j=self._get(p['attributes']['JOINTS_0']); w=self._get(p['attributes']['WEIGHTS_0'])
                a=self.doc['accessors'][p['attributes']['JOINTS_0']]; b=self.doc['bufferViews'][a['bufferView']]
                size={5121:1,5123:2}[a['componentType']]; o=b.get('byteOffset',0)+a.get('byteOffset',0); step=b.get('byteStride',4*size); slot=w.argmax(1)
                at+=[(o+i*step+int(slot[i])*size,size) for i in range(len(v))]
                P.append(v); J.append(j[np.arange(len(j)),slot]); M+=[self.doc['materials'][p['material']]['name']]*len(v)
                T.append(self._get(p['indices']).reshape(-1,3).astype(int)+n); n+=len(v)
            P,J,T=np.concatenate(P),np.concatenate(J),np.concatenate(T)
            _,w=np.unique(P.round(4),axis=0,return_inverse=True); w=w.ravel(); up=list(range(w.max()+1))
            def top(a):
                while up[a]!=a: up[a]=up[up[a]]; a=up[a]
                return a
            for a,b,c in w[T]: up[top(a)]=top(b); up[top(b)]=top(c)
            piece=np.array([top(x) for x in w])
            for u in np.unique(piece[J==g]):
                s=np.flatnonzero(piece==u)
                if (J[s]==g).all() and pick({M[i].split('.')[0] for i in s},len(s),P[s].min(0),P[s].max(0)):
                    for i in s: o,size=at[i]; data[o:o+size]=new.to_bytes(size,'little')
        self.bin=bytes(data); node=len(self.doc['nodes']); par=self.name[grip]; pivot=np.array(pivot,float)
        self.doc['nodes'].append(dict(name=name,translation=(self.R[par].T@(pivot-self.P[par])).tolist()))
        self.doc['nodes'][par].setdefault('children',[]).append(node)
        for s in self.doc['skins']:
            ibm=self._get(s['inverseBindMatrices']).astype('<f4'); m=np.eye(4,dtype='<f4'); m[:3,:3]=self.R[par].T; m[:3,3]=-self.R[par].T@pivot
            ibm=np.concatenate([ibm,m.T.reshape(1,16)]).astype('<f4'); self.bin+=b'\0'*(-len(self.bin)%4)
            self.doc['bufferViews'].append(dict(buffer=0,byteOffset=len(self.bin),byteLength=ibm.nbytes)); self.bin+=ibm.tobytes()
            self.doc['accessors'].append(dict(bufferView=len(self.doc['bufferViews'])-1,componentType=5126,count=len(ibm),type='MAT4'))
            s['inverseBindMatrices']=len(self.doc['accessors'])-1; s['joints'].append(node)
        self.ids=self.doc['skins'][0]['joints']; self.name[name]=node; self.names.append(name)
        self.R[node],self.P[node]=self.R[par].copy(),pivot; self.parent[node]=self.held[node]=par; self.sort(); self._skin()
    # Writing ----------------------------------------------------------------
    def bake(self,name,seconds,pose,loop=False):
        n=round(seconds*FPS); rows=[]
        for f in range(n+1):
            self.reset(); pose(self,0. if loop and f==n else f/n); rows.append(self.capture())
        self.clips.append((name,n,rows))
    def write(self,clips):
        """clips: name -> (seconds, pose(rig, 0..1), loops)."""
        self.clips=[]
        for name,(seconds,pose,loop) in clips.items(): self.bake(name,seconds,pose,loop)
        doc=self.doc
        doc['animations']=[a for a in doc.get('animations',[]) if a['name'] not in clips]
        used=set()
        for m in doc['meshes']:
            for p in m['primitives']:
                used|=set(p['attributes'].values())|({p['indices']} if 'indices' in p else set())
                for t in p.get('targets',[]): used|=set(t.values())
        for s in doc.get('skins',[]): used.add(s['inverseBindMatrices'])
        for a in doc['animations']:
            for s in a['samplers']: used|={s['input'],s['output']}
        views=sorted({doc['accessors'][i]['bufferView'] for i in used}|{q['bufferView'] for q in doc.get('images',[]) if 'bufferView' in q})
        blob=bytearray(); new=[]; vmap={}
        for v in views:
            q=dict(doc['bufferViews'][v]); o=q.get('byteOffset',0)
            while len(blob)%4: blob+=b'\0'
            vmap[v]=len(new); data=self.bin[o:o+q['byteLength']]; q['byteOffset']=len(blob); blob+=data; new.append(q)
        amap={}; acc=[]
        for i in sorted(used):
            q=dict(doc['accessors'][i]); q['bufferView']=vmap[q['bufferView']]; amap[i]=len(acc); acc.append(q)
        for m in doc['meshes']:
            for p in m['primitives']:
                p['attributes']={k:amap[v] for k,v in p['attributes'].items()}
                if 'indices' in p: p['indices']=amap[p['indices']]
                if 'targets' in p: p['targets']=[{k:amap[v] for k,v in t.items()} for t in p['targets']]
        for s in doc.get('skins',[]): s['inverseBindMatrices']=amap[s['inverseBindMatrices']]
        for a in doc['animations']:
            for s in a['samplers']: s['input'],s['output']=amap[s['input']],amap[s['output']]
        for q in doc.get('images',[]):
            if 'bufferView' in q: q['bufferView']=vmap[q['bufferView']]
        def put(a,kind):
            while len(blob)%4: blob.extend(b'\0')
            a=np.asarray(a,'<f4'); new.append(dict(buffer=0,byteOffset=len(blob),byteLength=a.nbytes)); blob.extend(a.tobytes())
            q=dict(bufferView=len(new)-1,componentType=5126,count=len(a),type=kind)
            if kind=='SCALAR': q['min'],q['max']=[float(a.min())],[float(a.max())]
            acc.append(q); return len(acc)-1
        for name,n,rows in self.clips:
            t=put(np.arange(n+1)/FPS,'SCALAR'); one=put(np.array([0,n/FPS]),'SCALAR'); chans,samps=[],[]
            for i in self.ids:
                q=np.array([r[i][0] for r in rows]); p=np.array([r[i][1] for r in rows])
                for k in range(1,len(q)):
                    if q[k]@q[k-1]<0: q[k]=-q[k]
                for data,kind,path in ((q,'VEC4','rotation'),(p,'VEC3','translation')):
                    still=np.abs(data-data[0]).max()<1e-5
                    samps.append(dict(input=one if still else t,output=put(data[[0,-1]] if still else data,kind),interpolation='LINEAR'))
                    chans.append(dict(sampler=len(samps)-1,target=dict(node=i,path=path)))
            doc['animations'].append(dict(name=name,channels=chans,samplers=samps))
        while len(blob)%4: blob+=b'\0'
        doc['bufferViews'],doc['accessors']=new,acc; doc['buffers']=[dict(byteLength=len(blob))]
        text=json.dumps(doc,separators=(',',':')).encode(); text+=b' '*(-len(text)%4)
        self.path.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(text)+len(blob))+struct.pack('<I4s',len(text),b'JSON')+text+struct.pack('<I4s',len(blob),b'BIN\0')+bytes(blob))

def strike(pose,recovery=.95):
    """Wrap pose(rig, windup 0..1, seconds since the hit) as a clip with the hit in the middle."""
    def run(m,t):
        pose(m,windup(min(1,2*t)),(1-(1-max(0,2*t-1))**(1/1.55))*recovery)
    return run

def step(phase,duty=.6):
    """One foot of a walk in place: (-1..1 fore and aft, 0..1 lift)."""
    phase%=1
    if phase<duty: return 1-2*phase/duty,0.
    u=(phase-duty)/(1-duty)
    return -cos(pi*u),sin(pi*u)
