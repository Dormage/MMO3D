#!/usr/bin/env python3
import sys, json, math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import analyze
region=sys.argv[1]
root=Path(__file__).resolve().parent.parent
nav=analyze.parse_nav(str(root/'backend_v2'/'maps'/f'{region}.nav'))
nm=json.load(open(root/'.path_audit'/'navmesh'/f'{region}_navmesh.json'))
vs=nm['vertices_flat']
xs=[v for i,v in enumerate(vs) if i%3==0]; ys=[v for i,v in enumerate(vs) if i%3==1]; zs=[v for i,v in enumerate(vs) if i%3==2]
sxs=[(n[0]+.5)*.5 for n in nav['nodes']]; szs=[(n[1]+.5)*.5 for n in nav['nodes']]; shs=[n[2]/1000 for n in nav['nodes']]
xmin=min(min(xs),min(sxs))-2; xmax=max(max(xs),max(sxs))+2
zmin=min(min(zs),min(szs))-2; zmax=max(max(zs),max(szs))+2
ytop=max(max(ys),max(shs))+8; ybottom=min(min(ys),min(shs))-4
print(f"{xmin},{xmax},{zmin},{zmax},{ytop},{ybottom}")
