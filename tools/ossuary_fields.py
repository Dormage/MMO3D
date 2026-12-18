"""Generate Graveyard light/shore masks, detail textures and sampled sites for Blender."""
import math
from pathlib import Path
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from PIL import Image, ImageDraw
from graveyard_fields import folder, data, read

rng = np.random.default_rng(5150)
root = Path(__file__).resolve().parents[1]
n = 2048
grid = (np.arange(n//2)+.5)/4-128


def save(name, *channels):
    pixels = np.stack(channels,axis=-1)
    Image.fromarray((np.clip(pixels,0,1)*255).astype('uint8')).save(folder/(name+'.png'))


def ground_field():
    # The terrain is a grid with irregular subdivisions near the water.
    # Average the nearest four points on a 25cm grid, preserving exact hits.
    def surface(vertices, max_gap=.64):
        tree = cKDTree(vertices[:,::2])
        rows = []
        for part in np.array_split(grid,16):
            p = np.stack(np.meshgrid(grid,part),axis=-1)
            dist,index = tree.query(p,k=4)
            weights = 1/(.0001+dist**2)
            v = np.average(vertices[index,1],axis=2,weights=weights)
            v[dist[:,:,0]>max_gap] = -20
            rows.append(v)
        return np.vstack(rows)
    lake = []
    footprint = Image.new("1",(len(grid),len(grid)))
    pen = ImageDraw.Draw(footprint)
    objects = np.zeros((n,n),np.float32)
    trees = np.zeros_like(objects)
    graves = np.zeros_like(objects)
    lights = np.zeros_like(objects)
    for mesh in sorted(data['meshes'],key=lambda m:m['name']!='SM_Ground'):
        for primitive in mesh['primitives']:
            kind = mesh['name']
            mat = data['materials'][primitive['material']]['name']
            v = read(primitive['attributes']['POSITION'])
            if kind=='SM_Ground' and mat=='M_Ground':
                terrain = surface(v)
            if mat in ('M_Water','M_WaterExt'):
                lake.append(v)
                for face in v[read(primitive['indices']).reshape(-1,3)]:
                    pen.polygon(((face[:,::2]+128)*4).flatten().tolist(),1)
            if kind not in ('SM_Buildings','SM_Vegetation','SM_Props') or 'Grass' in mat:
                continue
            v = v[(abs(v[:,::2])<125).all(axis=1)]
            x,z = ((v[:,::2]+128)*8).astype(int).T
            dy = v[:,1]-terrain[z//2,x//2]
            if mat in ('M_LampWarm','M_LampGlass','M_WindowTex'):
                lights[z,x] = 1
            if mat in ('M_BarkBone','M_BarkThorn'):
                trees[z[dy<1.6],x[dy<1.6]] = 1
            if kind=='SM_Props' and mat in ('M_StoneLight','M_StoneMoss','M_SlateDark'):
                grave = (dy>.57)&(dy<2.8)
                graves[z[grave],x[grave]]=1
            mask = (dy>.045)&(dy<1.5)
            objects[z[mask],x[mask]]=1
    water = surface(np.concatenate(lake),np.inf)
    wet = (water>terrain+.005)&np.asarray(footprint)
    wet = nd.binary_closing(wet,iterations=2)
    distance = (nd.distance_transform_edt(wet)-nd.distance_transform_edt(~wet))*.25
    distance = nd.gaussian_filter(distance,.96)
    def blur(a,s): return nd.gaussian_filter(a,s)
    def mass(a,r): return nd.maximum_filter(a,size=r)
    # Amber bounce near torches and diffuse contact shadows cast onto the soil.
    for x,z in [(-4,-2),(4,2),(-18,-8),(-24,-11),(-30,-11),(40,-24),(46,-24),
                (57,1),(63,1),(-30,18),(30,-12),(-3,-102),(3,-102),
                (93,-10.7),(93,-5.3),(115,-10.7),(115,-5.3)]:
        lights[round((z+128)*8),round((x+128)*8)] = 1
    dark = mass(objects,6)
    contact = .58*blur(dark,2.1)+.46*blur(dark,8)
    wood = blur(mass(trees,14),13)
    amber = blur(mass(lights,10),10)*5.5
    save('ossuary_field',contact,nd.zoom(distance,2,order=1)/11+.51,amber,.05+wood*1.6)
    road = np.asarray(Image.open(folder/'moor.png'))[:,:,0]
    # One anchor per local cluster, even where an object consists of many pieces.
    def anchors(mask,size):
        candidates = mask & (road<155)
        coords = np.argwhere(candidates)
        order = coords[rng.permutation(len(coords))]
        valid = np.ones_like(mask,bool)
        sites=[]
        for z,x in order:
            if not valid[z,x]: continue
            sites.append((x/8-128,z/8-128))
            valid[max(0,z-size):z+size,max(0,x-size):x+size]=False
        return np.array(sites)
    np.savez_compressed(root/'art/graveyard/placement.npz',height=terrain,shore=distance,
        road=road[::2,::2],trees=anchors(trees>0,17),graves=anchors(graves>0,14))


def texture():
    # Seamless slate, mineral mottling, broken cobbles, and root fissures.
    size=1024
    y,x = np.indices((size,size),dtype=float)/size
    def noise(scale):
        return nd.map_coordinates(rng.normal(size=(scale,scale)),[y*scale,x*scale],mode="grid-wrap")
    stain = noise(6)*.62+noise(17)*.28+noise(43)*.10
    grain = noise(66)*.46+noise(173)*.34+noise(463)*.2
    warp = .005*stain+.002*grain
    coords = np.stack([(x+warp)%1,(y+warp*.63)%1],axis=-1)
    sites = (np.indices((13,13)).reshape(2,-1).T+rng.uniform(.09,.91,(169,2)))/13
    d,i = cKDTree(sites,boxsize=1).query(coords,k=2)
    ridge = (d[:,:,1]-d[:,:,0])*138
    raised = np.clip(ridge-.24,0,1)
    dy,dx = np.gradient(nd.gaussian_filter(raised,1.3,mode='wrap'))
    bevel = .32+.241*raised+.63*(dx+dy)+rng.uniform(-.083,.095,len(sites))[i[:,:,0]]
    vein = np.exp(-ridge*1.76)
    # Small dry blades catch moonlight between stones.
    strokes = Image.new("L",(size,size),102)
    pen = ImageDraw.Draw(strokes)
    for _ in range(18200):
        a,b = rng.integers(size,size=2)
        theta = stain[b,a]+rng.normal()*.72
        r = rng.uniform(2,10)
        value = int(rng.integers(30,235))
        for u in [a]+([a+size] if a<11 else [a-size] if a>size-11 else []):
            for v in [b]+([b+size] if b<11 else [b-size] if b>size-11 else []):
                pen.polygon([(u-1,v),(u+1,v+1),(u+math.cos(theta)*r,v+math.sin(theta)*r)],value)
    blade = nd.gaussian_filter(np.asarray(strokes)/255.,.5,mode='wrap')
    save('ossuary_grain',.51+.225*stain+.177*grain,bevel+.068*grain,vein,.1+blade*.82+.13*grain)


if __name__=='__main__':
    ground_field()
    texture()
