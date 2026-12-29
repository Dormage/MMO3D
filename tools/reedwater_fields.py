"""Generate Reedwater masks and placement samples from the original Wetlands GLB."""
import json
import struct
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree


folder = Path(__file__).resolve().parents[1] / "assets/worlds/wetlands"
source = folder / "living_wetlands.glb"
with source.open("rb") as file:
    file.seek(12)
    size, _ = struct.unpack("<II", file.read(8))
    data = json.loads(file.read(size))
    start = file.tell() + 8


def read(key):
    a = data["accessors"][key]
    view = data["bufferViews"][a["bufferView"]]
    return np.memmap(source, mode="r", dtype={5126:"<f4",5125:"<u4",5123:"<u2"}[a["componentType"]],
                     offset=start+view.get("byteOffset",0)+a.get("byteOffset",0),
                     shape=(a["count"],3 if a["type"]=="VEC3" else 1))


def positions(i):
    return read(data['meshes'][i]['primitives'][0]['attributes']['POSITION'])


def save(name,*channels):
    data = np.uint8(np.clip(np.stack(channels,-1),0,1)*255)
    Image.fromarray(data).save(folder/(name+'.png'))


def banks():
    size = 1536
    scale = size/256
    v = positions(2)[:216479]
    # The source contains both the surface and an overlapping ribbon of road.
    assert np.allclose(v[-1,::2],[125,-125])
    tree = cKDTree(v[:,::2])
    z,x = np.indices((size,size),dtype='f')
    pts = np.stack([(x+.5)/scale-128,(z+.5)/scale-128],axis=2)
    height = ndimage.gaussian_filter(v[tree.query(pts)[1],1],.97)
    water = height<.02
    shore = (ndimage.distance_transform_edt(water)-ndimage.distance_transform_edt(~water))/scale
    field = np.asarray(Image.open(folder/'marsh.png'),dtype='f')/255
    assert field.shape[:2]==height.shape
    # Project the two layers of leaf cover onto the peat, including windless
    # contact at the plant bases. No need for millions of tiny shadow casters.
    shade = np.zeros_like(height)
    canopy = np.zeros_like(height)
    for i in [4,3,1]:
        v = positions(i)
        u,t = (np.clip((v[:,::2]+128)*scale,0,size-1).astype(int)).T
        h = v[:,1]-height[t,u]
        ok = (h>.22)&(h<14)
        if i==4:
            ok &= (h>1.3)
        shade[t[ok],u[ok]] = 1
        high = ok & (h>1.1)
        dz = np.clip(t[high]-np.int32(h[high]*4.6),0,size-1)
        dx = np.clip(u[high]-np.int32(h[high]*3.6),0,size-1)
        canopy[dz,dx] = 1
    # Undergrowth: dark soil under each thicket with a ragged rim, and a
    # little contact shade at every plant.
    art = folder.parents[2]/'art/wetlands'
    soil = np.zeros_like(height)
    if (art/'thickets.json').exists():
        near = np.full((size,size),-9.,'f')
        for cx,cz,r,_ in json.loads((art/'thickets.json').read_text()):
            near = np.maximum(near,r-np.hypot(pts[...,0]-cx,pts[...,1]-cz))
        rag = ndimage.gaussian_filter(np.random.default_rng(77).normal(size=near.shape),5)
        soil = np.clip((near+.55+rag/rag.std()*.55)/.9,0,1)
        for name,spots in json.loads((folder/'marsh_flora.json').read_text()).items():
            if name[:5] in ('grass','sprig','reeds','rootw'):
                continue
            for s in spots:
                a,b,c = int((s[0]+128)*scale),int((s[2]+128)*scale),int(s[4]*3)
                shade[max(0,b-c):b+c+1,max(0,a-c):a+c+1] = 1
    blur = ndimage.gaussian_filter
    ao = .51*blur(shade,1.3)+.86*blur(shade,5.1)+.46*blur(canopy,4.7)+.42*blur(soil,1.2)
    # R trail, G vegetation contact, B signed distance to water, A old peat variation.
    save('reedwater_banks',field[:,:,0],ao,.5+blur(shore,1.5)/13,field[:,:,2])
    np.savez_compressed(folder.parents[2]/'art/wetlands/banks.npz',
        height=height[::2,::2],shore=shore[::2,::2],road=field[::2,::2,0],ao=ao[::2,::2])


def grain():
    size = 1024
    rng = np.random.default_rng(591)
    z,x = np.indices((size,size),dtype='f')/size
    def noise(n):
        return ndimage.map_coordinates(rng.normal(size=(n,n)),[z*n,x*n],mode='grid-wrap')
    broad = noise(6)*.5+noise(17)*.28+noise(39)*.16
    grit = noise(55)*.34+noise(150)*.28+noise(400)*.27
    warp = broad*.005+grit*.001
    pts = (np.indices((17,17)).reshape(2,-1).T+rng.uniform(.09,.91,(17*17,2)))/17
    d,i = cKDTree(pts,boxsize=1).query(np.stack([(x+warp)%1,(z+warp*2)%1],-1),k=2)
    gap = d[:,:,1]-d[:,:,0]
    raised = np.clip((gap-.002)*154,0,1)
    dz,dx = np.gradient(ndimage.gaussian_filter(raised,1.15,mode='wrap'))
    bevel = .13+.46*raised+1.6*(dz+dx)+rng.uniform(-.13,.13,len(pts))[i[:,:,0]]
    # Curling caustic web and longitudinal grain share this small tiling field.
    veins = np.sin(z*61*np.pi*2+broad*9+grit*1.1)
    save('reedwater_grain',.5+.25*broad+.23*grit,bevel+.082*grit,
         np.sqrt(gap*14),.52+.21*veins+.18*grit)


if __name__=='__main__':
    banks()
    grain()
