#!/usr/bin/env python3
import sys,json,math
from collections import defaultdict
sys.path.insert(0,'.path_audit')
import analyze
# anchor points: current debug/return gates (or town hub)
REF={
 'ruins2':(3.8,0),'sobioor':(30,27),'pines':(0,-3.8),'graveyard':(3.8,0),
 'town':(5.85,12.85),'desert':(5.25,2.75),'wetlands':(3.797,.006),
 'island':(0,-3.8)
}
C={
 'ruins2': {'N':(4,-84),'E':(81,-20),'S':(5.2,34),'W':(-73,-29)},
 'sobioor': {'W':(-110,0),'E':(107.2,-24),'S':(27,80)},
 'pines': {'N':(-82,-101),'E':(98,-30),'S':(4.5,88)},
 'graveyard': {'W':(-27,-22),'N':(0,-110),'S':(29,63)},
 'town': {'N':(15,-84),'E':(112,-16)},
 'desert': {'S':(0,67),'W_in':(-50,0),'W_out':(-72,0)},
 'wetlands': {'N':(-20.73,-32.61),'W':(-29.09,12.5),'E':(40.4,12.38)},
 'island': {'E':(74.0936,-11.8243),'S':(50.6543,32.3447)},
}
def load(region):
 d=json.load(open(f'.path_audit/navmesh/{region}_navmesh.json'))
 v=d['vertices_flat']; polys=d['navmesh_polygons']
 # parent by vertex sharing
 parent=list(range(len(polys)))
 def find(x):
  while parent[x]!=x:
   parent[x]=parent[parent[x]]; x=parent[x]
  return x
 def union(a,b):
  ra,rb=find(a),find(b)
  if ra!=rb: parent[rb]=ra
 byv=defaultdict(list)
 for i,poly in enumerate(polys):
  for vi in poly: byv[vi].append(i)
 for ids in byv.values():
  for j in ids[1:]: union(ids[0],j)
 return d,v,polys,find
def nearest_poly(polys,v,x,z,maxr=8):
 best=(1e9,None)
 for i,poly in enumerate(polys):
  # bbox quick
  xs=[v[3*vi] for vi in poly]; zs=[v[3*vi+2] for vi in poly]
  if x<min(xs)-maxr or x>max(xs)+maxr or z<min(zs)-maxr or z>max(zs)+maxr: continue
  # point-triangle distance in XZ
  a=(v[3*poly[0]],v[3*poly[0]+2]); b=(v[3*poly[1]],v[3*poly[1]+2]); c=(v[3*poly[2]],v[3*poly[2]+2])
  # barycentric point in triangle
  d=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
  if abs(d)>1e-9:
   u=((b[1]-c[1])*(x-c[0])+(c[0]-b[0])*(z-c[1]))/d
   w=((c[1]-a[1])*(x-c[0])+(a[0]-c[0])*(z-c[1]))/d
   t=1-u-w
   if u>=-1e-6 and w>=-1e-6 and t>=-1e-6:
    y=u*v[3*poly[0]+1]+w*v[3*poly[1]+1]+t*v[3*poly[2]+1]
    return (0.0,i,y)
  # distance to edges
  for p0,p1 in [(a,b),(b,c),(c,a)]:
   dx,dz=p1[0]-p0[0],p1[1]-p0[1]
   L=dx*dx+dz*dz
   s=max(0,min(1,((x-p0[0])*dx+(z-p0[1])*dz)/L)) if L else 0
   px,pz=p0[0]+s*dx,p0[1]+s*dz
   dd=math.hypot(x-px,z-pz)
   if dd<best[0]: best=(dd,i,0)
 return best
for region,pts in C.items():
 print('==',region)
 d,v,polys,find=load(region)
 ref=REF[region]; rp=nearest_poly(polys,v,ref[0],ref[1]); rc=find(rp[1]) if rp[1] is not None else None
 print(f'REF {ref} comp={rc} size={sum(1 for i in range(len(polys)) if find(i)==rc)} nearest={rp[0]:.2f}')
 # list component sizes top
 sizes=defaultdict(int)
 for i in range(len(polys)): sizes[find(i)]+=1
 print('components',sorted(sizes.values(),reverse=True)[:8])
 for k,(x,z) in pts.items():
  np=nearest_poly(polys,v,x,z); comp=find(np[1]) if np[1] is not None else None
  print(f'  {k:5} ({x:7.2f},{z:7.2f}) dist={np[0]:.2f} comp={comp} same_as_ref={comp==rc} comp_size={sizes.get(comp,0)}')
