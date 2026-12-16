"""Generate the Flying Islands terrain and prop batches. Python + shapely >=2.1.
Coordinates traced in the 740 px review of the original 96 tile map.
Run from project root, followed by tools/build_archipelago.py in Blender.
"""
import json,random,math,gzip
from pathlib import Path
from math import sin,cos,pi,tau,atan2,hypot
import shapely as S
from shapely import Point,Polygon,LineString,box
from collections import defaultdict
from PIL import Image,ImageDraw,ImageFilter
mask=Image.new("L",(2048,2048),255)
def paint(poly,value):
    for sub in S.get_parts(poly):
        if sub.is_empty or sub.geom_type!='Polygon':continue
        ImageDraw.Draw(mask).polygon([((x+128)*8,(z+128)*8) for x,z in sub.exterior.coords],fill=value)

R=random.Random(8462)
rand=R.uniform
choice=R.choice
def xy(x,y):return ((x-370)/2.96,(y-370)/2.96)
def island(y,coords):
    p=Polygon([xy(*v) for v in zip(*[iter(coords)]*2)])
    return p.buffer(-2).buffer(2,quad_segs=3).simplify(.22).segmentize(2.4),y
lands=[
island(0,[230,326,253,258,277,242,300,247,326,194,365,176,410,192,456,211,489,266,503,302,489,373,494,426,454,465,374,480,306,472,252,423,239,372]),
island(4,[69,335,81,303,130,287,163,301,184,333,171,394,145,414,92,405,68,380]),
island(7,[591,324,615,292,674,288,700,329,690,387,623,420,578,390]),
island(10,[0,0,157,0,156,56,131,105,87,159,44,183,0,173]),
island(4,[282,91,312,35,371,27,410,59,403,125,373,140,302,130]),
island(12,[530,0,740,0,740,180,675,192,637,146,555,105,531,76]),
island(2,[506,482,536,447,602,452,621,484,592,525,552,552,504,523]),
island(6,[0,520,99,540,184,577,239,623,281,705,276,740,0,740]),
island(3,[350,590,368,549,414,529,467,547,491,591,472,650,426,689,372,662]),
island(7,[492,694,543,655,586,640,604,574,662,549,692,488,740,469,740,740,486,740]),
island(1,[254,211,275,178,308,178,322,211,300,230,263,225]),
island(5,[526,209,544,175,572,172,590,226,568,249,536,238])]
bridges=[(0,1,(315,344),(104,344)),(0,2,(422,335),(653,335)),(3,4,(90,88),(357,88)),(4,5,(350,88),(658,88)),(2,5,(655,350),(655,56)),(0,6,(429,382),(568,510)),(6,8,(568,482),(412,623)),(6,9,(560,481),(656,651)),(7,8,(203,702),(410,551)),(1,3,(131,338),(60,78)),(0,4,(387,253),(387,64)),(1,7,(155,344),(155,609)),(0,10,(279,292),(290,195)),(0,11,(404,288),(564,213)),(8,9,(452,611),(559,710))]
# A single continuous walkable skin, stone undersides, and separate visual layers.
groups=defaultdict(list)
def face(g,pts,c):groups[g].append([[[round(float(k),4) for k in v] for v in pts],c])
def rad(a,r=1):return (r*cos(a),r*sin(a))
def pt(p,y):return (p[0],p[1],y)
def polar(p,a,r,h):return (p[0]+cos(a)*r,p[1]+sin(a)*r,p[2]+h)
def join(g,a,b,c):
    for i in range(len(a)):face(g,[a[i-1],a[i],b[i],b[i-1]],choice(c) if isinstance(c,list) else c)
def ring(p,r,n,off=0):return [polar(p,tau*i/n+off,r,0) for i in range(n)]
def stem(g,path,radii,c,n=7):
    for i,(p,q) in enumerate(zip(path,path[1:])):
        dx,dz,dy=[b-a for a,b in zip(p,q)]
        a=atan2(dz,dx); b=atan2(dy,hypot(dx,dz))
        def loop(v,r):
            return [(v[0]-sin(a)*x-cos(a)*sin(b)*y,v[1]+cos(a)*x-sin(a)*sin(b)*y,v[2]+cos(b)*y) for x,y in (rad(j*tau/n,r) for j in range(n))]
        u,v=loop(p,radii[i]),loop(q,radii[i+1])
        join(g,u,v,c)
        if i==0:face(g,u[::-1],c[0] if isinstance(c,list) else c)
        face(g,v,c[0] if isinstance(c,list) else c)
def gem(g,p,w,h,c,n=6,lean=(0,0)):
    rows=[ring((p[0]+lean[0]*t,p[1]+lean[1]*t,p[2]+t*h),w*r,n,.23*t) for t,r in [(0,.72),(.68,1),(1,.009)]]
    join(g,rows[0],rows[1],c);join(g,rows[1],rows[2],c)
def orb(g,p,r,h,c,n=7):
    last=None
    for t,w in [(-1,.03),(-.42,.84),(.22,1),(.78,.61),(1,.03)]:
        row=ring(polar(p,0,0,h*t),r*w,n,t*.32)
        if last:join(g,last,row,c)
        last=row
def cliff(p,y,depth):
    cx,cz=p.centroid.coords[0]
    border=list(p.exterior.coords)[:-1]
    last=None
    for k,(scale,drop,pal) in enumerate([(1,0,[]),(1.003,.045,['fff2d6','e7dbba','efebce']),(.98,.11,['d3c2a8','d3bda5','afa8a5']),(.92,.33,['827d90','736e80','9a92a0']),(.65,.62,['505477','5d6386','434c70']),(.13,1,['343955','49516d'])]):
        row=[]
        for x,z in border:
            f=scale if k<2 else scale+rand(-.047,.047)
            row.append((cx+(x-cx)*f,cz+(z-cz)*f,y-depth*drop*rand(.8,1.15)))
        if last:join('Escarpment',last,row,pal)
        last=row
    face('Escarpment',last,'343955')
    for x,z in border[::4]:
        gem('Escarpment',(x,z,y-.42),rand(.4,1.1),-rand(1.7,depth*.52),['857c90','aca1a1','d3c3ae'])
for p,y in lands:cliff(p,y,rand(14,26))
paths=defaultdict(list)
spans=[]
for i,j,A,B in bridges:
    P,y=lands[i];Q,h=lands[j]
    line=LineString([xy(*A),xy(*B)])
    a=line.intersection(P).coords[-1];b=line.intersection(Q).coords[0]
    paths[i].append(LineString([a,xy(*A)]));paths[j].append(LineString([b,xy(*B)]))
    L=math.dist(a,b);angle=atan2(b[1]-a[1],b[0]-a[0])
    print(i,j,round(L,1),round((h-y)/L,2))
    spans.append([*a,y,*b,h])
    def at(t,w=0,u=0):
        s=t/L
        return (a[0]+t*cos(angle)-w*sin(angle),a[1]+t*sin(angle)+w*cos(angle),y+(h-y)*s-.36*sin(pi*s)+u)
    n=math.ceil(L/.49)
    for k in range(n):
        l=k*L/n;r=(k+1)*L/n
        if not k:l-=.46
        if k==n-1:r+=.46
        w=rand(2.19,2.38)
        face('SkyFloor',[at(l,-2.14),at(l,2.14),at(r,2.14),at(r,-2.14)],'664037')
        face('Planks',[at(l,-w,.045),at(l,w,.045),at(r-.024,w,.045),at(r-.024,-w,.045)],choice(['b6734a','945137','cc8958','a26147']))
    for s in [-1,1]:
        count=math.ceil(L/3.5)
        stem('Planks',[at(k*L/count,s*1.83,-.18) for k in range(count+1)],[.25]*(count+1),'543034')
        for k in range(count+1):
            t=L*k/count
            post=abs(k-count/2)==count/2
            top=1.8 if post else 1.14
            stem('Planks',[at(t,2*s,-.6),at(t,2*s,top)],[.17,.145],'643840')
            for d in [.24,.47,top-.12]:stem('Planks',[at(t,2*s,d),at(t,2*s,d+.07)],[.191,.191],'ecbb69')
            if post:gem('Prisms',at(t,2*s,top),.24,.64,'72faff')
            if k<count:
                for d in [.59,1.04]:
                    stem('Planks',[at(t+f*L/count,s*2,d-.18*sin(f*pi)) for f in [0,.25,.5,.75,1]],[.05]*5,'e6b66e',5)
# Separate pools with spillways cut through each rim.
pools=defaultdict(list)
for i,x,z,w,d,dx,dz in [(0,359,432,13,6,0,1),(1,118,378,6,4,0,1),(2,630,381,6,4,0,1),(4,341,105,9,4,0,1),(6,553,513,6,4,0,1),(8,412,640,8,6,0,1),(3,50,117,6,5,-1,0),(5,689,125,8,6,0,1),(7,145,668,10,7,0,1),(9,669,664,10,6,1,0)]:
    land,y=lands[i];a,b=xy(x,z)
    pond=Polygon([(a+w*cos(j*tau/32)*(1+.12*sin(5*j*tau/32)),b+d*sin(j*tau/32)) for j in range(32)])
    end=LineString([(a,b),(a+dx*56,b+dz*56)]).intersection(land).coords[-1]
    u,v=end[0]+1.25*dx,end[1]+1.25*dz
    pool=pond.union(LineString([(a,b),(u,v)]).buffer(1.6,cap_style='flat'))
    pools[i].append(pool)
    for t in S.constrained_delaunay_triangles(pool).geoms:face('Lagoon',[pt(q,y-.105) for q in t.exterior.coords[:-1]],'42d7de')
    spray=random.Random(i)
    for k in range(90):
        depth=spray.uniform(.5,16)
        f=spray.uniform(-2.44,2.44)
        offset=.86+.18*depth+spray.uniform(-.23,.52)
        q=(u+dx*offset-dz*f,v+dz*offset+dx*f,y-depth)
        gem('Spray',q,spray.uniform(.02,.076),spray.uniform(.08,.44),'bcf6ff',4)
    for k in range(15):
        f=(k-7)*.215
        def drop(x,z,h):return (u+dx*x-dz*z,v+dz*x+dx*z,y+h)
        last=None
        for X,Y in [(-.1,-.105),(.4,-.23),(.86,-.65),(1.2,-1.64),(1.74,-5),(2.45,-11),(3.3,rand(-23,-17))]:
            row=[drop(X,f+j,Y) for j in [-.11,.11]]
            if last:face('Cascade',last+row[::-1],choice(['83ebfe','c8ffff','52c8ed','32b6eb']))
            last=row
        orb('Foam',drop(rand(-.6,.27),f,-.05),rand(.12,.35),.14,'e4ffff',5)
anchors=[]
def grove(p,size):
    if size>=1.13:anchors.append([p[0],p[2],p[1],size,"tree"])
    wood=['743e40','a25642','cd8050','884340']
    a=rand(0,tau)
    def t(x,z,h):return polar(p,a+atan2(z,x),size*hypot(x,z),size*h)
    for k in range(6):
        ang=k*tau/6
        stem('Bark',[polar(p,ang,1.9*size,-.12),polar(p,ang+.28,.92*size,.44*size),polar(p,ang+.81,.42*size,1.34*size)],[.08*size,.32*size,.4*size],wood,6)
    for k in range(2):
        trunk=[t(.57*sin(j*1.14+k*pi)+.31*sin(j),.35*cos(j*1.14+k*pi),j*.69) for j in range(9)]
        if size>=1.13:
            # Open an arch around the rotating heart between the two roots.
            for j,width in enumerate([.76,1.14,1.2,1.03,.54],2):
                trunk[j]=polar(p,k*pi+.23*sin(j),size*width,size*j*.69)
        stem('Bark',trunk,[size*(.51-.034*j) for j in range(9)],wood,8)
    for k in range(6):
        angle=a+k*2.4
        reach=size*(2.5 if k<5 else .66)
        h=size*(rand(4.4,6.6) if k<5 else 7.3)
        tip=polar(p,angle,reach,h)
        stem('Bark',[t(0,0,4.35 if size>=1.13 else 2.6),polar(p,angle-.34,reach*.43,max(h*.58,4.1*size if size>=1.13 else 0)),polar(p,angle,reach*.9,h*.75),tip],[size*r for r in [.33,.28,.16,.07]],wood,6)
        for j in range(2):
            orb('Needles',polar(tip,j*2.8,.4*size,j*.41*size),(1.6-.42*j)*size,.85*size,['18605e','258777','309f85'] if j==0 else ['64dfaa','9eebbd','60cfa7'],7)
        for j in range(7):
            u=j*tau/7
            leaf=polar(tip,u,1.6*size,.04)
            face('Needles',[polar(tip,u-.32,.82*size,0),polar(tip,u,1.1*size,.5*size),polar(leaf,u,.38*size,-.42*size),polar(tip,u+.32,.82*size,0)],choice(['5ce3ae','31ae88','86dbac']))
        if k%2==0:
            end=polar(tip,angle,1.16*size,-1.7*size)
            stem('Bark',[polar(tip,angle,1.16*size,0),end],[.025,.018],'708b52',4)
            gem('Prisms',end,.13,-.41,'fff6ab',5)
def crystals(p,s):
    if p[2]>=0:anchors.append([p[0],p[2],p[1],s,"cluster"])
    for k in range(6):
        a=k*2.4
        w=s*rand(.38,.72)
        h=s*(3.7 if k==0 else rand(.7,2.72))
        q=polar(p,a,min(k,1)*s*.79,-.08)
        gem('Prisms',q,w,h,['23b8df','70edfa','459bcd','acfafa','477eba'],5,rad(a,h*rand(.13,.5)))
    for k in range(6):
        orb('Slate',polar(p,k,1.1*s,0),s*.55,s*.39,['46485f','64748a','94a7b3'],5)
dragons=[]
def dragon(p,a,s):
    index=len(dragons)
    dragons.append([p[0],p[2],p[1],a])
    group=f'Dragon_{index}'
    ivory=['d5c9ad','acabb1','e9e2c7','b2b1ad']
    def t(x,z,h):return polar(p,a+atan2(z,x),s*hypot(x,z),s*h)
    def rod(coords,rs,col=ivory,n=7):
        stem(group,[t(*q) for q in coords],[s*r for r in rs],col,n)
    for j in range(3):rod([(0,0,j*.33-.1),(0,0,j*.33+.28)],[2.25-j*.33]*2,'a39f9b' if j%2 else 'd5cbb0',10)
    path=[(1,1,-1.2),(2.8,1.5,-.4),(3.1,-.3,1.0),(1.65,-1.72,1.5),(-.2,-1.1,2.37),(0,0,3.8),(.42,.68,5.1),(.26,.41,6.55),(-.33,-.55,7.36),(-.4,-1.42,7.25)]
    rod(path,[.02,.16,.29,.45,.73,1.05,.72,.56,.58,.67])
    for k in range(5,9):
        x,z,h=path[k]
        rod([(x,z+.4,h),(x,z+1.6,h+.78)],[.36,.015])
    rod([(-.4,-1.2,7.25),(-.4,-2.14,7.24),(-.4,-3.17,6.92)],[.75,.52,.33])
    stem(f'Mandible_{index}',[t(-.4,-1.77,7),t(-.4,-2.98,6.53)],[.42,.19],ivory,7)
    for d in [-1,1]:
        rod([(-.4+d*.43,-1.23,7.54),(-.4+d*1.03,-.01,8.77)],[.26,.012])
        # Recessed sockets and swept brows frame the animated eyes.
        orb(group,t(-.4+d*.56,-1.86,7.43),.235*s,.178*s,'293449')
        rod([(-.4+d*.37,-2.23,7.55),(-.4+d*.69,-1.78,7.68),(-.4+d*.83,-1.29,7.74)],[.065,.145,.02],'eee0bf')
        for j in range(3):
            z=-2.41-j*.26
            rod([(-.4+d*.25,z,6.84-j*.065),(-.4+d*.25,z-.065,6.55-j*.065)],[.082,.008],'fff1cf')
        rod([(d*.5,-.22,4),(d*1.22,-.66,3.4),(d*1.16,-1.8,3.1)],[.41,.27,.15])
        for j in range(3):rod([(d*1.16,-1.8,3.1),(d*(.88+j*.29),-2.18,2.76)],[.105,.01])
        rod([(d*.65,.1,3.7),(d*2.4,.51,5.86),(d*4.5,.9,6.84),(d*7.9,.52,6.44)],[.52,.38,.24,.018])
        hub=(d*2.4,.51,5.86)
        edge=[(d*1.27,.1,1.22),(d*3,.16,2.06),(d*5.42,.2,2.42),(d*6.4,.45,4.13),(d*7.9,.52,6.44),(d*4.5,.9,6.84)]
        for j,(b,c) in enumerate(zip(edge,edge[1:])):
            mid=tuple((u+v)*.5 for u,v in zip(b,c))
            mid=(mid[0],mid[1]-.34,mid[2]+(.8 if j<4 else .06))
            for l,r in [(b,mid),(mid,c)]:face(group,[t(*hub),t(*l),t(*r)],choice(ivory))
            rod([hub,b],[.19,.018])
def ruin(p):
    for j in range(6):
        q=polar(p,j*pi/3,3,0)
        h=4.2 if j<3 else rand(.8,2.7)
        for y,w,d in [(0,.75,.32),(.32,.54,.27),(.59,.38,h-.59),(h,.59,.22)]:
            stem('Wyrms',[polar(q,0,0,y),polar(q,0,0,y+d)],[w,w],['a4adbb','d3d4c7','eff1d8'],8)
        if j<2:stem('Wyrms',[polar(q,0,0,h+.5),polar(p,(j+1)*pi/3,3,h+.5)],[.41,.41],'d6d4ca',4)
homes=[(92,-95,12),(-93,95,6),(-97,-102,10)]
for i,(p,y) in enumerate(lands):
    pools_here=S.union_all(pools[i])
    land=p.difference(pools_here)
    hub=[(0,0),(-83,-10),(92,-8),(-97,-102),(-8,-105),(92,-95),(63,37),(-93,95),(18,73),(96,106),(-28,-55),(63,-55)][i]
    trails=S.union_all([LineString([q.coords[0],hub]) for q in paths[i]] + paths[i])
    paint(p.buffer(-1.85),0)
    paint(trails.buffer(1.47),255)
    paint(pools_here.buffer(1.1),255)
    avoid=trails.buffer(3.4).union(Point(hub).buffer(10 if i in (0,3,5,7) else 4))
    vacant=land.buffer(-2).difference(avoid)
    holes=[]
    def place(x,z,r,force=False):
        global vacant
        if not force and not vacant.contains(Point(x,z)):return False
        vacant=vacant.difference(Point(x,z).buffer(r+3))
        if r>.55:holes.append(Point(x,z).buffer(r,quad_segs=3))
        return True
    for X,Z in {0:[(421,421),(280,283),(390,241)],10:[(286,206)],11:[(553,209)]}.get(i,[]):
        x,z=xy(X,Z)
        if place(x,z,1.16,True):grove((x,z,y),1.39)
    for X,Z,A in {0:[(312,426,2.5),(447,259,1)],1:[(151,372,.6)],3:[(116,51,2.6)],5:[(589,92,-.6)],7:[(60,631,1.3)],9:[(563,702,2.5)],8:[(457,582,-1)]}.get(i,[]):
        x,z=xy(X,Z)
        place(x,z,2.18,True);dragon((x,z,y),A,1)
    if i in (0,3,5,7,9):
        x,z=xy(*{0:(443,375),3:(32,68),5:(658,42),7:(183,640),9:(625,686)}[i])
        place(x,z,3.52,True);ruin((x,z,y))
    x0,z0,x1,z1=p.bounds
    for j in range(int(p.area/28)):
        x=rand(x0,x1);z=rand(z0,z1);s=rand(.63,1.31)
        k=R.randrange(6)
        if not place(x,z,s*(.89 if k<3 else 1.18)):continue
        pos=(x,z,y)
        if k<2:grove(pos,s)
        elif k<=3:crystals(pos,s)
        else:
            for n in range(4):orb('Slate',polar(pos,n,rand(.2,1.2),.2),rand(.5,1.29)*s,rand(.45,1.57)*s,['51647a','8195a3','465775','a1b8c5'],6)
    for hole in holes:
        face('RootSoil',[pt(q,y-.025) for q in hole.exterior.coords[:-1]],'458975')
    land=land.difference(S.union_all(holes))
    # Cut into small cells for vertex-painted flecks, verge and winding paths.
    for x in range(math.floor(x0),math.ceil(x1),3):
        for z in range(math.floor(z0),math.ceil(z1),3):
            piece=land.intersection(box(x,z,x+3,z+3))
            if piece.area<.001:continue
            for tri in S.constrained_delaunay_triangles(piece).geoms:
                if tri.area<.00001:continue
                q=tri.centroid
                v=sin(q.x*.68+q.y*.38)+cos(q.y*.53)
                c='efeaca' if p.boundary.distance(q)<2.1 or trails.distance(q)<1.76+.35*v or q.distance(pools_here)<1.4 else ('51ab91' if v<.4 else '68bda0')
                face('SkyFloor',[pt(l,y) for l in S.orient_polygons(tri,exterior_cw=True).exterior.coords[:-1]],c)
    for j in range(int(p.area/1.26)):
        x,z=rand(x0,x1),rand(z0,z1)
        if not land.contains(Point(x,z)) or trails.distance(Point(x,z))<1.78:continue
        q=(x,z,y-.028)
        if j%15==0:
            for n in range(7):
                a=tau*n/7
                gem('Petals',polar(q,a,.22,0),.135,rand(.38,.94),choice(['838ee6','bcbaff','6c86de','4a7cbb']),4,rad(a,.31))
        else:
            for n in range(5):
                a=tau*n/5
                q1=polar(q,a,.16,0)
                face('Needles',[q,polar(q1,a+1.56,.092,0),polar(q,a,rand(.19,.62),rand(.15,.55))],choice(['238572','90dab2','bbecbd','44ad93']))
# Leave open air between islands. Only clouds belong beneath the bridges.
R.seed(921)
for j in range(165):
    x,z=rand(-173,173),rand(-173,173)
    for k in range(8):
        r=rand(3,10)
        orb('Nimbus',(x+rand(-11,11),z+rand(-6,6),rand(-33,-23)),r,r*.61,'ecfbff',8)
# Limestone overhangs frame the floating silhouettes. Use independent random
# streams so dressing never moves a collision hole or changes the walking grid.
R.seed(541)
for i,(p,y) in enumerate(lands):
    outer=p.exterior
    for j in range(int(outer.length/1.82)):
        pos=outer.interpolate(j*1.82)
        if any(q.distance(pos)<3 for q in paths[i]+pools[i]):continue
        x,z=pos.coords[0]
        a=atan2(z-p.centroid.y,x-p.centroid.x)
        q=(x,z,y-.14)
        r=rand(.77,1.73);h=rand(2,7)
        loop=ring(q,r,6)
        face('Bluffs',loop,'eedfc1')
        for f,w,dx,pal in [(.15,1.06,0,['dccbad','e4d7bf','efe5cb']),(.47,.87,-.2,['9d9194','aa9b9b','b8aea6']),(1,.18,-1.13,['747487','7f8299','687089'])]:
            next_row=ring(polar(q,a,dx,-h*f),r*w,6,f*.43)
            join('Bluffs',loop,next_row,pal);loop=next_row
        if j%3==0:
            tip=polar(q,a,r*.75,.04)
            for k in range(5):
                stem('Ivy',[polar(tip,a+k,.32,.01),polar(tip,a,.52,-.32),polar(tip,a,.66,-rand(.7,3.8))],[.18,.21,.01],['277d71','46b791','76bf90'],4)
        if j%9==0:
            gem('Prisms',polar(q,a,r,-1.32),.43,-rand(1.7,4.6),['469cdc','51d8fa','92f4fd'],5,rad(a,.44))
for x,z,y in homes:
    color='bc87fa' if x>0 else ('4fefff' if z>0 else 'ffc055')
    # Broken gilt orbit and three levitating, split spires.
    for j in range(36):
        a=j*tau/36
        q=(x,z,y+.033)
        face('Wyrms',[polar(q,a,6,0),polar(q,a+.149,6,0),polar(q,a+.149,6.34,0),polar(q,a,6.34,0)],'ceac69')
        if j%3==0:
            face('Prisms',[polar(q,a,5.23,0),polar(q,a+.046,5.82,0),polar(q,a,6.15,.016),polar(q,a-.046,5.82,0)],color)
    for k in [-1,0,1]:
        a=atan2(z,x)+k*.83
        base=polar(q,a,7,3.4)
        stem('Wyrms',[base,polar(base,0,0,1.55),polar(base,0,0,1.96)],[.01,.71,.65],['bbb5a8','868499','ebe5ce'])
        gem('Prisms',polar(base,0,0,1.94),.48,2.4 if k==0 else 1.65,color)
        for j in range(7):
            gem('Prisms',polar(base,j*tau/7,1.08,rand(.3,1.6)),.11,rand(.3,.72),color,4)

path=Path('art/archipelago')
path.mkdir(exist_ok=True)
(path/'.gdignore').touch()
with gzip.open(path/'batches.json.gz','wt') as f:json.dump(groups,f,separators=(',',':'))
print({k:len(v) for k,v in groups.items()})
mask.filter(ImageFilter.GaussianBlur(5)).save('assets/worlds/island/sky_paths.png')
Path('data/sky_spans.json').write_text(json.dumps([[round(t,4) for t in s] for s in spans]).replace('], [','],\n [')+'\n')
Path('data/sky_crystals.json').write_text(json.dumps([[round(v,3) for v in a[:4]]+[a[4]] for a in anchors]).replace('], [','],\n [')+'\n')
Path('data/sky_dragons.json').write_text(json.dumps(dragons,indent=2)+'\n')
