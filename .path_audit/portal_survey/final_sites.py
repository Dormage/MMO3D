#!/usr/bin/env python3
import sys,json,math
sys.path.insert(0,'.path_audit'); import analyze
from collections import defaultdict
STEP=.5
def load_phys(region):
 p=defaultdict(list)
 for line in open(f'.path_audit/{region}_physical.tsv'):
  if line[0]=='#': continue
  ix,iz,h=map(int,line.split()); p[(ix,iz)].append(h/1000.)
 return p
def nearest(cells,x,z,r=2.0):
 cx=int(math.floor(x/STEP)); cz=int(math.floor(z/STEP)); best=[]
 for dx in range(-int(r/STEP),int(r/STEP)+1):
  for dz in range(-int(r/STEP),int(r/STEP)+1):
   for y in cells.get((cx+dx,cz+dz),[]):
    d=math.hypot((cx+dx+.5)*STEP-x,(cz+dz+.5)*STEP-z)
    if d<=r: best.append((d,y))
 return sorted(best)
# side: (target_region, portal x,z, approach x,z)
S={
 'ruins2': {'N':('sobioor',4,-84,4,-81),'E':('graveyard',81,-20,78,-20),'S':('wetlands',5.2,34,5.2,31),'W':('pines',-73,-29,-70,-28.5)},
 'sobioor': {'W':('island',-110,0,-107,0),'E':('desert',107.2,-24,106.2,-21.2),'S':('ruins2',27,80,26.2,77.1)},
 'pines': {'N':('island',-82,-101,-79.2,-99.9),'E':('ruins2',98,-30,96.9,-27.3),'S':('town',4.5,88,4.5,85)},
 'graveyard': {'W':('ruins2',-27,-22,-27,-19),'N':('desert',0,-110,0,-107),'S':('cave2',29,63,28.5,60)},
 'town': {'N':('pines',15,-84,15,-81),'E':('wetlands',112,-16,109,-16)},
 'desert': {'S':('graveyard',0,67,0,64),'W':('sobioor',-72,0,-69.5,0)},
 'wetlands': {'N':('ruins2',-20.73,-32.61,-19.85,-29.6),'W':('town',-29.09,12.5,-26.7,10.65),'E':('cave2',40.4,12.38,37.5,12.5)},
 'island': {'E':('sobioor',74.0936,-11.8243,71.2,-11.82),'S':('pines',50.6543,32.3447,46.4,27.9)},
}
out={}
for region,sides in S.items():
 phys=load_phys(region)
 nm=json.load(open(f'.path_audit/navmesh/{region}_navmesh.json')); cells=analyze.raster_navmesh(nm)
 out[region]={}
 print(region)
 for side,(target,x,z,ax,az) in sides.items():
  ph=nearest(phys,x,z); nv=nearest(cells,x,z)
  aph=nearest(phys,ax,az); anv=nearest(cells,ax,az)
  y=ph[0][1] if ph else (nv[0][1] if nv else None)
  ay=aph[0][1] if aph else (anv[0][1] if anv else None)
  out[region][side]={'target':target,'x':x,'z':z,'y':round(y,3) if y is not None else None,'approach':[ax,az],'approach_y':round(ay,3) if ay is not None else None,'portal_nav_d':round(nv[0][0],2) if nv else None,'approach_nav_d':round(anv[0][0],2) if anv else None}
  print(f"  {side}: target={target:9} portal=({x},{z}) y={y} navd={nv[0][0] if nv else None:.2f} approach=({ax},{az}) ay={ay} anavd={anv[0][0] if anv else None:.2f}")
json.dump(out,open('.path_audit/portal_survey/sites.json','w'),indent=2)
