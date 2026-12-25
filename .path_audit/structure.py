#!/usr/bin/env python3
import sys,json
from collections import defaultdict
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import analyze

def main(region):
    root=Path(__file__).resolve().parent.parent
    nav=analyze.parse_nav(str(root/'backend_v2'/'maps'/f'{region}.nav'))
    diff=json.load(open(f'.path_audit/{region}_diff.json'))
    # Build server cell map and physical cell set.
    srv=defaultdict(list)
    for x,y,h,e in nav['nodes']: srv[(x,y)].append(h/1000.0)
    phys=defaultdict(list)
    for line in open(f'.path_audit/{region}_physical.tsv'):
        if line[0]=='#': continue
        ix,iz,h=map(int,line.split()); phys[(ix,iz)].append(h/1000.0)
    miss=[(x,z,h) for x,z,h in diff['navmesh_only']]
    bycell=defaultdict(list)
    for x,z,h in miss: bycell[(x,z)].append(h)
    keys=set((x,z) for x,z,h in miss); seen=set(); comps=[]
    for k in keys:
        if k in seen: continue
        q=[k]; seen.add(k); c=[]
        while q:
            u=q.pop(); c.append(u)
            for dx in (-1,0,1):
                for dz in (-1,0,1):
                    if dx==dz==0: continue
                    v=(u[0]+dx,u[1]+dz)
                    if v in keys and v not in seen: seen.add(v); q.append(v)
        comps.append(c)
    comps.sort(key=len,reverse=True)
    findings=[]
    for c in comps:
        if len(c)<20: continue
        contacts=0
        for x,z in c:
            for hh in bycell[(x,z)]:
                for dx in(-1,0,1):
                    for dz in(-1,0,1):
                        if dx==dz==0: continue
                        for nh in srv.get((x+dx,z+dz),[]):
                            if abs(nh-hh)<=0.95: contacts+=1
        if contacts==0:
            xs=[x for x,z in c]; zs=[z for x,z in c]
            hs=[h for x,z in c for h in bycell[(x,z)]]
            findings.append({'cells':len(c),'bbox':[min(xs)*.5,(max(xs)+1)*.5,min(zs)*.5,(max(zs)+1)*.5],'height_range':[min(hs),max(hs)]})
    links=[{'a':[a[0]/1000,a[1]/1000,a[2]/1000],'b':[c[0]/1000,c[1]/1000,c[2]/1000],'bidirectional':bool(bi)} for a,c,bi in nav['links']]
    out={'region':region,'no_server_contact_large_clusters':findings,'links':links}
    json.dump(out,open(f'.path_audit/{region}_structure.json','w'))
    print('structure',region,'no-contact clusters',len(findings),'links',len(links))
if __name__=='__main__': main(sys.argv[1])
