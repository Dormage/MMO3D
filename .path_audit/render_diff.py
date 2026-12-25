#!/usr/bin/env python3
import json, base64, io, sys
from collections import defaultdict
from PIL import Image, ImageDraw
import analyze

def load_chart(region):
    m=json.load(open('data/minimaps.json'))[region]
    img=Image.open(io.BytesIO(base64.b64decode(m['png']))).convert('RGBA')
    step=m['step']*.001
    origin=(m['x']*step,m['y']*step)
    return img,origin,step

def main(region):
    d=json.load(open(f'.path_audit/{region}_diff.json'))
    img,origin,step=load_chart(region)
    ov=Image.new('RGBA',img.size,(0,0,0,0)); dr=ImageDraw.Draw(ov)
    def px(cx,cz):
        return ((cx+0.5)*0.5-origin[0])/step, ((cz+0.5)*0.5-origin[1])/step
    for x,y,_h in d['navmesh_only']:
        px0,py0=px(x,y)
        dr.rectangle([px0,py0,px0+1,py0+1],fill=(255,40,40,180))
    for x,y,h in d['server_only']:
        px0,py0=px(x,y)
        dr.rectangle([px0,py0,px0+1,py0+1],fill=(255,220,0,220))
    out=Image.alpha_composite(img,ov)
    out.convert('RGB').save(f'.path_audit/{region}_diff.png')
    print('wrote', f'.path_audit/{region}_diff.png', out.size)
if __name__=='__main__': main(sys.argv[1])
