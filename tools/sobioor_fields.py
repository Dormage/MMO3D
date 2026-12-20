"""Bake the 256 m Sobioor terrain masks and collect anchors for build_sunfall.py."""
from pathlib import Path
import json
import struct
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd
from scipy.spatial import cKDTree

root = Path(__file__).resolve().parents[1]
folder = root/'assets/worlds/sobioor'
rng = np.random.default_rng(413)


def primitives():
    src = folder/'sobioor.glb'
    with src.open('rb') as f:
        f.seek(12)
        length, _ = struct.unpack('<II',f.read(8))
        doc = json.loads(f.read(length))
        offset = f.tell()+8

    def read(index, width):
        a = doc['accessors'][index]
        view = doc['bufferViews'][a['bufferView']]
        return np.memmap(src,mode='r',dtype={5126:'<f4',5125:'<u4',5123:'<u2'}[a['componentType']],
            offset=offset+view.get('byteOffset',0)+a.get('byteOffset',0),shape=(a['count'],width))

    for mesh in doc['meshes']:
        for primitive in mesh['primitives']:
            v = read(primitive['attributes']['POSITION'],3)
            yield mesh['name'],doc['materials'][primitive['material']]['name'],v,read(primitive['indices'],1).reshape(-1,3)


def save(name,*channels):
    tex = np.stack(channels,-1)
    Image.fromarray((np.clip(tex,0,1)*255).astype('uint8')).save(folder/(name+'.png'))


def level(x,z):
    ramp = np.clip((9-abs(x-42))/5,0,1)
    return 3*np.clip(np.minimum((x-9)/7,(-15-z)/(7+7*ramp)),0,1)


def field():
    size = 2048
    scale = size/256
    def layer(): return Image.new('L',(size,size))
    paths, paving, footprint, hot = [layer() for _ in range(4)]
    def line(width,pts):
        ImageDraw.Draw(paths).line([((x+128)*scale,(z+128)*scale) for x,z in pts],255,int(scale*width),joint='curve')
    # Preserve the north caravan road, then join the previously isolated
    # court, waypoint and houses with smaller wagon tracks.
    for width,points in [
        (5.6,[(-4,-63),(-4,-31),(-3,-16),(-4,1)]),
        (3.4,[(-4,-22),(-19,-20),(-24,-15),(-54,-15),(-55,-7)]),
        (3.8,[(-4,-3),(12,-1),(23,-3),(41,-5),(42,-27),(42,-52)]),
        (3.2,[(-4,-31),(16,-45),(28,-36),(42,-35),(56,-38)]),
        (2.5,[(-4,-18),(-21,-20),(-35,-29),(-41,-37)]),
        (3.6,[(-4,-2),(-17,1),(-31,1),(-31,11)]),
        (3.0,[(-4,0),(2,9),(5,18),(14,26),(21,28),(32,26),(44,26)]),
        (2.8,[(20,28),(21,23),(30,22)]),
        (1.9,[(-32,26),(-30,36),(-16,37),(-4,33),(6,34),(19,38)]),
        (2.1,[(-32,32),(-47,39),(-53,46)]),
        (1.6,[(-6,0),(-7,25),(-3,48)])]:
        line(width,points)
    # Caravan circuits, village squares and the three paved causeways.
    for road in [
        [(-54,-15),(-67,-10),(-74,0),(-110,0)],
        [(-4,-55),(-18,-82),(-41,-94),(-60,-76),(-110,-76)],
        [(-53,46),(-63,70),(-74,76),(-110,76)],
        [(-110,-110),(-110,107)],
        [(-41,-94),(6,-105),(55,-91),(92,-72),(109,-24),(94,20),(75,87)],
        [(56,-38),(83,-52),(92,-72)],
        [(20,56),(27,80),(75,87)],
        [(-63,70),(-33,95),(2,89),(27,80)]]:
        line(3.8,road)
    d = ImageDraw.Draw(paving)
    for z in (-76,0,76):
        mid=-87+7*np.sin(z*.069)+3*np.sin(z*.149)
        d.rectangle([(mid+119)*scale,(z+124)*scale,(mid+137)*scale,(z+132)*scale],255)
    for x,z in [(-41,-94),(92,-72),(75,87),(-33,95)]:
        line(7,[(x-12,z),(x+12,z)])
    for x,z,w,h in [(-31,20,28,30),(20,44,11,45),(13,-54,14,9),(42,-30,39,9)]:
        d.rectangle([(x+128-w/2)*scale,(z+128-h/2)*scale,(x+128+w/2)*scale,(z+128+h/2)*scale],255)
    shadow = ImageDraw.Draw(footprint)
    melt = ImageDraw.Draw(hot)
    sites = {}
    for kind,mat,v,faces in primitives():
        if kind=='Sand': continue
        coords = v[:,::2]
        y = v[:,1]-level(coords[:,0],coords[:,1])
        if kind=='Stone' and mat=='jade':
            # The top of each cactus trunk is a flat octagon at a distinct
            # randomized height. Group by that plane, including sharp splits.
            cacti = []
            for h in np.unique(v[:,1]):
                ring = np.unique(coords[v[:,1]==h],axis=0)
                if len(ring)==8:
                    x,z = ring.mean(0)
                    if max(abs(x),abs(z))<64 and h>level(x,z)+.6:
                        cacti.append((x,z,h))
            sites['cacti']=np.asarray(cacti)
        if kind=='Stone' and mat=='cap':
            cap = v[(v[:,1]>5.99)&(v[:,1]<6.04)&(v[:,2]<-22)]
            sites['tombs']=np.array([(x,cap[abs(cap[:,0]-x)<1.17,2].mean()) for x in (24,29,34,50,55,60)])
        xy = (coords+128)*scale
        if kind=='Molten' or mat in ('magma','sun'):
            for tri in xy[faces]:
                melt.polygon(tri.ravel().tolist(),255)
            continue
        if kind=='Detail' and mat in ('bone','gold','soul','obsidian','umber'):
            continue
        for tri in xy[faces[y[faces].min(1)<.47]]:
            shadow.polygon(tri.ravel().tolist(),255 if kind=='Stone' else 112)
    def blur(a,s): return nd.gaussian_filter(np.asarray(a,dtype='f')/255,s)
    ao = .51*blur(footprint,1.05)+.46*blur(footprint,5)+.25*blur(footprint,13)
    dist = (nd.distance_transform_edt(hot)-nd.distance_transform_edt(np.asarray(hot)==0))/scale
    heat = .65+nd.gaussian_filter(dist,1.66)/10
    roads = blur(paths,4)
    tiles = blur(paving,3)
    save('sunfall_field',roads,ao,heat,.035+.96*tiles)
    np.savez_compressed(root/'art/sobioor/sites.npz',mask=np.maximum.reduce([roads,tiles,ao])[512:1536:2,512:1536:2],
        heat=heat[512:1536:2,512:1536:2],**sites)
    print('Tomb row',sites['tombs'],'Cacti',len(sites['cacti']))


def rock():
    # Tileable sand, wind ripples, cut stone and lava fracture distance.
    size=1024
    y,x = np.indices((size,size),dtype=float)/size
    def noise(s):
        return nd.map_coordinates(rng.normal(size=(s,s)),[y*s,x*s],mode='grid-wrap')
    broad = noise(6)*.51+noise(17)*.28+noise(42)*.12
    grit = noise(59)*.38+noise(156)*.27+noise(417)*.23
    warp = broad*.0051+grit*.0018
    points = (np.indices((9,9)).reshape(2,-1).T+rng.uniform(.015,.985,(81,2)))/9
    d,i = cKDTree(points,boxsize=1).query(np.stack([(x+warp)%1,(y+1.6*warp)%1],-1),k=2)
    gap = d[:,:,1]-d[:,:,0]
    raised = np.clip((gap-.0028)*139,0,1)
    dy,dx = np.gradient(nd.gaussian_filter(raised,1.15,mode='wrap'))
    bevel = .158+.38*raised+1.42*(dy+dx)+rng.uniform(-.079,.092,len(points))[i[:,:,0]]
    phase = (x*7+y*22)*np.pi*2+broad*4+noise(9)*.39
    ripple = np.sin(phase)+.36*np.sin(phase*2)
    save('sunfall_grain',.51+.225*broad+.23*grit,bevel+.085*grit,np.sqrt(gap*8.6),
        .49+.18*ripple+.14*grit)


if __name__=='__main__':
    field()
    rock()
