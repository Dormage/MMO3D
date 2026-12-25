#!/usr/bin/env python3
"""Exact client-navmesh point coverage along accepted pines walk tracks.
Writes only under .path_audit/."""
import json, math, sys
from collections import defaultdict
sys.path.insert(0,'.path_audit')
import analyze
region='pines'
acc=json.load(open(f'.path_audit/report/{region}/{region}_accepted.json'))['cases']
nm=json.load(open(f'.path_audit/navmesh/{region}_navmesh.json'))
V=nm['vertices_flat']; P=nm['navmesh_polygons']
polys=[]
for poly in P:
    if len(poly)<3: continue
    vs=[(V[i*3],V[i*3+1],V[i*3+2]) for i in poly]
    xs=[p[0] for p in vs]; zs=[p[2] for p in vs]; ys=[p[1] for p in vs]
    polys.append((poly,vs,min(xs),max(xs),min(zs),max(zs),min(ys),max(ys)))
# spatial hash by 4m cells
grid=defaultdict(list)
for idx,(poly,vs,x0,x1,z0,z1,y0,y1) in enumerate(polys):
    for gx in range(math.floor(x0/4),math.floor(x1/4)+1):
        for gz in range(math.floor(z0/4),math.floor(z1/4)+1):
            grid[(gx,gz)].append(idx)
def poly_y_at(vs,x,z):
    # convex fan, xz barycentric
    a=vs[0]
    for j in range(1,len(vs)-1):
        b=vs[j]; c=vs[j+1]
        d=(b[2]-c[2])*(a[0]-c[0])+(c[0]-b[0])*(a[2]-c[2])
        if abs(d)<1e-12: continue
        u=((b[2]-c[2])*(x-c[0])+(c[0]-b[0])*(z-c[2]))/d
        w=((c[2]-a[2])*(x-c[0])+(a[0]-c[0])*(z-c[2]))/d
        t=1-u-w
        if u>=-1e-6 and w>=-1e-6 and t>=-1e-6:
            return u*a[1]+w*b[1]+t*c[1]
    return None
def covered(x,z,y,tol=0.75):
    # return list of navmesh heights at this xz
    ys=[]
    for idx in grid.get((math.floor(x/4),math.floor(z/4)),[]):
        poly,vs,x0,x1,z0,z1,y0,y1=polys[idx]
        if x<x0 or x>x1 or z<z0 or z>z1: continue
        yy=poly_y_at(vs,x,z)
        if yy is not None: ys.append(yy)
    return ys
def samples(track,spacing=0.05):
    out=[]
    for p,q in zip(track,track[1:]):
        d=math.hypot(q[0]-p[0],q[1]-p[1])
        n=max(1,int(math.ceil(d/spacing)))
        for i in range(n):
            t=i/n
            out.append((p[0]+(q[0]-p[0])*t,p[1]+(q[1]-p[1])*t,p[2]+(q[2]-p[2])*t))
    if track: out.append((track[-1][0],track[-1][1],track[-1][2]))
    return out
TOL=0.75
results=[]
for c in acc:
    track=c['walk'].get('track',[])
    ss=samples(track)
    hole=[]; inside=0; run=[]; runs=[]; fullhole=[]; anynav=0
    for x,z,y in ss:
        ys=covered(x,z,y)
        if ys: anynav+=1
        ok=any(abs(v-y)<=TOL for v in ys)
        if ok:
            inside+=1
            if run: runs.append(run); run=[]
        else:
            # distance to nearest navmesh height if any (for diagnostics)
            hd=min([abs(v-y) for v in ys],default=None)
            run.append((round(x,2),round(z,2),round(y,2),None if hd is None else round(hd,2)))
            hole.append((round(x,2),round(z,2),round(y,2)))
    if run: runs.append(run)
    long_runs=[r for r in runs if len(r)*0.05>=0.30]
    results.append({
        'case_id':c['case_id'],'extra':c['extra'],'samples':len(ss),'inside':inside,
        'outside_samples':len(ss)-inside,'max_outside_run_m':round(max([len(r)*0.05 for r in runs],default=0),2),
        'long_runs':[round(len(r)*0.05,2) for r in long_runs],
        'clean':len(long_runs)==0,
        'hole_cells':sorted(set((math.floor(x/0.5),math.floor(z/0.5)) for x,z,y in hole)),
    })
json.dump({'region':region,'tolerance_m':TOL,'results':results},open(f'.path_audit/{region}_walk_holes_exact.json','w'),indent=1)
clean=[r for r in results if r['clean']]; dirty=[r for r in results if not r['clean']]
print('accepted',len(results),'clean',len(clean),'hole-crossing',len(dirty))
print('clean top:')
for r in sorted(clean,key=lambda r:-r['extra'])[:20]:
    print(' ',r['case_id'],'extra',round(r['extra'],2),'maxrun',r['max_outside_run_m'])
print('dirty top:')
for r in sorted(dirty,key=lambda r:-r['max_outside_run_m'])[:40]:
    print(' ',r['case_id'],'extra',round(r['extra'],2),'maxrun',r['max_outside_run_m'],'outside',r['outside_samples'],'/',r['samples'],'cells',len(r['hole_cells']))
