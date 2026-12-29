"""Decide where the plants of tools/build_marsh_flora.py stand.

python3 tools/plant_marsh.py, then tools/reedwater_fields.py for their shade.
Most of the marsh stays open ground. Plants gather in themed thickets away
from roads, clearings, bridges, portals and the monster spots of the test
world; reeds follow the water and a thin scatter covers the meadows.
Writes assets/worlds/wetlands/marsh_flora.json: plant -> [x,y,z,turn,size,
light,warmth,phase] and art/wetlands/thickets.json for the ground shade.
"""
import json
import re
import struct
from pathlib import Path
import numpy as np
from scipy import ndimage
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree

root = Path(__file__).resolve().parents[1]
folder = root/'assets/worlds/wetlands'
rng = np.random.default_rng(4242)
rand = rng.uniform


def model(path):
    with path.open('rb') as f:
        f.seek(12)
        size,_ = struct.unpack('<II',f.read(8))
        data = json.loads(f.read(size))
        start = f.tell()+8

    def points(name):
        mesh = next(m for m in data['meshes'] if m['name']==name)
        a = data['accessors'][mesh['primitives'][0]['attributes']['POSITION']]
        view = data['bufferViews'][a['bufferView']]
        return np.array(np.memmap(path,mode='r',dtype='<f4',offset=start+view.get('byteOffset',0)+a.get('byteOffset',0),shape=(a['count'],3)))
    return points,[m['name'] for m in data['meshes']]


land,_ = model(folder/'living_wetlands.glb')
kit,names = model(folder/'marsh_flora.glb')
reach = {n:float(np.percentile(np.hypot(*kit(n)[:,[0,2]].T),93)) for n in names}
ground = land('SM_Ground')[:216479]
height_at = LinearNDInterpolator(ground[:,::2],ground[:,1])

# Distances in metres on a half-metre grid.
N = 512
axis = (np.arange(N)+.5)/2-128
X,Z = np.meshgrid(axis,axis)
bank = np.load(root/'art/wetlands/banks.npz')
zoom = lambda a: ndimage.zoom(a,N/len(a),order=1)
dry = -zoom(bank['shore'])
road = ndimage.distance_transform_edt(zoom(bank['road'])<.52)/2
layout = json.loads((root/'art/wetlands/roads.json').read_text())
lines = np.vstack([np.vstack([np.linspace(a,b,8) for a,b in zip(r,r[1:])]) for r in layout['roads'].values()])
road = np.minimum(road,np.maximum(0,cKDTree(lines).query(np.stack([X,Z],-1))[0]-1.2))
free = np.minimum(road-.7,dry-.9)
# The land ends in a ragged rim; nothing may hang over the void.
solid = cKDTree(ground[:,::2]).query(np.stack([X,Z],-1))[0]<.8
inland = ndimage.distance_transform_edt(np.pad(solid,1))[1:-1,1:-1]/2
free = np.minimum(free,inland-1.6)
dry = np.where(inland>.8,dry,-9.)
wide = np.full((N,N),99.)      # for tall plants only


def keep(x,z,r,grid=None):
    grid = free if grid is None else grid
    np.minimum(grid,np.hypot(X-x,Z-z)-r,out=grid)


for x,z,r in layout['clearings']:
    keep(x,z,r)
keep(0,0,11); keep(-13.3,-11,8.5)          # start and the great flower
keep(83,-57,13.5); keep(66,-46,6)          # Hollow Court and its steps
keep(77,31,7)                              # sluice
for row in re.findall(r'\[Vector2\((.+?),(.+?)\),Vector2\((.+?),(.+?)\)',(root/'scripts/wetland_spans.gd').read_text()):
    a,b = np.array(row,float).reshape(2,2)
    along = (b-a)/np.hypot(*(b-a))
    for t in np.linspace(-.1,1.1,14):
        p = a+(b-a)*t
        keep(*p,3.2)
    keep(*(a-along*3),4.5); keep(*(b+along*3),4.5)
for portal in re.findall(r'"region"\s*:\s*"wetlands".*?\}',(root/'data/road_portals.json').read_text(),re.S):
    m = re.search(r'"(?:site|position|at)"\s*:\s*\[([^\]]+)\]',portal)
    if m:
        v = [float(k) for k in m[1].split(',')]
        keep(v[0],v[-1],5)
props = land('SM_Props')
props = props[props[:,1]>np.nan_to_num(height_at(props[:,::2]),nan=99)+.3]
free = np.minimum(free,cKDTree(props[:,::2]).query(np.stack([X,Z],-1))[0]-.7)
for spots in json.loads((root/'backend_v2/tests/world-edits/wetlands.json').read_text())['sites'].values():
    for s in spots:
        keep(s[0],s[1],2.4,wide)


def at(grid,x,z):
    i = np.clip(((np.array([z,x])+128)*2).astype(int),0,N-1)
    return grid[i[0],i[1]]


def noise(scale,seed):
    n = ndimage.gaussian_filter(np.random.default_rng(seed).normal(size=(N,N)),scale*2)
    return n/n.std()


rows = {n:[] for n in names}
taken = []          # x, z, radius of everything with a body


def put(kind,x,z,size,squeeze=.62,tall=False,variant=None,limit=0.):
    variants = [n for n in names if n.rsplit('_',1)[0]==kind]
    name = variants[rng.integers(len(variants)) if variant is None else variant]
    r = reach[name]*size*squeeze
    if at(free,x,z)<limit or (tall and at(wide,x,z)<0):
        return False
    if taken:
        t = np.array(taken[-900:])
        if (np.hypot(t[:,0]-x,t[:,1]-z)<(t[:,2]+r)).any():
            return False
    y = float(height_at(x,z))
    if not np.isfinite(y):
        return False
    taken.append((x,z,r))
    add(name,x,y,z,size)
    return True


def add(name,x,y,z,size):
    if not np.isfinite(y) or at(inland,x,z)<.8:
        return
    rows[name].append([round(float(k),3) for k in (x,y-.03,z,rand(0,2*np.pi),size,rand(.2,.85),rand(0,.8)**2,rand(0,1))])


def spray(kinds,x,z,inner,outer,count,sizes,**more):
    done = 0
    for _ in range(count*7):
        if done>=count:
            break
        a = rand(0,2*np.pi); r = inner+(outer-inner)*rand(0,1)**.7
        done += put(kinds[rng.integers(len(kinds))],x+r*np.cos(a),z+r*np.sin(a),rand(*sizes),**more)


THEMES = {   # tall anchors, their companions
    'tooth':(['fangleaf'],['broadleaf','fern','boulder','thornhusk']),
    'watch':(['watcher'],['eyebulb','broadleaf','bones','fern']),
    'feeler':(['anemone'],['lanternpod','mushrooms','fern','broadleaf']),
    'lotus':(['heartlotus'],['broadleaf','lanternpod','fern','eyebulb']),
    'stone':(['boulder'],['mushrooms','fern','thornhusk','broadleaf']),
    'mixed':(['fangleaf','anemone','watcher'],['heartlotus','boulder','lanternpod','broadleaf','fern']),
}
mood = noise(17,3)
order = rng.permutation(np.argwhere(free>1.6))
thickets = []
area = 0.
for i,j in order:
    x,z = axis[j]+rand(-.25,.25),axis[i]+rand(-.25,.25)
    edge = np.hypot(x,z)>112
    R = min(rand(3.4,7.2) if not edge else rand(5,8),free[i,j]*1.05)
    if R<2 or (thickets and min(np.hypot(x-t[0],z-t[1])-t[2] for t in thickets)<R+(2.2 if edge else rand(4.5,8))):
        continue
    m = at(mood,x,z)+rand(-.6,.6)
    theme = list(THEMES)[int(np.clip(np.interp(m,[-1.6,-.8,-.2,.35,.9,1.7],range(6)),0,5.99))]
    thickets.append((round(float(x),2),round(float(z),2),round(float(R),2),theme))
    tall,friends = THEMES[theme]
    n = max(1,int(round(R*R*.12)))
    rock = theme=='stone'
    put(tall[rng.integers(len(tall))],x,z,rand(1.2,1.5),tall=True,squeeze=.45)
    add('rootweb_0',x,float(height_at(x,z)),z,min(.95,R/4.6))
    spray(tall,x,z,1.0,R*.72,n,(.85,1.3),tall=True,squeeze=.44)
    spray(friends,x,z,.8,R,int(R*R*.36),(.8,1.25),squeeze=.42)
    spray(['broadleaf','fern'],x,z,R*.45,R*1.05,int(R*R*.42),(.6,1.1),squeeze=.36)
    spray(['grass','grass','sprigs'],x,z,R*.55,R*1.3,int(R*R*.45),(1.,1.5),squeeze=.35)

# Reeds along the water, in beds with gaps.
bed = noise(4,5)
shoreline = rng.permutation(np.argwhere((dry>-.55)&(dry<.75)&(bed>.15)&(road>2)))
stood = []
for i,j in shoreline:
    x,z = axis[j]+rand(-.25,.25),axis[i]+rand(-.25,.25)
    if any((x-a)**2+(z-b)**2<1.05 for a,b in stood[-260:]) or (np.hypot(x,z)<9):
        continue
    y = float(height_at(x,z))
    if np.isfinite(y) and y>-.55:
        stood.append((x,z))
if stood:
    decks = np.array([np.array(r,float).reshape(2,2) for r in re.findall(r'\[Vector2\((.+?),(.+?)\),Vector2\((.+?),(.+?)\)',(root/'scripts/wetland_spans.gd').read_text())])
    pts = np.vstack([a+(b-a)*np.linspace(-.25,1.25,40)[:,None] for a,b in decks])
    tree = cKDTree(pts)
    got = cKDTree(np.array(stood))
    gone = set()
    for k,p in enumerate(stood):
        if k in gone or tree.query(p)[0]<3.4:
            continue
        gone.update(o for o in got.query_ball_point(p,.95) if o!=k)
        add(f'reeds_{rng.integers(2)}',p[0],float(height_at(*p)),p[1],rand(.72,1.12))

# The meadows: tufts in loose drifts, flowers, now and then a stone or bone.
drift = noise(3,8); bloom = noise(5,9)
soft = np.minimum(road-.15,dry-.35)
soft = np.minimum(soft,np.hypot(X,Z)-5)
soft = np.minimum(soft,np.hypot(X-83,Z+57)-11)
for t in np.linspace(0,1,12):      # the court's stair
    soft = np.minimum(soft,np.hypot(X-83+22*t,Z+57-14*t)-4.6)
for i,j in rng.permutation(np.argwhere(soft>0))[::3]:
    if rand(0,1)>.115*np.clip(1+.9*drift[i,j],0,3):
        continue
    x,z = axis[j]+rand(-.25,.25),axis[i]+rand(-.25,.25)
    kind = 'sprigs' if bloom[i,j]>.9 and rand(0,1)<.5 else 'grass'
    v = rng.integers(3) if kind=='grass' else int(np.clip((at(mood,x,z)+1.2)*1.2,0,2))
    y = float(height_at(x,z))
    if np.isfinite(y):
        add(f'{kind}_{v}',x,y,z,rand(.9,1.5))
for i,j in rng.permutation(np.argwhere(free>.9))[:900]:
    x,z = axis[j],axis[i]
    roll = rand(0,1)
    put('boulder' if roll<.25 else 'fern' if roll<.55 else 'broadleaf' if roll<.75 else 'mushrooms' if roll<.86 else 'bones' if roll<.93 else 'thornhusk',
        x,z,rand(.5,.85),2.6,limit=.9)

(folder/'marsh_flora.json').write_text(json.dumps(rows,allow_nan=False,separators=(',',':')))
(root/'art/wetlands/thickets.json').write_text(json.dumps(thickets))
cover = sum(np.pi*t[2]**2 for t in thickets)/((dry>0).sum()/4)
print('thickets',len(thickets),'cover %.0f%% of the dry ground'%(cover*100),{k:sum(t[3]==k for t in thickets) for k in THEMES})
print('plants',sum(map(len,rows.values())),{k:len(v) for k,v in rows.items()})
