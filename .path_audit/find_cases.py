#!/usr/bin/env python3
import sys, json, math, time, itertools, random
from collections import defaultdict
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import analyze
from nav_graph import Graph

def load_physical(region):
    p=defaultdict(list)
    for line in open(f'.path_audit/{region}_physical.tsv'):
        if line[0]=='#': continue
        ix,iz,h=map(int,line.split()); p[(ix,iz)].append(h/1000.0)
    return p

def clusters(cells):
    keys={(x,z) for x,z,h in cells}
    seen=set(); comps=[]
    for k in keys:
        if k in seen: continue
        q=[k]; seen.add(k); c=[]
        while q:
            u=q.pop(); c.append(u)
            for dx in(-1,0,1):
                for dz in(-1,0,1):
                    if dx==dz==0: continue
                    v=(u[0]+dx,u[1]+dz)
                    if v in keys and v not in seen:
                        seen.add(v); q.append(v)
        comps.append(c)
    comps.sort(key=len,reverse=True)
    return comps

def main(region, outname=None):
    root=Path(__file__).resolve().parent.parent
    nav=analyze.parse_nav(str(root/'backend_v2'/'maps'/f'{region}.nav'))
    g=Graph(nav)
    srv=defaultdict(list)
    for i,(x,y,h,e) in enumerate(nav['nodes']): srv[(x,y)].append((i,h/1000.0))
    diff=json.load(open(f'.path_audit/{region}_diff.json'))
    phys=load_physical(region)
    # Keep navmesh cells that the client physically supports.
    miss=[]
    for x,z,h in diff['navmesh_only']:
        if any(abs(h-v)<=0.80 for v in phys.get((x,z),[])):
            miss.append((x,z,h))
    comps=clusters(miss)
    bycell=defaultdict(list)
    for x,z,h in miss: bycell[(x,z)].append(h)
    cases=[]
    total_pairs=0
    t0=time.time()
    for ci,c in enumerate(comps):
        cells=set(c)
        heights=defaultdict(list)
        for x,z in c: heights[(x,z)]=bycell[(x,z)]
        contacts=set()
        for x,z in c:
            for hh in heights[(x,z)]:
                for dx in(-1,0,1):
                    for dz in(-1,0,1):
                        if dx==dz==0: continue
                        for nid,nh in srv.get((x+dx,z+dz),[]):
                            if abs(nh-hh)<=1.25:
                                contacts.add(nid)
        if len(contacts)<2:
            continue
        nodes=sorted(contacts)
        pairs=set()
        if len(nodes)<=60:
            for a,b in itertools.combinations(nodes,2): pairs.add((a,b))
        else:
            for a in nodes:
                near=sorted(nodes,key=lambda b: (g.pos[a][0]-g.pos[b][0])**2+(g.pos[a][2]-g.pos[b][2])**2)
                for b in near[1:5]: pairs.add((min(a,b),max(a,b)))
                # a few farthest within 30m
                far=sorted(nodes,key=lambda b: -((g.pos[a][0]-g.pos[b][0])**2+(g.pos[a][2]-g.pos[b][2])**2))
                for b in far[:3]: pairs.add((min(a,b),max(a,b)))
        # exclude pairs too far, and limit huge pair sets
        scored=[]
        for a,b in list(pairs):
            ax,az,_=g.pos[a]; bx,bz,_=g.pos[b]
            eu=math.hypot(ax-bx,az-bz)
            if eu>30: continue
            # The pair must actually straddle the missing patch.  Choosing the
            # largest server detour among all boundary contacts can pick two
            # nodes on the same side; that produces a detour unrelated to the
            # patch and the direct walk never crosses the red cells.
            count=max(2,int(eu/0.25))
            hits=False
            for k in range(count+1):
                t=k/count
                cx=ax+(bx-ax)*t; cz=az+(bz-az)*t
                if (math.floor(cx/0.5),math.floor(cz/0.5)) in cells:
                    hits=True; break
            if not hits: continue
            p=g.path(a,b)
            if not p: continue
            total_pairs+=1
            sl=g.length(p)
            extra=sl-eu
            scored.append((extra,sl,eu,a,b,p))
        if not scored: continue
        scored.sort(reverse=True,key=lambda z:z[0])
        # retain the top pair and a locally-short pair if it also detours
        top=scored[0]
        extra,sl,eu,a,b,p=top
        if extra < 1.0 or sl < eu*1.15:
            # maybe a shorter gap has a real detour even if extra small? report if >=.6
            if extra < 0.6: continue
        rec={
            'cluster':ci,'size':len(c),
            'bbox':[min(x for x,z in c)*.5,(max(x for x,z in c)+1)*.5,min(z for x,z in c)*.5,(max(z for x,z in c)+1)*.5],
            'a':a,'b':b,'a_pos':list(g.pos[a]),'b_pos':list(g.pos[b]),
            'euclid':eu,'server_length':sl,'extra':extra,'ratio':sl/eu if eu else 0,
            'server_path':[list(g.pos[n]) for n in p],
            'contacts':len(contacts),'pairs_eval':len(scored),
            'missing_cells':[[x,z,h] for x,z,h in miss if (x,z) in cells],
        }
        cases.append(rec)
    cases.sort(key=lambda c:(c['extra'],c['size']), reverse=True)
    out={'region':region,'cases':cases,'contact_clusters':sum(1 for c in comps if len(c)>0),'pairs_eval':total_pairs,'seconds':time.time()-t0}
    outname=outname or f'.path_audit/{region}_candidates.json'
    json.dump(out,open(outname,'w'))
    print(region,'cases',len(cases),'pairs_eval',total_pairs,'seconds',round(time.time()-t0,2))
    for c in cases[:20]:
        print('cl',c['cluster'],'size',c['size'],'contacts',c['contacts'],'extra',round(c['extra'],2),'ratio',round(c['ratio'],2),'A',tuple(round(v,1) for v in c['a_pos']),'B',tuple(round(v,1) for v in c['b_pos']))
if __name__=='__main__': main(sys.argv[1])
