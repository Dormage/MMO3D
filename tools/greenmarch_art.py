"""Visual layer for tools/town_outskirts.py. All coordinates use Y up.
Keep decoration sampling independent of the authoritative terrain RNG.
"""
from math import sin, cos, pi, tau
import random

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter
from scipy.spatial import cKDTree

rng = random.Random(6811)
rand, pick = rng.uniform, rng.choice


def smooth_normals(v, f):
    a,b,c = v[f].transpose(1,0,2)
    n = np.zeros_like(v,dtype=float)
    normal = np.cross(b-a,c-a)
    for indices in f.T:
        np.add.at(n,indices,normal)
    return n/np.maximum(np.linalg.norm(n,axis=1)[:,None],1e-8)


def paint_field(root, items, paths, shore):
    # 5 texels/metre. Cart tracks follow the actual trail splines.
    size = 2048
    road = np.ones((size,size),dtype=bool)
    u,w = (np.array(paths)*5+size//2).astype(int).T
    road[w,u] = False
    tracks = gaussian_filter(distance_transform_edt(road),.85)/24
    shadow = np.zeros(road.shape,dtype='f')

    def stain(x,z,w,d,strength):
        i,j = int(x*5)+size//2,int(z*5)+size//2
        a,b = int(10*w)+1,int(10*d)+1
        if not (a<i<size-a and b<j<size-b):
            return
        y,x = np.ogrid[-b:b+1,-a:a+1]
        shadow[j-b:j+b+1,i-a:i+a+1] += strength*np.exp(-((x/(5*w))**2+(y/(5*d))**2))

    for name,x,_,z,h,r,_ in items:
        if name in ['Cherry','Oak','Fir']:
            stain(x,z,h*.42,h*.37,.56)
            stain(x,z,r*2,r*2,.72)
        elif r>0:
            stain(x,z,r*1.35,r*1.35,.86)
        elif name=='Wildflower':
            stain(x,z,.45,.45,.155)
    for x,z,w,d in [(-97,-8,2.1,2.4),(-86,-77,3.8,2.8),(-93,-6,.62,.62),
                    (-64,-5,2,.8),(95,73,4.2,3.5),(12,-91,1.4,.7),(18,-92,1.4,.7)]:
        stain(x,z,w,d,.58)
    for x,z,w,d in [(-101,-1,.49,.38),(-95,-2,.44,.33),(-99,-6.14,.36,.25),
                    (-95.07,-6.26,.36,.25),(-93,-6,.62,.56),
                    (98.4,72,.57,1.53),(95,75.5,1.52,.98),(95,73.25,1.78,.74),
                    (92.26,73.63,.37,.31),(97.74,73.63,.37,.31),
                    (-87.44,-74.81,.49,.32),(-84.56,-74.81,.49,.32),
                    (-82.9,-75.66,.57,.45),(-89.1,-75.66,.57,.45)]:
        stain(x,z,w,d,.84)
    # Feather sawdust and compacted earth beyond the timber skids.
    x,z = np.meshgrid(np.arange(-43,44)/5,np.arange(-43,44)/5)
    apron = ((abs(x)/4.96)**3+(abs(z)/3.83)**3)**(1/3)
    patch = tracks[1346:1433,1456:1543]
    np.minimum(patch,.29+.57*np.maximum(apron-.74,0),out=patch)
    # Footworn paths to the camp, the study table, and the beehives.
    for x,z,end_x,end_z in [(-97,10,-97,-5),(-65,1,-64,-5),(15,-84,15,-90),
                             (95,80,95,74),(-86,-69,-86,-75)]:
        for t in np.linspace(0,1,80):
            i,j = round((x+(end_x-x)*t)*5)+1024, round((z+(end_z-z)*t)*5)+1024
            y,u = np.ogrid[-12:13,-12:13]
            block = tracks[j-12:j+13,i-12:i+13]
            np.minimum(block, .27+np.hypot(y,u)/21, out=block)

    line = (np.arange(size)+.5-size/2)/5
    banks = np.empty_like(shadow)
    for j in range(0,size,32):
        x,z = np.meshgrid(line,line[j:j+32])
        banks[j:j+32] = .5+shore(np.c_[x.ravel(),z.ravel()]).reshape(x.shape)/16
    field = np.stack([tracks,shadow,banks],-1)
    Image.fromarray((np.clip(field,0,1)*255).astype('uint8')).save(root/'greenmarch_field.png')


def plant(items, height, roads, shore, ridge, outside):
    # All extra instances have radius zero. Group reeds, ferns and fallen
    # needles by habitat rather than scattering each species over the map.
    gen = np.random.default_rng(433)
    def scatter(name, points, lo, hi, water=False):
        levels = np.zeros(len(points)) if water else height(points)
        for (x,z),y in zip(points,levels):
            items.append([name,*np.round([x,y,z,rand(lo,hi),0,rand(0,tau)],3)])

    trunks = np.array([[x,z] for name,x,_,z,*_ in items if name in ['Oak','Fir','Cherry']])
    p = gen.uniform(-124,124,(26000,2))
    road = roads.query(p)[0]
    trunk = cKDTree(trunks).query(p)[0]
    ok = (outside(p)>1.3)&(ridge(p)<.1)&(shore(p)>1.1)
    clear = np.linalg.norm(p-[95,73],axis=1)>5
    scatter('Fern',p[ok&clear&(trunk>.6)&(trunk<1.92)&(road>3.1)],.65,1.5)
    scatter('Verge',p[ok&clear&(road>2.16)&(road<3.86)],.6,1.3)
    scatter('Scree',p[ok&clear&(road>1.3)&(road<2.42)],.3,.96)
    p = np.vstack([gen.uniform([70,0],[123,65],(3200,2)),gen.uniform([-41,50],[20,97],(2300,2))])
    bank = shore(p)
    clusters = np.sin(p[:,0]*.37+p[:,1]*.29)+np.cos(p[:,0]*.16-p[:,1]*.61)
    scatter('Rush',p[(bank>-.55)&(bank<1.)&(clusters>.2)],.55,1.25)
    scatter('Lily',p[(bank<-1)&(bank>-5)&(clusters>1.18)],.52,1.2,True)
    scatter('Scree',p[(bank>-.3)&(bank<2.1)&(clusters<.3)],1.05,2.1)
    p = gen.uniform([-124,-122],[-44,-67],(3700,2))
    cliff = ridge(p)
    # Break up the scree with exposed shelves and wind-stunted firs.
    # Stay above the walkable foothills and leave the climbing face clear.
    ledge = (cliff>2.7)&(cliff<28)&(np.linalg.norm(p-[-86,-78],axis=1)>6)
    folds = np.sin(p[:,0]*.32+p[:,1]*.19)+np.cos(p[:,1]*.47)
    scatter('Crag',p[ledge&(folds>-.56)][::11],.85,3.2)
    scatter('Fir',p[ledge&(cliff<19)&(folds<-.25)][::8],2.65,7.2)
    scatter('Scree',p[(cliff>.1)&(cliff<2.2)],1.6,3)


def rgb(code):
    return np.array(list(bytes.fromhex(code)))/255 if isinstance(code,str) else np.asarray(code)


def vec(x=0,y=0,z=0):
    return np.array([x,y,z],dtype=float)


def radial(a,r,y=0):
    return vec(r*sin(a),y,r*cos(a))


class Model:
    def __init__(self):
        self.v, self.f, self.c = [],[],[]

    def emit(self, mesh, name):
        mesh(name,self.v,self.f,self.c)

    def poly(self,pts,col):
        start = len(self.v)
        self.v.extend(pts)
        self.c.extend([rgb(col)]*len(pts))
        for i in range(2,len(pts)):
            self.f.append((start,start+i-1,start+i))

    def rings(self,rows,n,angle=0,jitter=0):
        for j,(center,r,c) in enumerate(rows):
            start = len(self.v)
            for i in range(n):
                a = angle+tau*i/n
                tip = radial(a,rand(1-jitter,1+jitter),rand(-jitter,jitter)*.48)
                self.v.append(center+tip*r)
                self.c.append(rgb(c)*rand(.89,1.08))
                if j:
                    u,b = start+i,start+(i+1)%n
                    self.f.extend([(u-n,b-n,u),(b-n,b,u)])

    def stem(self,a,b,r,c,tip=None,n=5):
        a,b = np.array(a),np.array(b)
        w = b-a
        w /= np.linalg.norm(w)
        u = np.cross(w, vec(1) if abs(w[0])<.9 else vec(0,0,1))
        u /= np.linalg.norm(u)
        v = np.cross(w,u)
        start = len(self.v)
        for j,(point,radius) in enumerate([(a,r),(b,r if tip is None else tip)]):
            for i in range(n):
                angle = tau*i/n
                self.v.append(point+radius*(u*cos(angle)+v*sin(angle)))
                self.c.append(rgb(c)*(.78+.22*j)*rand(.86,1.14))
                if j:
                    k,l = start+i,start+(i+1)%n
                    self.f.extend([(k,l,k+n),(l,l+n,k+n)])
        self.poly(self.v[-n:],c)

    def lump(self,p,r,color,n=7):
        c = rgb(color)
        r = np.broadcast_to(r,3)
        self.rings([(p-vec(0,r[1]),r*.05,c*.51),(p-vec(0,r[1]*.27),r*.96,c*.79),
                    (p+vec(0,r[1]*.53),r*.86,c),(p+vec(0,r[1]),r*.035,c*1.14)],n,rand(0,6),.24)

    def tuft(self,p,count,r,h,low,high):
        for i in range(count):
            a = i*2.4
            base = p+radial(a,rand(0,r),-.045)
            tip = base+radial(a,rand(.05,.46)*h,rand(.48,1.13)*h)
            w = radial(a+1.57,h*rand(.04,.13))
            self.poly([base-w,base+w,tip],low)
            self.c[-1] = rgb(high)*rand(.81,1.2)


def tree(name):
    m = Model()
    pine = name=='Fir'
    bark = '674332' if pine else '794736'
    r = .041 if pine else .056
    m.rings([(vec(0,-.08),r*1.4,'291827'),(vec(0,.11),r,bark),
             (vec(0,.43),r*.76,'492632'),(vec(.02,.85),r*.2,'432730')],9,jitter=.14)
    for i in range(5):
        m.stem(vec(0,.11),radial(i*2.4,r*2.7,-.02),r*.61,bark,.007,4)
    if pine:
        # Drooping boughs overlap the shaded inner skirt, with raised tips.
        for j in range(7):
            y = .2+j*.103
            r = .222-j*.021
            color = rgb(pick(['397052','326a55','467954']))*(.77+.062*j)
            m.rings([(vec(0,y+.021),r*.1,'172f32'),(vec(0,y),r*.83,color*.8),
                     (vec(0,y+.21),.004,color*1.2)],8,j*.85,.17)
            for i in range(10-j):
                a = j*1.8+i*tau/(10-j)
                tip = radial(a,r*rand(.89,1.22),y+rand(-.048,-.011))
                base = radial(a,.018,y+.15)
                w = radial(a+1.57,r*.41)
                mid = (base+tip)*.5
                peak = mid+vec(0,.039)
                for side in [-1,1]:
                    edge = mid+side*w-vec(0,.032)
                    pigment = color*rand(.81,1.16)
                    m.poly([base,edge,peak],pigment)
                    m.poly([peak,edge,tip],pigment*1.04)
                    m.c[-1] *= 1.28
    else:
        cherry = name=='Cherry'
        for i in range(10):
            a = i*2.4
            r = rand(.19,.32) if i<8 else .071
            center = radial(a,r,.57+i*.044)
            elbow = radial(a,r*.78,center[1]-.17)
            m.stem(vec(0,.29+i*.018),elbow,.025,bark,.017)
            m.stem(elbow,center,.017,bark,.009)
            base = rgb('ed91b0' if cherry else '7d9d41')*rand(.84,1.09)
            m.lump(center,vec(.192,.149,.174),base)
            for j in range(4):
                p = center + radial(a+j*1.6,.147,rand(-.059,.087))
                m.lump(p,rand(.066,.113),base*rand(.89,1.24),5)
            for j in range(12):
                p = center + radial(j*2.4,.175,rand(.016,.14))
                w = radial(j,.033)
                m.poly([p-w,p+radial(j+1.57,.049,.024),p+w,p-vec(0,.042)],base*1.32)
    return m


def models(mesh):
    for name in ['Fir','Cherry','Oak']:
        tree(name).emit(mesh,name)
    for name in ['Granite','Crag','Scree']:
        m = Model()
        if name=='Crag':
            for j in range(3):
                p = radial(j*2.4,.4)
                y = [1.32,.46,.74][j]
                m.rings([(p-vec(0,1.5),.7,'343039'),(p,.62,'5d5962'),
                         (p+vec(.24,y),.43,'716e69'),(p+vec(.48,y+.38),.008,'9e9c92')],6,j,.19)
        elif name=='Granite':
            m.lump(vec(0,.155),vec(.92,.74,.77),'85817c')
            for j in range(5):
                m.lump(radial(j*2.4,.7),rand(.18,.42),pick(['928d7c','67636a','777a58']),6)
        else:
            for j in range(6):
                p = radial(j*2.4,rand(.09,.49))
                r = rand(.055,.185)
                m.lump(p,vec(r,r*.54,r*.85),pick(['b6a086','988d7e','746d67','cbb990']),4)
        # Split the planes for sculpted edges.
        v = np.array(m.v)[m.f].reshape(-1,3)
        mesh(name,v,np.arange(len(v)).reshape(-1,3),np.array(m.c)[m.f].reshape(-1,3))
    for name in ['Bloom','Wildflower','Fern','Verge','Rush','Lily']:
        m = Model()
        if name in ['Bloom','Wildflower']:
            for i in range(4):
                p = radial(i*2.4,rand(.21,.56))
                m.tuft(p,6,.12,.27,'395b34','aecc59')
                if name=='Bloom' and i>1:
                    continue
                q = p+radial(i,.08,rand(.25,.48))
                col = ['fc737e','9971d2','ffbd32','fff4c2'][i] if name=='Wildflower' else ['fff1c1','efad2d'][i]
                m.poly([p-vec(.011),p+vec(.011),q],'618338')
                for j in range(5):
                    a=j*tau/5
                    mid = q+radial(a,.052,.018)
                    w = radial(a+1.57,.031)
                    m.poly([q,mid-w,q+radial(a,.10,.03),mid+w],col)
                m.poly([q+radial(j*tau/5,.035,.017) for j in range(5)],'f59515')
        elif name=='Verge':
            for j in range(6):
                m.tuft(radial(j*2.4,.53),8,.18,rand(.17,.36),'426436','cec76b')
        elif name=='Fern':
            for j in range(9):
                a = j*2.4
                p = vec(0,-.04)
                w = radial(a+1.57,.106)
                for k in range(1,6):
                    t = k/5
                    q = radial(a,t*.55,.39*sin(2.42*t))
                    for sign in [-1,1]:
                        m.poly([p,q,(p+q)/2+sign*w*(1-t*.53)+radial(a,.04)],rgb('82ad44')*(.56+.51*t))
                    p=q
        elif name=='Rush':
            m.tuft(vec(),44,.45,.85,'295047','afbf51')
            for i in range(6):
                p = radial(i*2.4,rand(.15,.43))
                q = p+vec(.07,rand(.54,1.09))
                m.stem(p,q,.014,'798438',.011,3)
                m.stem(q,q+vec(.02,.18),.034,'903d22',.022,4)
        else:
            for j in range(6):
                p=radial(j*2.4,rand(.14,.66),.016+j*.004)
                for i in range(9):
                    m.poly([p,p+radial(i*.63,.187,.013),p+radial((i+1)*.63,.18,.013)],pick(['4a9054','76a646','599344']))
            for j in range(12):
                a=j*2.4
                w=radial(a+1.57,.062)
                m.poly([p-w,p+w,p+radial(a,.145,.096+.062*(j%2))],pick(['ffb9cf','fff0df']))
        m.emit(mesh,name)


def landmarks(mesh,height):
    """Short-range detail. Group the static decoration per site, not per prop."""
    def install(site):
        for model, tag in [(m,'Carved'),(light,'Wick'),(fabric,'Silk'),(insects,'Hive')]:
            if model.v:
                model.emit(mesh,'Landmark_'+tag+'_'+site)
                model.__init__()

    def beam(a,b,width,h,color):
        a,b = np.array(a),np.array(b)
        w = np.cross(b-a,vec(0,1))
        w *= width*.5/np.linalg.norm(w)
        u = vec(0,h*.5)
        for side in (-1,1):
            m.poly([a-u+w*side,b-u+w*side,b+u+w*side,a+u+w*side],rgb(color)*.84)
        for end in (a,b):
            m.poly([end+w-u,end+w+u,end-w+u,end-w-u],rgb(color)*.66)
        m.poly([a-w+u,a+w+u,b+w+u,b-w+u],color)

    def lamp(p):
        for y,r,h,c in [(0,.14,.065,iron),(.27,.148,.055,iron),(.315,.12,.07,brass)]:
            m.stem(p+vec(0,y),p+vec(0,y+h),r,c,r*.52 if y>.3 else r,6)
        for j in range(4):
            q=p+radial(j*1.57,.108)
            m.stem(q,q+vec(0,.27),.014,iron)
        light.lump(p+vec(0,.16),vec(.108,.151,.108),'ffae35',6)

    def post(p,h=1.28):
        top = p+vec(.02,h)
        m.stem(p-vec(0,.1),top,.079,wood,.066,6)
        for i in [0,.16]:
            m.stem(top-vec(0,.08+i),top-vec(0,.04+i),.08,brass)
        lamp(top)

    def loop(p,r,turns):
        for j in range(turns*18):
            def knot(i):
                return p+radial(i*tau/18,r+.014*sin(i*.55),.003*i)
            m.stem(knot(j),knot(j+1),.027,'c68540',n=4)

    def line(a,b,n,drop,colors):
        a,b=np.array(a),np.array(b)
        def at(t):
            return a+(b-a)*t-vec(0,sin(t*pi)*drop)
        for i in range(n):
            m.stem(at(i/n),at((i+1)/n),.016,'513128',n=3)
            left,right=at((i+.14)/n),at((i+.86)/n)
            tip=(left+right)*.5+vec(.056,-rand(.29,.48),.13)
            fabric.poly([left,right,tip],colors[i%len(colors)])

    def stones(x,z,n,size):
        for i in range(n):
            p=vec(x+rand(-size,size),-.032,z+rand(-size,size))
            m.lump(p,vec(.16,.064,.125)*rand(.3,1),pick(['8b7765','69564f','b6906b']),5)

    m,light,fabric,insects=Model(),Model(),Model(),Model()
    iron,wood,brass='372d34','71432b','b28045'

    # Little survey camp. Cinders, charred logs, a trivet, and a patterned rug.
    center=vec(-93,0,-6)
    for i in range(11):
        m.lump(center+radial(i*tau/11,.49),vec(.155,.14,.151),pick(['716363','908577','635656']),6)
    for i in range(5):
        d=radial(i*2.4,.375)
        m.stem(center+d,center+vec(0,.22)-d*.54,.078,'331e20',n=7)
        light.lump(center+d*.49+vec(0,.26),vec(.112,rand(.19,.35),.116),pick(['ff741a','ffaf2b']))
    for i in range(3):
        m.stem(center+radial(i*tau/3,.66),center+vec(0,1.24),.03,wood)
    m.stem(center+vec(0,1.24),center+vec(0,.83),.016,iron)
    m.lump(center+vec(0,.711),vec(.22,.174,.22),iron)
    for j in range(24):
        z=-5.93+j*.09
        c=['86322c','c05d39','ffd480','542335','ca8c50','713342'][j%6] if j<6 or j>17 else 'a53729'
        beam((-98,.019,z),(-96,.019,z),.091,.02,c)
    for r,c in [(.69,'f0bf72'),(.50,'6d2939'),(.27,'d58c40')]:
        m.poly([vec(-97,.041-.01*r,-4.88)+radial(i*pi/2,r) for i in range(4)],c)
    post(vec(-99.06,0,-6.14),1.69)
    post(vec(-95.07,0,-6.26),1.69)
    line((-99,1.67,-6.15),(-95.07,1.67,-6.26),9,.21,['8d3135','dc9328','28665d'])
    loop(vec(-100,0,-4),.266,4)
    stones(-93,-6,32,1.08)
    install('Camp')

    # Climbing route, a pair of flaked ropes and two small survey cairns.
    anchors = []
    for side in (-1,1):
        def piton(t):
            return vec(-86+side*(1.13+.095*sin(t*.4)),.11+t*.354,-75.33-.023*t)
        anchors.append(piton(12))
        for i in range(13):
            m.stem(piton(i),piton(i+1),.024,'d76c28',n=5)
            if i%3==0:
                m.lump(piton(i),vec(.077,.095,.063),brass,5)
        m.stem(piton(12),piton(12)-vec(0,0,.84),.043,iron,n=6)
        loop(vec(-86+side*1.44,.02,-74.81),.31,5)
        p = vec(-86+side*3.1,0,-75.66)
        for j in range(5):
            m.lump(p+vec(rand(-.065,.065),.08+j*.211),vec(.41-j*.056,.164,.361-j*.047),'736b64')
        lamp(p+vec(0,1.06))
        stones(p[0],p[2],28,.89)
    line(*anchors,6,.22,['b03527','d69742','266e72','ece0b9'])
    for j in range(10):
        p=vec(-86+.37*sin(j*2.2),2.72+j*.304,-75.46-.18*max(0,j-4))
        m.lump(p,vec(.13,.075,.113),pick(['c57339','b8a795','96694f']),5)
    install('Ridge')

    # Honeycomb gold and cream pennants. Each little bee orbits its own centre.
    for x in [12,18]:
        z=-91 if x==12 else -92
        for sign in (-1,1):
            p=vec(x+sign*1.13,0,z-.46)
            post(p,1.88)
            for i in range(8):
                m.tuft(p+radial(2.4*i,.28),8,.12,rand(.21,.41),'395c2c','c7b832')
        line((x-1.11,1.8,z-.46),(x+1.11,1.8,z-.46),6,.18,['ffa528','fff0b4'])
        for j in range(15):
            p=vec(x+rand(-2.2,2.2),rand(.71,2.11),z+rand(.4,2.65))
            insects.stem(p-vec(.05),p+vec(.05),.042,'fdad22',.026,5)
            insects.stem(p-vec(.016),p+vec(.014),.044,'301712',n=5)
            for sign in (-1,1):
                insects.poly([p-vec(.04),p+vec(.034),p+vec(.01,.062,sign*.074)],'fff1cd')
    install('Orchard')

    # The student's folding blackboard and loose pages beneath the oak.
    for x in [-65.73,-64.54]:
        m.stem(vec(x,0,-5.5),vec(x,1.47,-5.91),.046,wood)
        m.stem(vec(x,0,-6.34),vec(x,1.47,-5.91),.042,wood)
    beam((-65.76,1.12,-5.85),(-64.5,1.12,-5.85),.061,.8,'204239')
    for y in [.72,1.54]:
        beam((-65.84,y,-5.85),(-64.42,y,-5.85),.1,.07,wood)
    for n,r in [(3,.27),(4,.172)]:
        for i in range(n):
            def ink(j):
                return vec(-65.13+r*sin(j*tau/n),1.088+r*cos(j*tau/n),-5.809)
            m.stem(ink(i),ink(i+1),.012,'f5edcb',n=4)
    for j in range(9):
        x,z=rand(-66.8,-64.2),rand(-4.7,-3.9)
        beam((x,.023,z),(x+.19,.023,z+rand(-.14,.14)),.137,.006,'efd5a2')
    lamp(vec(-65.53,.028,-4.92))
    install('Study')

    # Break up the sawmill's straight base with piles of chips and stacked planks.
    for i in range(170):
        x,z=rand(-4.86,4.86),rand(-2.9,3.98)
        if abs(x)<4.33 and z<3.19:
            continue
        p=vec(95+x,.009,73+z)
        m.poly([p,p+vec(.103,.015,.05),p+vec(.18,.014,-.049)],pick(['c88540','87522f','e6ba71']))
    for j in range(3):
        for i in range(3):
            x=98.28+i*.23
            beam((x,.076+j*.15,70.6),(x,.076+j*.15,72.77+rand(-.17,.23)),.218,.142,pick(['c68444','9e6033','da9d60']))
    for x in [92.26,97.74]:
        post(vec(x,0,73.63),1.55)
    loop(vec(98.34,0,75.21),.34,4)
    # Corner braces, a dark header and ivy soften the eaves.
    beam((92.57,2.52,73.47),(97.43,2.52,73.47),.154,.18,'75422b')
    for side in (-1,1):
        x=95+side*2.34
        m.stem(vec(x,.05,73.48),vec(x,2.54,73.48),.103,wood,n=6)
        m.stem(vec(x,1.85,73.48),vec(x-side*.67,2.49,73.48),.089,wood,n=4)
        for j in range(9):
            u=x-side*rand(-.31,1.)
            length=rand(.34,.89)
            for k in range(5):
                p=vec(u+.059*sin(k*1.3),2.66-k*length*.25,73.98+.04*cos(j))
                w=vec(.084,.04*sin(k),.035)
                m.poly([p-w,p+vec(0,.1),p+w,p-vec(0,.131)],pick(['4a722e','6b8736','95a53c']))
    for i in range(6):
        x=95+rand(-4.75,4.75)
        z=76.44+rand(-.34,.4)
        stones(x,z,11,.27)
    install('Mill')
