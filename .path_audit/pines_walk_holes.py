#!/usr/bin/env python3
"""Postprocess accepted pines walk tracks against the client navmesh coverage.
Writes only under .path_audit/. Does not touch harness or game files."""
import json, math, sys
from collections import defaultdict
sys.path.insert(0,'.path_audit')
import analyze

region='pines'
acc=json.load(open(f'.path_audit/report/{region}/{region}_accepted.json'))['cases']
nm=json.load(open(f'.path_audit/navmesh/{region}_navmesh.json'))
hc=analyze.raster_navmesh(nm)
STEP=0.5
TOL=0.75
def sample(ax,az,bx,bz,spacing=0.05):
    d=math.hypot(bx-ax,bz-az)
    n=max(1,int(math.ceil(d/spacing)))
    return [(ax+(bx-ax)*i/n,az+(bz-az)*i/n) for i in range(n+1)]

def cell_has(ix,iz,y):
    ys=hc.get((ix,iz))
    return bool(ys) and any(abs(v-y)<=TOL for v in ys)

results=[]
for c in acc:
    track=c['walk'].get('track',[])
    cand_cells={(x,z) for x,z,h in c['missing_cells']}
    samples=[]
    if len(track)>=2:
        for p,q in zip(track,track[1:]):
            samples.extend(sample(p[0],p[1],q[0],q[1]))
    else:
        samples=[(track[0][0],track[0][1])] if track else []
    holes=[]; hole_runs=[]; run=[]
    total=0; inside=0
    seen=set()
    for (x,z),p in zip(samples,track and [None]*len(samples)):
        pass
    # interpolate y linearly for each sample
    idx=0
    # build samples with y by walking segments
    seg_samples=[]
    for p,q in zip(track,track[1:]):
        d=math.hypot(q[0]-p[0],q[1]-p[1])
        n=max(1,int(math.ceil(d/0.05)))
        for i in range(n):
            t=i/n
            seg_samples.append((p[0]+(q[0]-p[0])*t, p[1]+(q[1]-p[1])*t, p[2]+(q[2]-p[2])*t))
    if track:
        seg_samples.append((track[-1][0],track[-1][1],track[-1][2]))
    for x,z,y in seg_samples:
        total+=1
        ix=math.floor(x/STEP); iz=math.floor(z/STEP)
        ok=cell_has(ix,iz,y)
        if ok:
            inside+=1
            if len(run)>=1:
                hole_runs.append(run); run=[]
        else:
            run.append((ix,iz,x,z,y))
            if (ix,iz) not in seen:
                seen.add((ix,iz)); holes.append((ix,iz,round(y,2)))
    if run: hole_runs.append(run)
    # run lengths in metres approx
    def runs_len(runs):
        return [round(len(r)*0.05,2) for r in runs]
    long_runs=[r for r in hole_runs if len(r)*0.05>=0.30]
    results.append({
        'case_id':c['case_id'],'extra':c['extra'],'frames':c['walk'].get('frames'),
        'samples':total,'inside_samples':inside,'hole_cells':holes,
        'hole_cells_count':len(holes),'hole_runs_over_0.3m':runs_len(long_runs),
        'max_hole_run_m':round(max([len(r)*0.05 for r in hole_runs],default=0),2),
        'clean':len(long_runs)==0,
        'hole_cells_in_candidate':[(ix,iz) for ix,iz,y in holes if (ix,iz) in cand_cells],
        'track':track,
    })
json.dump({'region':region,'tolerance_m':TOL,'step_m':STEP,'results':results},
          open(f'.path_audit/{region}_walk_holes.json','w'),indent=1)
clean=[r for r in results if r['clean']]
dirty=[r for r in results if not r['clean']]
print('accepted',len(results),'clean',len(clean),'hole-crossing',len(dirty))
print('dirty cases:')
for r in sorted(dirty,key=lambda r:-r['max_hole_run_m'])[:60]:
    print(r['case_id'],'extra',round(r['extra'],2),'maxrun',r['max_hole_run_m'],'holecells',r['hole_cells_count'],'runs',r['hole_runs_over_0.3m'][:8])
