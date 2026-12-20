"""Bake interchangeable, weighted hero meshes. Run with Python, NumPy and Pillow.

Only geometry is exported. Godot supplies the hero's original skin, animation
library and texture atlas. The baked pieces use its exact bind order and UVs.
"""
from pathlib import Path
import math
import numpy as np
from fix_glb_textures import read_glb, write_glb

ROOT = Path(__file__).resolve().parents[1] / 'assets/models/player'
src, raw = read_glb(ROOT/'player_animated.glb')
skin = src['skins'][0]
head = next(i for i, j in enumerate(skin['joints']) if src['nodes'][j]['name'] == 'Head')
body, face, hair = src['meshes'][0]['primitives']
doc = dict(asset=dict(version='2.0'), scene=0, scenes=src['scenes'], nodes=src['nodes'],
           skins=[skin], meshes=[], bufferViews=[], accessors=[])
buf = bytearray()
arm = doc['nodes'][doc['scenes'][0]['nodes'][0]]
arm['children'] = [i for i in arm['children'] if 'mesh' not in doc['nodes'][i]]
# The only two meshes sit immediately before the armature in the source.
for node in doc['nodes']:
    if 'mesh' in node:
        node.clear()


def read(index):
    a = src['accessors'][index]
    view = src['bufferViews'][a['bufferView']]
    dtype = {5126:'<f4', 5123:'<u2', 5121:'u1'}[a['componentType']]
    offset = view.get('byteOffset', 0) + a.get('byteOffset', 0)
    width = {'VEC3':3, 'VEC4':4, 'VEC2':2, 'SCALAR':1, 'MAT4':16}[a['type']]
    return np.frombuffer(raw, dtype, a['count']*width, offset).reshape(-1, width)


def store(data, kind=5126, bounds=False):
    a = np.asarray(data, dtype={5126:'<f4', 5123:'<u2', 5121:'u1'}[kind])
    t = {1:'SCALAR',2:'VEC2',3:'VEC3',4:'VEC4',16:'MAT4'}[a.shape[1]]
    buf.extend(bytes(-len(buf) % 4))
    info = dict(bufferView=len(doc['bufferViews']), componentType=kind, count=len(a), type=t)
    if bounds:
        info.update(min=a.min(0).tolist(), max=a.max(0).tolist())
    doc['bufferViews'].append(dict(buffer=0, byteOffset=len(buf), byteLength=a.nbytes))
    doc['accessors'].append(info)
    buf.extend(a.tobytes())
    return len(doc['accessors'])-1


def add(name, attr, index):
    arm['children'].append(len(doc['nodes']))
    doc['nodes'].append(dict(name=name, mesh=len(doc['meshes']), skin=0))
    doc['meshes'].append(dict(name=name, primitives=[dict(attributes=attr, indices=index)]))


def smooth(x):
    x = x.clip(0, 1)
    return x*x*(3-2*x)


def bump(x, center, span):
    return np.exp(-((x-center)/span)**2)


def tailor(v, frame, build):
    # Shape the tunic, dart the waist and flare the hem. Keep the glove,
    # collar and boot seams fixed for weapon, necklace and foot attachments.
    x,y,z = v.T
    a = abs(x)
    f = [0,1,.48][frame]
    chest,waist,depth,shoulder = [(0,0,0,0),(-.11,-.11,-.12,-.08),
                                  (.21,.12,.17,.13),(.19,.32,.29,.09)][build]
    upper = smooth((y-.4)/.27)*smooth((1.33-y)/.12)
    centre = smooth((.37-a)/.19)
    torso = bump(y,1.12,.13)
    belt = bump(y,.92,.16)
    skirt = bump(y,.69,.155)
    width = chest*torso+waist*belt+.48*waist*skirt + f*(.13*skirt-.17*belt-.06*torso)
    out = v.copy()
    out[:,0] += x*upper*(width*centre+(shoulder-.083*f)*(1-centre)*smooth((.59-a)/.22))
    out[:,2] += z*upper*(depth-.095*f*belt)*centre
    out[:,2] += f*.054*bump(y,1.105,.078)*smooth(z/.07)*smooth((.22-a)/.095)
    out[:,1] -= .055*f*skirt*smooth((.79-y)/.16)*smooth((y-.4)/.16)
    return out


def sculpt(v, frame, expression):
    x,y,z = v.T
    a = abs(x)
    f = [0,1,.5][frame]
    mask = smooth((.21-a)/.07) * smooth((z-.045)/.07)
    jaw = bump(y,1.346,.089)*mask
    nose = bump(y,1.438,.04)*smooth((z-.194)/.055)
    brow = bump(y,1.547,.022)*mask
    mouth = bump(y,1.378,.037)*mask
    smile = [.0,1.,.73,-.12,.51][expression]
    out = v.copy()
    out[:,0] *= 1 + ([-.01,-.02,.12,.15,-.08][expression]-.125*f)*jaw
    out[:,2] -= (.016*f+[0,.006,.003,-.009,.008][expression])*nose
    out[:,1] += .009*f*jaw
    out[:,1] += (.025*smile+.007*f)*smooth(a/.068)*mouth
    out[:,1] += (.008*f+.016*smile)*brow*(1-1.1*smooth(a/.14))
    out[:,2] += [.0,.009,.017,-.005,0][expression]*bump(y,1.435,.05)*bump(a,.112,.045)*mask
    if expression == 4:
        ears = smooth((a-.172)/.065)*bump(y,1.49,.051)*smooth((.05-z)/.02)
        out[:,0] += np.sign(x)*.105*ears
        out[:,1] += .095*ears
    return out


def variants(source, name, count, shape):
    attrs = source['attributes']
    v = read(attrs['POSITION'])
    triangles = read(source['indices']).reshape(-1,3)
    index = store(triangles.reshape(-1,1),5123)
    common = {k:store(read(attrs[k]),5121 if k=='JOINTS_0' else 5126)
              for k in ['JOINTS_0','WEIGHTS_0','TEXCOORD_0']}
    normals = read(attrs['NORMAL'])
    for frame in range(3):
        for style in range(count):
            if frame==style==0:
                continue
            new = shape(v,frame,style)
            # Transport the painted normals through the local deformation.
            jac = np.stack([(shape(v+delta,frame,style)-shape(v-delta,frame,style))/.0002
                            for delta in np.eye(3)*.0001],axis=1)
            n = np.linalg.solve(jac,normals[...,None])[...,0]
            n /= np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-6)
            add(f'{name}{frame}_{style}',dict(common,POSITION=store(new,bounds=True),NORMAL=store(n)),index)


# Hand-shaped tapered locks, braids and accessories. Red is strand value,
# green selects the inlay material in hero_locks.gdshader.
class Ornament:
    def __init__(self):
        self.vertices, self.faces, self.colors = [], [], []

    def sweep(self, path, width, thick=.7, color=0, shade=1., axis=(0,0,1), sides=9):
        p = np.array(path,float)
        # Interpolate Catmull-Rom positions and radii at the half steps.
        controls = np.column_stack((p,np.broadcast_to(width,len(p))))
        sample = []
        for i in range(len(p)-1):
            a,b,c,d = controls[[max(i-1,0),i,i+1,min(i+2,len(p)-1)]]
            sample.extend((b,(9*b+9*c-a-d)/16))
        rings = np.array(sample+[controls[-1]])
        start = len(self.vertices)
        n = np.array(axis,float)
        for j,r in enumerate(rings):
            t = rings[min(j+1,len(rings)-1),:3]-rings[max(0,j-1),:3]
            t /= np.linalg.norm(t)
            q = np.cross(n,t)
            if np.linalg.norm(q)<.00001:
                q = np.cross([1,0,0],t)
            q /= np.linalg.norm(q)
            n = np.cross(t,q)
            for i in range(sides):
                theta = math.tau*i/sides
                w = max(.00035,r[3])
                self.vertices.append(r[:3]+w*(math.cos(theta)*q+math.sin(theta)*n*thick))
                value = shade*(.70+.18*math.sin(theta)+.115*math.cos(3*theta+.6))
                self.colors.append([min(1.,value),color/5,0])
                if j:
                    u = start+j*sides+i
                    v = start+j*sides+(i+1)%sides
                    self.faces.extend([(u-sides,v-sides,v),(u-sides,v,u)])
        end = len(self.vertices)-sides
        for i in range(1,sides-1):
            self.faces.extend([(start,start+i+1,start+i),(end,end+i,end+i+1)])

    def orb(self,center,size,color=0,shade=1.):
        x,y,z = center
        a,b,c = size
        angles = np.linspace(-math.pi/2,math.pi/2,7)
        self.sweep([(x,y+b*math.sin(t),z) for t in angles],a*np.cos(angles),c/a,color,shade,sides=12)

    def export(self,name):
        points = np.array(self.vertices)
        f = np.array(self.faces)
        tri = points[f]
        cross = np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        n = np.zeros_like(points)
        for i in range(3):
            np.add.at(n,f[:,i],cross)
        n /= np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-9)
        count = len(points)
        add(name,dict(POSITION=store(points,bounds=True),NORMAL=store(n),COLOR_0=store(self.colors),
                      JOINTS_0=store(np.tile([head,0,0,0],(count,1)),5121),
                      WEIGHTS_0=store(np.tile([1,0,0,0],(count,1)))),store(f.reshape(-1,1),5123))


def hairstyle(style):
    o = Ornament()
    # Close the open back of the original head at the exact hairline.
    cap = read(hair['attributes']['POSITION']).copy()
    x,y,z = cap.T
    mask = smooth((y-1.57)/.12)
    cap[:,0] = x*(1-.28*mask)+.028*mask
    cap[:,1] = y-.079*mask*smooth((y-1.6)/.28)
    cap[:,2] = z*(1-.105*mask) - .042*smooth((z-.14)/.07)*mask
    o.vertices.extend(cap)
    o.colors.extend([[.72+(.10*math.cos(float(t)*85)),0,0] for t in x])
    o.faces.extend(read(hair['indices']).reshape(-1,3))
    for s in [-1,1]:
        def strand(path,width,**kw):
            o.sweep([(s*x,y,z) for x,y,z in path],width,**kw)
        # A pair of swept temple locks frames the eyes.
        long = style in [1,3,5]
        strand([(.037,1.787,.017),(.105,1.742,.135),(.174,1.627,.131),
                (.172,1.50,.107),(.145,1.34 if long else 1.447,.127)],
               [.042,.072,.054,.03,.001],shade=1.09)
        if style in [1,3,5]:
            strand([(.035,1.77,.066),(.099,1.70,.167),(.146,1.625,.186),(.194,1.60,.14)],
                   [.05,.067,.039,.001],thick=.56,shade=1.24)
        if style == 3:
            o.orb((s*.193,1.754,-.087),(.12,.125,.127))
            for j in range(4):
                t = j*.039
                strand([(.097,1.753,-.12+t),(.147,1.845,-.16+t),(.239,1.846,-.164+t),
                        (.29,1.754,-.148+t),(.247,1.672,-.114+t)], [.021,.04,.038,.03,.011],
                       axis=(1,0,0),shade=.94+.09*j)
            strand([(.152,1.693,.044),(.207,1.72,.045)],.022,color=1)
            o.orb((s*.211,1.725,.055),(.024,.024,.016),2)
        if style==5:
            for j in range(7):
                xx=.202+(-1)**j*.018
                yy=1.448-j*.043
                strand([(xx-.023,yy+.055,.009),(xx,yy,.041),(xx+.024,yy-.051,.023)],
                       [.022,.05-.002*j,.023],shade=1.15-j*.045)
            strand([(.203,1.175,.035),(.20,1.138,.04)],.038,color=1)
            strand([(.20,1.14,.04),(.205,1.096,.056),(.232,1.036,.084)],[.02,.041,.001])
    # Rear fan of overlapping locks, longer on the bob.
    for j in range(-5,6):
        a = j*.31
        direction = np.array([math.sin(a),0,-math.cos(a)])
        out = direction.copy()
        q = .027*math.cos(2*j)
        path = [direction*r+[0,y,0] for y,r in [(1.785,.032),(1.72,.166),(1.56,.214),
                 (1.41,.2),(1.23+q if style==1 else 1.328+q,.249 if style==1 else .146)]]
        o.sweep(path,[.027,.058,.060,.055,.003],axis=out,shade=.95+.1*math.sin(4*j))
    if style in [2,4]:
        for j in range(-3,4):
            x = j*.046
            o.sweep([(x*.8,1.625,.171-.009*j*j),(x,1.76,.152),(x,1.821,.014),
                     (x*.74,1.79,-.116),(x*.4,1.751,-.186)],
                    [.013,.054,.055,.046,.006],axis=(0,1,0),shade=1.04+.04*j)
    if style == 2:
        o.sweep([(0,1.754,-.103),(0,1.835,-.195)],.099,1.,1)
        for j in range(-3,4):
            x = j*.037
            o.sweep([(x*.4,1.811,-.176),(x*.76,1.866,-.30),(x,1.77,-.404),
                     (x*.95+.028,1.545,-.436),(x*.8+.105,1.338+.023*j,-.497)],
                    [.043,.061,.071,.058,.003],axis=(0,1,0),shade=1+.07*j)
    if style == 4:
        for i in range(7):
            x=(i-3)*.048
            o.sweep([(x,1.67,.06),(x*1.09,1.8,.042),(x*1.49+.035,1.98-abs(x)*.81,-.061+.04*math.sin(i))],
                    [.055,.073,.001],thick=1.45,shade=1.+.14*math.cos(i))
    if style in [1,3,5]:
        # Side part and a short swoop across the forehead.
        for j in range(3):
            x=j*.035
            o.sweep([(.063,1.76,.058-x),(.023,1.727+x,.164-x),(-.066,1.658+x,.207-x*.25),
                     (-.162,1.607+x,.163),(-.192,1.568+x,.099)],
                    [.035,.051,.041,.029,.001],shade=1.06+j*.1)
    o.sweep([(.046,1.725,.147),(.018,1.683,.206),(-.012,1.635,.226),
             (-.056,1.598,.222),(-.089,1.594,.204)],
            [.035,.041,.035,.021,.0005],thick=.57,shade=1.06)
    o.export('Hair'+str(style))


def accessory(i):
    o=Ornament()
    for s in [-1,1]:
        if i==1:
            t=np.linspace(0,math.tau,21)
            o.sweep([(s*(.092+.062*math.cos(a)),1.494+.056*math.sin(a),.207-.027*math.cos(a)) for a in t],.006,1.,1,sides=6)
            o.sweep([(s*.153,1.50,.18),(s*.184,1.495,.041),(s*.206,1.47,-.02)],.005,1.,1,axis=(0,1,0))
        if i==3:
            o.sweep([(0,1.397,.222),(s*.026,1.405,.221),(s*.075,1.38,.20),
                     (s*.109,1.382,.17),(s*.124,1.414,.161)],[.014,.026,.016,.009,.0004])
        if i==4:
            for j in range(4):
                x=.022+j*.035
                o.sweep([(s*x,1.376,.161-.015*j),(s*x,1.333+.021*j,.198-.023*j),
                         (s*x*.62,1.203+.032*j,.157-.016*j)], [.015,.048,.001],shade=.97+.06*j)
            o.sweep([(s*.155,1.465,.059),(s*.131,1.362,.121),(s*.105,1.29,.129)],
                    [.014,.043,.005])
    if i==1:
        o.sweep([(-.034,1.503,.233),(0,1.517,.244),(.034,1.503,.233)],.006,1.,1)
    if i==2:
        o.sweep([(-.194,1.501,-.02),(-.155,1.524,.144),(-.072,1.516,.208),
                 (0,1.552,.22),(.165,1.666,.161)],.012,.35,3)
        o.orb((-.092,1.492,.176),(.074,.057,.036),3)
        o.orb((-.092,1.492,.213),(.019,.019,.005),1)
    o.export('Extra'+str(i))


if __name__ == '__main__':
    skin['inverseBindMatrices'] = store(read(skin['inverseBindMatrices']))
    variants(body,'Coat',4,tailor)
    variants(face,'Face',5,sculpt)
    for i in range(1,6):
        hairstyle(i)
    for i in range(1,5):
        accessory(i)
    doc['buffers']=[dict(byteLength=len(buf))]
    write_glb(ROOT/'hero_styles.glb',doc,bytes(buf))
    print(len(doc['meshes']),'pieces',len(buf),'bytes')
