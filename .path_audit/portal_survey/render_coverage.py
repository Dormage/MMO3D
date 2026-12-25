#!/usr/bin/env python3
import sys,json,base64,io,math
from PIL import Image,ImageDraw
import numpy as np
sys.path.insert(0,'.path_audit')
import analyze
charts=json.load(open('data/minimaps.json'))
def overlay(region,out,road_path=None,road_channel=0,points=(),grid=25):
 c=charts[region]; im=Image.open(io.BytesIO(base64.b64decode(c['png']))).convert('RGB')
 step=c['step']*.001; ox=c['x']*step; oz=c['y']*step
 W,H=im.size
 # road mask alpha
 if road_path:
  m=Image.open(road_path).convert('RGB' if road_path.lower().endswith(('.jpg','.jpeg')) else 'RGBA')
  ch=m.split()[road_channel]
  # align resize full map
  ch=ch.resize((W,H))
  arr=np.asarray(ch)
  red=np.zeros((H,W,4),dtype=np.uint8); red[...,0]=255; red[...,3]=(arr>128)*120
  im=Image.alpha_composite(im.convert('RGBA'),Image.fromarray(red,'RGBA')).convert('RGB')
 # navmesh cells
 n=json.load(open(f'.path_audit/navmesh/{region}_navmesh.json'))
 cells=analyze.raster_navmesh(n)
 nav=np.zeros((H,W,4),dtype=np.uint8)
 for (ix,iz),ys in cells.items():
  x=(ix+.5)*.5; z=(iz+.5)*.5
  px=int(round((x-ox)/step)); pz=int(round((z-oz)/step))
  if 0<=px<W and 0<=pz<H:
   nav[pz,px]=[80,170,255,90]
 im=Image.alpha_composite(im.convert('RGBA'),Image.fromarray(nav,'RGBA')).convert('RGB')
 # grid, points
 d=ImageDraw.Draw(im)
 for x in range(math.ceil(ox/grid)*grid,int(ox+W*step)+1,grid):
  px=(x-ox)/step; d.line([(px,0),(px,H)],fill=(70,110,150)); d.text((px+2,2),str(x),fill=(220,240,255))
 for z in range(math.ceil(oz/grid)*grid,int(oz+H*step)+1,grid):
  pz=(z-oz)/step; d.line([(0,pz),(W,pz)],fill=(70,110,150)); d.text((2,pz+1),str(z),fill=(220,240,255))
 for label,x,z,color in points:
  px=(x-ox)/step; pz=(z-oz)/step; d.ellipse([px-4,pz-4,px+4,pz+4],outline=color,width=2); d.text((px+5,pz-5),label,fill=color)
 im.resize((W*2,H*2)).save(out)
 print(out,'roads',road_path,'points',points)
overlay('wetlands','.path_audit/portal_survey/wetlands_cov.png','assets/worlds/wetlands/marsh.png',0,[('E',40.4,12.38,'yellow'),('S',55,87,'red')])
