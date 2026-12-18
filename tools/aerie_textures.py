"""Bake the Flying Islands material masks. Run after sky_archipelago.py.
Requires numpy, scipy and Pillow. No geometry or collision data is modified.
"""
import gzip
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

root = Path(__file__).resolve().parents[1]
out = root / 'assets/worlds/island'
rng = np.random.default_rng(35881)


def save(name, *channels):
    im = np.stack(channels, axis=-1)
    Image.fromarray(np.clip(im * 255, 0, 255).astype('uint8')).save(out / (name+'.png'))


def blur(img, r):
    return np.asarray(img.filter(ImageFilter.GaussianBlur(r)),dtype=np.float32)/255


def field():
    with gzip.open(root/'art/archipelago/batches.json.gz') as f:
        groups = json.load(f)
    # Map projection is the same as sky_paths. One pixel per 12.5 cm.
    def stamp(keys):
        image = Image.new('L', (2048,2048))
        pen = ImageDraw.Draw(image)
        for key in keys:
            for pts, _ in groups[key]:
                pen.polygon([(round((x+128)*8),round((z+128)*8)) for x,z,h in pts], 255)
        return image

    water = np.asarray(stamp(['Lagoon'])) > 0
    shore = distance_transform_edt(water) - distance_transform_edt(~water)
    # Encode 2 m above the waterline and 6 m below it.
    shore = gaussian_filter(shore, .8) / 64 + .25
    props = stamp(['RootSoil','Slate'])
    for x,h,z,a in json.loads((root/'data/sky_dragons.json').read_text()):
        u,v = (x+128)*8,(z+128)*8
        ImageDraw.Draw(props).ellipse((u-17,v-17,u+17,v+17),255)
    canopy = stamp(['Bark'])
    # Short contact term, wide bounce shadow and a softer canopy footprint.
    ao = .73*blur(props,2.1)+.72*blur(props,9)+.52*blur(canopy,14)
    glow = Image.new('L',props.size)
    for x,h,z,r,kind in json.loads((root/'data/sky_crystals.json').read_text()):
        u,v,d = (x+128)*8,(z+128)*8,13*r
        ImageDraw.Draw(glow).ellipse((u-d,v-d,u+d,v+d),255 if kind=='cluster' else 148)
    # Alpha has two disjoint ranges. Keep grass out of the four plazas,
    # and raise the end of each stream over the lip of its limestone cliff.
    relief = Image.new('L',props.size,128)
    pen = ImageDraw.Draw(relief)
    def disc(x,z,r,value):
        x,z,r = (x+128)*8,(z+128)*8,r*8
        pen.ellipse((x-r,z-r,x+r,z+r),value)
    disc(0,0,4.7,255)
    # Stamp the centres, using the original 36 arcs per arena.
    arenas = [pts[0] for pts,c in groups['Wyrms'] if c=='ceac69']
    for center in np.asarray(arenas).reshape(-1,36,3).mean(axis=1):
        disc(*center[:2],6.42,255)
    for pts,c in groups['Cascade']:
        for x,z,_ in pts: disc(x,z,1.9,8)
    save('aerie_field',ao,shore,blur(glow,12)*1.9,blur(relief,1.25))


def tile():
    size = 768
    y,x = np.indices((size,size),dtype=np.float32)/size
    def noise(n):
        return map_coordinates(rng.normal(size=(n,n)),[y*n,x*n],mode='grid-wrap',order=3)
    broad = noise(9)*.58+noise(17)*.28+noise(37)*.14
    grit = noise(128)*.53+noise(267)*.31+noise(502)*.16
    jitter = broad*.005+grit*.0016
    # Tileable chiseled flagstones, beveled edges with a directional highlight.
    sites = (np.indices((12,12)).reshape(2,-1).T+rng.uniform(.09,.91,(144,2)))/12
    pts = np.stack([(x+jitter)%1,(y-jitter)%1],axis=2)
    d,idx = cKDTree(sites,boxsize=1).query(pts,k=2)
    ridge = (d[:,:,1]-d[:,:,0])*115
    height = np.clip(ridge-.24,0,1)
    dy,dx = np.gradient(gaussian_filter(height,.85,mode='wrap'))
    paving = .57+.21*(height-1)+.58*(dx+dy)+rng.uniform(-.075,.075,len(sites))[idx[:,:,0]]+.07*grit
    # Patchy grass strokes light enough to survive downsampling at play distance.
    strokes = Image.new('L',(size,size),128)
    pen = ImageDraw.Draw(strokes)
    for k in range(16000):
        u,v = rng.integers(size,size=2)
        a = broad[v,u]*1.4+(.7 if k%2 else -.7)
        w = rng.uniform(2,8)
        shade = int(rng.integers(30,232))
        for ox in ([0,size] if u<10 else [0,-size] if u>=size-10 else [0]):
            for oy in ([0,size] if v<10 else [0,-size] if v>=size-10 else [0]):
                i,j = int(u)+ox,int(v)+oy
                pen.polygon([(i-1,j),(i+1,j+1),(i+w*math.sin(a),j-w*math.cos(a))],shade)
    meadow = .08+.21*broad+.11*grit+.84*blur(strokes,.52)
    # Leaf pairs painted on a curl field, with a bright lip on the sunward half.
    leaves = Image.new('L',(size,size),70)
    pen = ImageDraw.Draw(leaves)
    for k in range(2600):
        u,v = rng.integers(size,size=2)
        a = broad[v,u]*1.3+rng.normal()*.32
        shade = int(rng.integers(88,185))
        for side in (-1,1):
            w = rng.uniform(11,28)
            dx,dy = math.cos(a+side*.65)*w,math.sin(a+side*.65)*w
            for ox in ([0,size] if u<30 else [0,-size] if u>=size-30 else [0]):
                for oy in ([0,size] if v<30 else [0,-size] if v>=size-30 else [0]):
                    i,j = int(u)+ox,int(v)+oy
                    for d in (-.26,.26):
                        pen.polygon([(i,j),(i+dx*.53-dy*d,j+dy*.53+dx*d),(i+dx,j+dy)],
                                    shade+(39 if d<0 else 0))
    # Distance to a cellular ridge doubles as the refracted caustic pattern.
    save('aerie_grain',meadow,paving,np.exp(-ridge*1.52),blur(leaves,.7))


def cloud():
    n = 512
    y,x = np.indices((n,n))/n
    # Layered soft domes. Bake a light-facing gradient rather than marching rays.
    height = np.zeros_like(y)
    for layer,count in enumerate([52,176,530,1550]):
        cells = cKDTree(rng.random((count,2)),boxsize=1)
        d,idx = cells.query(np.stack([x,y],axis=-1),k=5)
        r = rng.uniform(.53,1.08,count)[idx]
        z = np.sqrt(np.maximum(r*r-d*d*count,0)).max(axis=2)
        height += gaussian_filter(z,3/(layer+1),mode='wrap')*(.45**layer)
    dz,dx = np.gradient(gaussian_filter(height,1.65,mode='wrap'))
    save('aerie_cloud',height*.69,.5+dx*10,.5+dz*10)


if __name__ == '__main__':
    field()
    tile()
    cloud()
