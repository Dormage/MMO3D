#!/usr/bin/env python3
import struct, json, math, sys, time
from collections import defaultdict, deque

STEP = 0.5
# Recast raises baked navigation surfaces above the real collision floor.  The
# production exporter resolves the floor with a ray from +0.36 m to -0.72 m
# around the navmesh point.  Matching navmesh cells to server nodes by a 0.30 m
# vertical delta created false coverage gaps at the typical Recast offset.
HEIGHT_TOL = 0.80

def parse_nav(path):
    b = open(path,'rb').read(); p=0
    magic,=struct.unpack_from('>i',b,p); p+=4
    ln,=struct.unpack_from('>i',b,p); p+=4
    region=b[p:p+ln].decode(); p+=ln
    step,=struct.unpack_from('>i',b,p); p+=4
    spawn=struct.unpack_from('>iii',b,p); p+=12
    sc,=struct.unpack_from('>i',b,p); p+=4
    services=[]
    for _ in range(sc):
        sid=struct.unpack_from('>i',b,p)[0]; p+=4
        pos=struct.unpack_from('>iii',b,p); p+=12
        services.append((sid,pos))
    n,=struct.unpack_from('>i',b,p); p+=4
    nodes=[]
    for i in range(n):
        x,y,h,e0,e1,e2,e3=struct.unpack_from('>7i',b,p); p+=28
        nodes.append((x,y,h,(e0,e1,e2,e3)))
    link_count,=struct.unpack_from('>i',b,p); p+=4
    links=[]
    for _ in range(link_count):
        a=struct.unpack_from('>iii',b,p); p+=12
        c=struct.unpack_from('>iii',b,p); p+=12
        bi=b[p]; p+=1
        links.append((a,c,bi))
    return dict(region=region, step_mm=step, spawn=spawn, services=services, nodes=nodes, links=links)

def raster_navmesh(navmesh):
    verts = navmesh['vertices_flat']
    polys = navmesh['navmesh_polygons']
    height_cells = defaultdict(list)
    t0=time.time()
    def v(i):
        return (verts[i*3], verts[i*3+1], verts[i*3+2])
    for poly in polys:
        if len(poly) < 3: continue
        a=v(poly[0])
        for j in range(1, len(poly)-1):
            b=v(poly[j]); c=v(poly[j+1])
            xmin=min(a[0],b[0],c[0]); xmax=max(a[0],b[0],c[0])
            zmin=min(a[2],b[2],c[2]); zmax=max(a[2],b[2],c[2])
            if abs((b[0]-a[0])*(c[2]-a[2])-(b[2]-a[2])*(c[0]-a[0])) < 1e-9:
                continue
            i0=math.floor(xmin/STEP); i1=math.floor(xmax/STEP)
            j0=math.floor(zmin/STEP); j1=math.floor(zmax/STEP)
            for ix in range(i0,i1+1):
                px=(ix+0.5)*STEP
                for iz in range(j0,j1+1):
                    pz=(iz+0.5)*STEP
                    # barycentric in XZ
                    d=(b[2]-c[2])*(a[0]-c[0])+(c[0]-b[0])*(a[2]-c[2])
                    if abs(d)<1e-12: continue
                    u=((b[2]-c[2])*(px-c[0])+(c[0]-b[0])*(pz-c[2]))/d
                    w=((c[2]-a[2])*(px-c[0])+(a[0]-c[0])*(pz-c[2]))/d
                    t=1-u-w
                    if u < -1e-6 or w < -1e-6 or t < -1e-6: continue
                    y=u*a[1]+w*b[1]+t*c[1]
                    height_cells[(ix,iz)].append(y)
    print('rasterized', len(height_cells), 'cells in %.2fs' % (time.time()-t0))
    # merge near-duplicate heights per cell, sort
    for k,ys in height_cells.items():
        ys.sort()
        merged=[]
        for y in ys:
            if not merged or abs(y-merged[-1]) > 0.15:
                merged.append(y)
        height_cells[k]=merged
    return height_cells

def main(region):
    nav=parse_nav(f'backend_v2/maps/{region}.nav')
    navmesh=json.load(open(f'.path_audit/navmesh/{region}_navmesh.json'))
    hc=raster_navmesh(navmesh)
    step=STEP
    # server nodes grouped by cell
    srv=defaultdict(list)
    for i,(x,y,h,edges) in enumerate(nav['nodes']):
        srv[(x,y)].append(h/1000.0)
    covered=0; srv_total=len(nav['nodes']); srv_missing=0
    missing_nodes=[]
    for (x,y),hs in srv.items():
        for h in hs:
            if any(abs(h-yy)<=HEIGHT_TOL for yy in hc.get((x,y),[])):
                covered+=1
            else:
                srv_missing+=1
                missing_nodes.append((x,y,h))
    mesh_missing=[]
    mesh_cells=0
    for (x,y),ys in hc.items():
        for yy in ys:
            mesh_cells+=1
            if not any(abs(yy-h)<=HEIGHT_TOL for h in srv.get((x,y),[])):
                mesh_missing.append((x,y,yy))
    print('region',region,'server nodes',srv_total,'covered by navmesh',covered,'server-only',srv_missing)
    print('navmesh cells',mesh_cells,'navmesh-only',len(mesh_missing))
    # clusters of navmesh-only cells in xz, ignoring height
    keys={(x,y) for x,y,_ in mesh_missing}
    seen=set(); comps=[]
    for k in keys:
        if k in seen: continue
        q=[k]; seen.add(k); c=[]
        while q:
            u=q.pop(); c.append(u)
            for dx,dz in ((1,0),(-1,0),(0,1),(0,-1)):
                v=(u[0]+dx,u[1]+dz)
                if v in keys and v not in seen:
                    seen.add(v); q.append(v)
        comps.append(c)
    comps.sort(key=len,reverse=True)
    print('navmesh-only xz comps',len(comps),'top sizes',[len(c) for c in comps[:20]])
    if comps:
        big=comps[0]
        xs=[c[0] for c in big]; zs=[c[1] for c in big]
        print('largest bbox',min(xs)*.5,(max(xs)+1)*.5,min(zs)*.5,(max(zs)+1)*.5)
        # heights of missing in first comp
        mh=[yy for x,y,yy in mesh_missing if (x,y) in set(big)]
        print('largest h range',min(mh),max(mh))
    json.dump({'region':region,'server_only':missing_nodes,'navmesh_only':mesh_missing}, open(f'.path_audit/{region}_diff.json','w'))
if __name__=='__main__':
    main(sys.argv[1])
