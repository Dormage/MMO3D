#!/usr/bin/env python3
import json, base64, io, sys
from collections import defaultdict
from PIL import Image, ImageDraw
import render_diff, diff_phys

def main(region):
    d=json.load(open(f'.path_audit/{region}_physical_only.json'))
    img,origin,step=render_diff.load_chart(region)
    ov=Image.new('RGBA',img.size,(0,0,0,0)); dr=ImageDraw.Draw(ov)
    for x,z,hh in d['physical_only']:
        px=((x+0.5)*0.5-origin[0])/step; py=((z+0.5)*0.5-origin[1])/step
        dr.rectangle([px,py,px+1,py+1],fill=(255,50,50,200))
    out=Image.alpha_composite(img,ov).convert('RGB')
    out.save(f'.path_audit/{region}_physical_only.png')
    print('wrote',out.size)
if __name__=='__main__': main(sys.argv[1])
