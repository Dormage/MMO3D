#!/usr/bin/env python3
"""Analyze connectivity of the exported client navmesh and locate accepted A/B pairs.
Writes only under .path_audit/."""
import json, math, sys
from collections import defaultdict
sys.path.insert(0,'.path_audit')
region='pines'
nm=json.load(open(f'.path_audit/navmesh/{region}_navmesh.json'))
V=nm['vertices_flat']; P=nm['navmesh_polygons']
# union-find on polygons sharing at least one vertex
parent=list(range(len(P)))
def find(x):
    while parent[x]!=x:
        parent[x]=parent[parent[x]]; x=parent[x]
    return x
def union(a,b):
    ra,rb=find(a),find(b)
    if ra!=rb: parent[rb]=ra
vfirst={}
for i,poly in enumerate(P):
    for v in poly:
        if v in vfirst: union(i,vfirst[v])
        else: vfirst[v]=i
comps=defaultdict(list)
for i in range(len(P)): comps[find(i)].append(i)
comps=sorted(comps.values(),key=len,reverse=True)
print('navmesh polygons',len(P),'components',len(comps),'sizes',[len(c) for c in comps[:20]])
# locate xz point / y in components with polygon test
polys=[]
for idx,poly in enumerate(P):
    vs=[(V[i*3],V[i*3+1],V[i*3+2]) for i in poly]
    polys.append((poly,vs,min(p[0] for p in vs),max(p[0] for p in vs),min(p[2] for p in vs),max(p[2] for p in vs),min(p[1] for p in vs),max(p[1] for p in vs)))
grid=defaultdict(list)
for idx,(poly,vs,x0,x1,z0,z1,y0,y1) in enumerate(polys):
    for gx in range(math.floor(x0/4),math.floor(x1/4)+1):
        for gz in range(math.floor(z0/4),math.floor(z1/4)+1):
            grid[(gx,gz)].append(idx)
def poly_y_at(vs,x,z):
    a=vs[0]
    for j in range(1,len(vs)-1):
        b=vs[j]; c=vs[j+1]
        d=(b[2]-c[2])*(a[0]-c[0])+(c[0]-b[0])*(a[2]-c[2])
        if abs(d)<1e-12: continue
        u=((b[2]-c[2])*(x-c[0])+(c[0]-b[0])*(z-c[2]))/d
        w=((c[2]-a[2])*(x-c[0])+(a[0]-c[0])*(z-c[2]))/d
        t=1-u-w
        if u>=-1e-6 and w>=-1e-6 and t>=-1e-6: return u*a[1]+w*b[1]+t*c[1]
def hits(x,z,y,tol=0.75):
    out=[]
    for idx in grid.get((math.floor(x/4),math.floor(z/4)),[]):
        poly,vs,x0,x1,z0,z1,y0,y1=polys[idx]
        if x<x0 or x>x1 or z<z0 or z>z1: continue
        yy=poly_y_at(vs,x,z)
        if yy is not None and abs(yy-y)<=tol: out.append(idx)
    return out
# component label per polygon
comp_of={}
for ci,c in enumerate(comps):
    for i in c: comp_of[i]=ci
acc=json.load(open(f'.path_audit/report/{region}/{region}_accepted.json'))['cases']
walk_exact={r['case_id']:r for r in json.load(open(f'.path_audit/{region}_walk_holes_exact.json'))['results']}
rows=[]
for c in acc:
    a=c['a_pos']; b=c['b_pos']
    ha=hits(a[0],a[1],a[2]); hb=hits(b[0],b[1],b[2])
    ca=sorted(set(comp_of[i] for i in ha)); cb=sorted(set(comp_of[i] for i in hb))
    rows.append({'case_id':c['case_id'],'extra':c['extra'],'a_components':ca,'b_components':cb,
                 'a_on_navmesh':bool(ha),'b_on_navmesh':bool(hb),
                 'same_component':bool(set(ca)&set(cb)),
                 'different_component':bool(ca and cb and not (set(ca)&set(cb))),
                 'exact_clean':walk_exact[c['case_id']]['clean'],'exact_run':walk_exact[c['case_id']]['max_outside_run_m']})
json.dump({'region':region,'polygon_components':len(comps),'component_sizes':[len(c) for c in comps],
           'results':rows},open(f'.path_audit/{region}_navmesh_components.json','w'),indent=1)
print('A/B on navmesh:',sum(1 for r in rows if r['a_on_navmesh']),sum(1 for r in rows if r['b_on_navmesh']),'of',len(rows))
print('different components:',sum(1 for r in rows if r['different_component']))
print('same component:',sum(1 for r in rows if r['same_component']))
print('A or B off navmesh:',sum(1 for r in rows if not (r['a_on_navmesh'] and r['b_on_navmesh'])))
print('top 20:')
for r in rows[:20]:
    print(' ',r['case_id'],'extra',round(r['extra'],2),'Acomp',r['a_components'],'Bcomp',r['b_components'],'same',r['same_component'],'off',not(r['a_on_navmesh'] and r['b_on_navmesh']),'exact_clean',r['exact_clean'],r['exact_run'])
