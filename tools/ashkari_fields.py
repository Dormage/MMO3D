"""Bake the Ashkari texture atlas, contact shadows and wind-scoured sand fields."""
import io
import json
from pathlib import Path
import re
import struct

import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets/worlds/desert_town'
SOURCE = OUT / 'mmo_desert_town.glb'


def load_glb():
    with SOURCE.open('rb') as f:
        f.seek(12)
        length, _ = struct.unpack('<II', f.read(8))
        doc = json.loads(f.read(length))
    return doc, length + 28


def tiles(doc, offset):
    script = (ROOT / 'scripts/bazaar.gd').read_text()
    order = re.findall(r'"(\w+)"', script.split('const TILES := [')[1].split(']')[0])
    materials = {m['name'][2:]: m['pbrMetallicRoughness'] for m in doc['materials']}
    assert len(order) == 72 and set(order) == set(materials)
    # Pad with the opposite edge so the first four mip levels remain seamless.
    page = Image.new("RGB", (9*256, 8*256))
    with SOURCE.open('rb') as f:
        for i, key in enumerate(order):
            m = materials[key]
            if 'baseColorTexture' in m:
                src = doc['textures'][m['baseColorTexture']['index']]['source']
                b = doc['bufferViews'][doc['images'][src]['bufferView']]
                f.seek(offset + b['byteOffset'])
                img = Image.open(io.BytesIO(f.read(b['byteLength']))).convert('RGB')
                img = img.resize((224,224), Image.Resampling.LANCZOS)
            else:
                rgb = np.asarray(m['baseColorFactor'][:3])**(1/2.2)
                img = Image.new('RGB',(224,224),tuple((rgb*255).astype(int)))
            tile = np.pad(np.asarray(img),((16,16),(16,16),(0,0)),mode='wrap')
            page.paste(Image.fromarray(tile),(256*(i%9),256*(i//9)))
    page.save(OUT/'ashkari_tiles.png')


def fields(doc, offset):
    # Local occlusion in a 192 metre square covering the walls and the trade road.
    size = 1536
    shade = np.zeros((size,size),dtype='f')
    canopy = np.zeros_like(shade)
    for mesh in doc['meshes']:
        if mesh['name'] in ('SM_terrain','SM_ground_floor','SM_ScaleReference'):
            continue
        for prim in mesh['primitives']:
            a = doc['accessors'][prim['attributes']['POSITION']]
            b = doc['bufferViews'][a['bufferView']]
            assert a['componentType']==5126 and 'byteStride' not in b
            v = np.memmap(SOURCE,mode='r',dtype='<f4',shape=(a['count'],3),
                          offset=offset+b.get('byteOffset',0)+a.get('byteOffset',0))
            x,y,z = v.T
            h = y + np.clip((z-54.5)*.64,0,3.8)
            ok = (abs(x)<94)&(z>-46)&(z<142)&(h>.17)
            tx,tz = ((x[ok]+96)*8).astype(int), ((z[ok]+48)*8).astype(int)
            shade[tz,tx] = 1.
            high = h[ok]>1.13
            canopy[tz[high],tx[high]] = 1.
    blur = ndimage.gaussian_filter
    ao = .45*blur(shade,1.3)+1.2*blur(shade,5.)+.96*blur(canopy,13.)
    Image.fromarray(np.uint8(np.clip(ao,0,1)*255)).save(OUT/'ashkari_shade.png')

    size = 1024
    rng = np.random.default_rng(3581)
    z,x = np.indices((size,size),dtype='f')/size

    def noise(n):
        return ndimage.map_coordinates(rng.normal(size=(n,n)),[z*n,x*n],mode='grid-wrap')

    cloud = .5*noise(7)+.33*noise(20)+.23*noise(44)
    grit = .31*noise(56)+.22*noise(156)+.23*noise(430)
    # Rounded limestone cobbles and eroded edges. Channels tile in both directions.
    points = (np.indices((23,23)).reshape(2,-1).T+rng.uniform(.09,.91,(529,2)))/23
    warp = cloud*.003 + grit*.001
    d,idx = cKDTree(points,boxsize=1).query(np.stack([(x+warp)%1,(z+warp*2)%1],-1),k=2)
    gap = d[:,:,1]-d[:,:,0]
    bevel = np.clip((gap-.0006)*195,0,1)
    dz,dx = np.gradient(blur(bevel,1.3,mode='wrap'))
    stone = .22+.46*bevel+1.2*(dz+dx)+rng.uniform(-.13,.14,len(points))[idx[:,:,0]]
    gust = np.sin(z*45*2*np.pi+6.6*cloud+grit*.94+np.sin(2*np.pi*x*6))
    channels = [.5+cloud*.31,stone+.11*grit,.5+grit*.45,.5+.28*gust+.12*cloud]
    Image.fromarray(np.uint8(np.clip(np.stack(channels,-1),0,1)*255)).save(OUT/'ashkari_sand.png')


if __name__ == '__main__':
    source, start = load_glb()
    tiles(source, start)
    fields(source, start)
