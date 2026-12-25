#!/usr/bin/env python3
import json,base64,io,sys
from collections import defaultdict
from PIL import Image,ImageDraw
import render_diff
def main(region):
 d=json.load(open(f'.path_audit/{region}_diff.json'))
 p=defaultdict(list)
 for line in open(f'.path_audit/{region}_physical.tsv'):
  if line[0]=='#': continue
  ix,iz,h=map(int,line.split()); p[(ix,iz)].append(h/1000)
 miss=[(x,y,h) for x,y,h in d['navmesh_only'] if any(abs(h-v)<=.30 for v in p.get((x,y),[]))]
 img,origin,step=render_diff.load_chart(region)
 ov=Image.new('RGBA',img.size,(0,0,0,0)); dr=ImageDraw.Draw(ov)
 for x,z,h in miss:
  px=((x+.5)*.5-origin[0])/step; py=((z+.5)*.5-origin[1])/step
  dr.rectangle([px,py,px+1,py+1],fill=(255,40,40,200))
 # numbers for largest clusters
 keys={(x,z) for x,z,h in miss}; seen=set(); comps=[]
 for k in keys:
  if k in seen: continue
  q=[k];seen.add(k);c=[]
  while q:
   u=q.pop();c.append(u)
   for dx in (-1,0,1):
    for dz in (-1,0,1):
     if dx==dz==0:continue
     v=(u[0]+dx,u[1]+dz)
     if v in keys and v not in seen:seen.add(v);q.append(v)
  comps.append(c)
 comps.sort(key=len,reverse=True)
 for i,c in enumerate(comps[:20]):
  cx=sum(x for x,z in c)/len(c); cz=sum(z for x,z in c)/len(c)
  px=((cx+.5)*.5-origin[0])/step; py=((cz+.5)*.5-origin[1])/step
  dr.text((px,py),str(i),fill=(255,255,0,255))
 out=Image.alpha_composite(img,ov).convert('RGB');out.save(f'.path_audit/{region}_supported_missing.png')
 print('wrote',len(miss),'cells',len(comps),'clusters')
 for i,c in enumerate(comps[:10]): print(i,len(c))
if __name__=='__main__':main(sys.argv[1])
