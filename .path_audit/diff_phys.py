#!/usr/bin/env python3
import sys,json,time
from collections import defaultdict,deque
import analyze
STEP=0.5

def load_phys(region):
    cells=defaultdict(list)
    for line in open(f'.path_audit/{region}_physical.tsv'):
        if line.startswith('#'): continue
        ix,iz,h=map(int,line.split())
        cells[(ix,iz)].append(h/1000.0)
    for k in cells: cells[k].sort()
    return cells

def main(region):
    srv=analyze.parse_nav(f'backend_v2/maps/{region}.nav')
    scells=defaultdict(list)
    for i,(x,y,h,e) in enumerate(srv['nodes']): scells[(x,y)].append(h/1000.0)
    pcells=load_phys(region)
    supported=0; unsupported=0; server_unsupported=0
    for cell,hs in pcells.items():
        sh=scells.get(cell,[])
        for h in hs:
            if any(abs(h-x)<=0.30 for x in sh): supported+=1
            else: unsupported+=1
    for cell,hs in scells.items():
        ph=pcells.get(cell,[])
        for h in hs:
            if not any(abs(h-x)<=0.30 for x in ph): server_unsupported+=1
    print('physical surfaces',sum(len(v) for v in pcells.values()),'supported',supported,'physical-only',unsupported,'server nodes not physical',server_unsupported)
    # count by sorted surfaces per cell
    print('cells', len(pcells), 'multi', sum(len(v)>1 for v in pcells.values()), 'maxlevels', max(len(v) for v in pcells.values()))
    # physical-only clusters ignoring height but adjacency 8
    only=set()
    for cell,hs in pcells.items():
        sh=scells.get(cell,[])
        for j,h in enumerate(hs):
            if not any(abs(h-x)<=0.30 for x in sh): only.add((cell[0],cell[1],round(h*10)))
    seen=set(); comps=[]
    for k in only:
        if k in seen: continue
        q=[k]; seen.add(k); c=[]
        while q:
            u=q.pop(); c.append(u)
            for dx in (-1,0,1):
                for dz in (-1,0,1):
                    if dx==0 and dz==0: continue
                    v=(u[0]+dx,u[1]+dz,u[2])
                    if v in only and v not in seen:
                        seen.add(v); q.append(v)
        comps.append(c)
    comps.sort(key=len,reverse=True)
    print('physical-only clusters',len(comps),'top',[len(c) for c in comps[:15]])
    if comps:
        c=comps[0]; xs=[x for x,z,h in c]; zs=[z for x,z,h in c]; hs=[h/10 for x,z,h in c]
        print('largest bbox', min(xs)*.5,(max(xs)+1)*.5,min(zs)*.5,(max(zs)+1)*.5,'h',min(hs),max(hs))
    json.dump({'region':region,'physical_only':list(only),'server_unsupported':server_unsupported},open(f'.path_audit/{region}_physical_only.json','w'))
if __name__=='__main__': main(sys.argv[1])
