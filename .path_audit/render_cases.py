#!/usr/bin/env python3
import json,base64,io,sys,math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from scipy.ndimage import distance_transform_edt
import render_diff
import analyze

FONT_B='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
FONT_R='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'

def font(size,bold=True):
    return ImageFont.truetype(FONT_B if bold else FONT_R,size)

def world_to_px(x,z,origin,step):
    return ((x-origin[0])/step, (z-origin[1])/step)

def crop_for(points, world_size, origin, step):
    xs=[p[0] for p in points]; zs=[p[1] for p in points]
    cx=(min(xs)+max(xs))/2; cz=(min(zs)+max(zs))/2
    w=max(max(xs)-min(xs)+6.0, world_size)
    h=max(max(zs)-min(zs)+6.0, world_size)
    if w/h>1.4: h=w/1.4
    side=max(w,h)
    w=side; h=side
    x0=cx-w/2; z0=cz-h/2
    return x0,z0,w,h

def draw_case(region, case, walk, route_pts, out_path, detail=False, size=1000):
    bg,origin,step=render_diff.load_chart(region)
    base=Image.new('RGB',bg.size).convert('RGBA')
    # transparent background, map placed directly
    if detail:
        pts=[case['a_pos'],case['b_pos']]+[[x*.5,z*.5] for x,z,h in case['missing_cells']]
        pts=[(p[0],p[1]) for p in pts]
        x0,z0,w,h=crop_for(pts, 8.0, origin, step)
    else:
        pts=[case['a_pos'],case['b_pos']]+[(p[0],p[1]) for p in route_pts]+[(p[0],p[1]) for p in walk.get('track',[])]
        pts=[(p[0],p[1]) for p in pts]
        x0,z0,w,h=crop_for(pts, 24.0, origin, step)
    # Clip to map bounds with a margin.
    map_w=bg.width*step; map_h=bg.height*step
    if x0<origin[0]: x0=origin[0]
    if z0<origin[1]: z0=origin[1]
    if x0+w>origin[0]+map_w: x0=origin[0]+map_w-w
    if z0+h>origin[1]+map_h: z0=origin[1]+map_h-h
    # pixel crop in source, then upscale to output
    px0=world_to_px(x0,z0,origin,step)
    px1=world_to_px(x0+w,z0+h,origin,step)
    src=bg.crop((int(px0[0]),int(px0[1]),int(px1[0]),int(px1[1]))).resize((size,size),Image.Resampling.LANCZOS)
    canvas=src.convert('RGBA')
    # We want consistent aspect: crop already forced 1.4-ish but resize square stretches. Recompute to square.
    # Crop square in world units to avoid stretch.
    # (redone above would be cleaner; preserve current for code simplicity in first pass)
    dr=ImageDraw.Draw(canvas,'RGBA')
    def to_px(p):
        return ((p[0]-x0)/w*size, (p[1]-z0)/h*size)
    # Straight A-B reference line
    ap=to_px((case['a_pos'][0],case['a_pos'][1])); bp=to_px((case['b_pos'][0],case['b_pos'][1]))
    for t in range(0,21,2):
        pa=(ap[0]+(bp[0]-ap[0])*t/20, ap[1]+(bp[1]-ap[1])*t/20)
        pb=(ap[0]+(bp[0]-ap[0])*min(21,t+1)/20, ap[1]+(bp[1]-ap[1])*min(21,t+1)/20)
        dr.line([pa,pb],fill=(255,255,255,230),width=max(2,size//300))
    # Missing cells (centers)
    for x,z,hh in case['missing_cells']:
        cx=(x+.5)*.5; cz=(z+.5)*.5
        px,py=to_px((cx,cz))
        cell=0.5/w*size
        dr.rectangle([px-cell/2,py-cell/2,px+cell/2,py+cell/2],fill=(235,45,45,175),outline=(255,90,90,255),width=1)
    # Server route
    if len(route_pts)>=2:
        pts=[to_px((p[0],p[1])) for p in route_pts]
        dr.line(pts,fill=(255,140,0,230),width=max(3,size//220),joint='curve')
        for a,b in zip(pts,pts[1:]):
            # arrow at midpoint of some segments
            mx=(a[0]+b[0])/2;my=(a[1]+b[1])/2
            ang=math.atan2(b[1]-a[1],b[0]-a[0])
            al=size//95
            for s in (-1,1):
                dr.line([mx,my,(mx-al*math.cos(ang+s*.55),my-al*math.sin(ang+s*.55))],fill=(255,140,0,230),width=max(2,size//260))
    # Actual client track
    track=walk.get('track',[])
    if len(track)>=2:
        pts=[to_px((p[0],p[1])) for p in track]
        dr.line(pts,fill=(0,235,255,255),width=max(5,size//130),joint='curve')
    # A/B markers
    for label,pt,col in [('A',case['a_pos'],(70,255,100,255)),('B',case['b_pos'],(90,150,255,255))]:
        px,py=to_px((pt[0],pt[1]))
        r=size//70
        dr.ellipse([px-r-2,py-r-2,px+r+2,py+r+2],fill=(0,0,0,200))
        dr.ellipse([px-r,py-r,px+r,py+r],fill=col,outline=(255,255,255,255),width=2)
        ft=font(size//38)
        dr.text((px+r+4,py-r-4),label,font=ft,fill=(255,255,255,255),stroke_width=3,stroke_fill=(0,0,0,220))
    # Legend and title
    ft=font(size//44)
    ft2=font(size//58,False)
    title='Overview' if not detail else 'Detail'
    text=f"{region} case {case.get('case_id','?')}  ·  {title}  ·  server +{case.get('walk_extra',case['extra']):.1f} m vs walk"
    dr.rectangle([0,0,size,size//18],fill=(0,0,0,185))
    dr.text((size//60,size//90),text,font=ft,fill=(255,255,255,255))
    legend_y=size-size//10
    dr.rectangle([0,legend_y,size,size],fill=(0,0,0,190))
    dr.text((size//60,legend_y+size//100),'white straight   cyan client walk   orange server route   red missing nav cells',font=ft2,fill=(255,255,255,240))
    canvas.convert('RGB').save(out_path,quality=92)


def load_navdata(region):
    nm=json.load(open(f'.path_audit/navmesh/{region}_navmesh.json'))
    nav=analyze.raster_navmesh(nm)
    xs=[k[0] for k in nav]; zs=[k[1] for k in nav]
    x0,x1=min(xs),max(xs); z0,z1=min(zs),max(zs)
    mask=np.zeros((x1-x0+1,z1-z0+1),dtype=bool)
    for x,z in nav: mask[x-x0,z-z0]=True
    dist=distance_transform_edt(~mask)
    return {'x0':x0,'x1':x1,'z0':z0,'z1':z1,'dist':dist}

def track_nav_gap(navdata, track):
    x0,x1,z0,z1,dist=navdata['x0'],navdata['x1'],navdata['z0'],navdata['z1'],navdata['dist']
    mx=0.0
    for p in track:
        ix,iz=math.floor(p[0]/0.5),math.floor(p[1]/0.5)
        if x0<=ix<=x1 and z0<=iz<=z1:
            mx=max(mx,float(dist[ix-x0,iz-z0]))
        else:
            mx=max(mx,999.0)
    return mx*0.5

def track_hits_patch(case, track):
    # Distance from the real client walk to the centers of the candidate's
    # missing cells, with a height check so another floor does not count.
    hits=0
    for mx,my,mh in case['missing_cells']:
        cx=(mx+.5)*0.5; cz=(my+.5)*0.5
        best=1e9; besty=0.0
        for i in range(1,len(track)):
            ax,az,ay=track[i-1]; bx,bz,by=track[i]
            dx=bx-ax; dz=bz-az
            den=dx*dx+dz*dz
            t=0.0 if den<1e-12 else max(0.0,min(1.0,((cx-ax)*dx+(cz-az)*dz)/den))
            px=ax+dx*t; pz=az+dz*t; py=ay+(by-ay)*t
            dd=(px-cx)**2+(pz-cz)**2
            if dd<best:
                best=dd; besty=py
        if math.sqrt(best)<=0.40 and abs(besty-mh)<=0.85:
            hits+=1
    return hits

def load_routes(region):
    p=Path(f'.path_audit/{region}_server_routes.json')
    if not p.exists(): return None
    rs=json.load(open(p))
    return rs

def main(region):
    cases=json.load(open(f'.path_audit/{region}_candidates.json'))['cases']
    walk=json.load(open(f'.path_audit/{region}_walk_all.json'))['results']
    routes=load_routes(region)
    import shutil
    outdir=Path(f'.path_audit/report/{region}/cases')
    if outdir.exists(): shutil.rmtree(outdir)
    outdir.mkdir(parents=True,exist_ok=True)
    navdata=load_navdata(region)
    accepted=[]; rejected=[]
    for i,(c,w) in enumerate(zip(cases,walk)):
        c=dict(c)
        route=[]
        if routes and i < len(routes) and routes[i]['route']:
            route=[[x/1000,y/1000,h/1000] for x,y,h in routes[i]['route']]
        else:
            route=c['server_path']
        track=w.get('track',[])
        track_len=sum(math.dist(track[j-1],track[j]) for j in range(1,len(track))) if len(track)>1 else 0.0
        gap=track_nav_gap(navdata,track) if track else 0.0
        hits=track_hits_patch(c,track) if track else 0
        a_y=ctypes_y=0.0
        a_y=float(c['a_pos'][2]); b_y=float(c['b_pos'][2])
        y_min=w.get('y_min', min([p[2] for p in track]) if track else min(a_y,b_y))
        server_len=float(c['server_length'])
        walk_extra=server_len-track_len
        reasons=[]
        if not w.get('walk_ok'): reasons.append('direct walk failed')
        if w.get('start_ok') is False: reasons.append('start failed')
        end_dist=w.get('end_distance')
        if end_dist is None and w.get('end'):
            ex,ez,ey=w['end']; end_dist=math.sqrt((ex-c['b_pos'][0])**2+(ey-c['b_pos'][2])**2+(ez-c['b_pos'][1])**2)
        if end_dist is not None and end_dist>0.36: reasons.append(f'ended {end_dist:.2f} m from B')
        if y_min < min(a_y,b_y)-0.85: reasons.append('walk dropped below the endpoint floor')
        if hits==0: reasons.append('direct walk never entered the missing patch')
        if walk_extra<=0.25: reasons.append(f'server is not longer than the real client walk ({walk_extra:+.2f} m)')
        if reasons:
            rejected.append({'candidate_index':i,'cluster':c.get('cluster'),'a_pos':c.get('a_pos'),'b_pos':c.get('b_pos'),'extra_vs_line':c.get('extra'),'server_length':server_len,'client_walk_length':track_len,'walk_extra':walk_extra,'walk_ok':w.get('walk_ok'),'reasons':reasons})
            continue
        c.update({'walk_extra':walk_extra,'client_walk_length':track_len,'client_nav_gap_m':gap,'client_nav_clean':gap<=0.5,'track_patch_hits':hits})
        accepted.append({**c,'walk':w,'route':route})
    accepted.sort(key=lambda c:(c['walk_extra'],c['extra']),reverse=True)
    for n,c in enumerate(accepted,1):
        c['case_id']=f'{region}-{n:03d}'
        draw_case(region,c,c['walk'],c['route'],outdir/f"{c['case_id']}_overview.png",False)
        draw_case(region,c,c['walk'],c['route'],outdir/f"{c['case_id']}_detail.png",True)
    json.dump({'region':region,'cases':accepted,'rejected':rejected},open(outdir.parent/f'{region}_accepted.json','w'))
    print('rendered',len(accepted),'cases;',len(rejected),'validated-but-rejected, to',outdir)
if __name__=='__main__': main(sys.argv[1])
