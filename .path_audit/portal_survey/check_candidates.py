#!/usr/bin/env python3
import sys,json,math
from pathlib import Path
from collections import defaultdict
sys.path.insert(0,'.path_audit')
import analyze
STEP=.5
C={
 'ruins2': {'N':(4,-84),'E':(81,-20),'S':(5.2,34),'W':(-73,-29)},
 'sobioor': {'W':(-110,0),'E':(109,-24),'S':(27,80)},
 'pines': {'N':(-82,-101),'E':(98,-30),'S':(4.5,88)},
 'graveyard': {'W':(-27,-22),'N':(0,-110),'S':(29,63)},
 'town': {'N':(15,-84),'E':(112,-16)},
 'desert': {'S':(0,67),'W_in':(-50,0),'W_out':(-72,0)},
 'wetlands': {'E':(40.4,12.38),'S':(55,87)},
 'island': {'N':(5.7432,-80.0676),'W':(-63.7583,-8.7838),'E':(74.0936,-11.8243)},
}
def load_phys(region):
 p=defaultdict(list)
 for line in open(f'.path_audit/{region}_physical.tsv'):
  if line[0]=='#': continue
  ix,iz,h=map(int,line.split()); p[(ix,iz)].append(h/1000.)
 return p
def nearest(cells,x,z,r=2.5):
 cx=int(math.floor(x/STEP)); cz=int(math.floor(z/STEP)); best=[]
 for dx in range(-int(r/STEP),int(r/STEP)+1):
  for dz in range(-int(r/STEP),int(r/STEP)+1):
   for y in cells.get((cx+dx,cz+dz),[]):
    d=math.hypot((cx+dx+.5)*STEP-x,(cz+dz+.5)*STEP-z)
    if d<=r: best.append((d,y,cx+dx,cz+dz))
 return sorted(best)[:5]
for region,pts in C.items():
 print('==',region)
 phys=load_phys(region)
 nm=json.load(open(f'.path_audit/navmesh/{region}_navmesh.json'))
 cells=analyze.raster_navmesh(nm)
 for k,(x,z) in pts.items():
  ph=nearest(phys,x,z); nv=nearest(cells,x,z)
  print(f'{k:5} ({x:7.2f},{z:7.2f}) phys={[(round(d,2),y) for d,y,_,_ in ph[:2]]} nav={[(round(d,2),round(y,2)) for d,y,_,_ in nv[:2]]}')
