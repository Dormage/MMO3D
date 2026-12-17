import bpy, math, random
from math import sin,cos,pi,tau,atan2,hypot
from mathutils import Vector
from pathlib import Path
out=Path(__file__).parent
rng=random.Random(67)
s=bpy.data.scenes.new('Eclipse Court | Arena')
bpy.context.window.scene=s
s.unit_settings.system='METRIC'
def group(name):
    c=bpy.data.collections.new(name)
    s.collection.children.link(c)
    return c
floor=group('01 · Flagstones and eclipse inlay')
shell=group('02 · Parapets')
cover=group('03 · Cover | six mirrored walls')
gates=group('04 · Gates and spawn marks')
lights=group('05 · Moonlight and braziers')
views=group('06 · Views')
def obj(c,n,d):
    o=bpy.data.objects.new(n,d); c.objects.link(o);return o
mats=[]
def mat(name,rgb,metal=0,glow=0,stone=False):
    m=bpy.data.materials.new(name);m.use_nodes=True
    c=tuple((int(rgb[i:i+2],16)/255)**2.2 for i in [0,2,4])+(1,)
    m.diffuse_color=c
    nt=m.node_tree;p=nt.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=c;p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=.82-metal*.5
    p.inputs['Emission Color'].default_value=c;p.inputs['Emission Strength'].default_value=glow
    if stone and not globals().get("GAME_EXPORT"):
        n=nt.nodes.new('ShaderNodeTexNoise');n.inputs['Scale'].default_value=1.6;n.inputs['Detail'].default_value=5
        nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Object'],n.inputs['Vector'])
        r=nt.nodes.new('ShaderNodeValToRGB')
        for e,v in zip(r.color_ramp.elements,[.48,1.32]):e.color=tuple(x*v for x in c[:3])+(1,)
        nt.links.new(n.outputs['Fac'],r.inputs[0]);nt.links.new(r.outputs[0],p.inputs['Base Color'])
    mats.append(m);return len(mats)-1
dark=mat('Mortar','212132');block=mat('Basalt','424358',stone=True);edge=mat('Cut limestone','9291a0',stone=True)
gold=mat('Old gold','c38c46',.52,.1);iron=mat('Gunmetal','292337',.48)
pavers=[mat('Dusk slate',v,stone=True) for v in ['646479','707083','65657a','606074','68687a']]
amber=mat('Fire','ff6921',0,7);hot=mat('Heart','ffca52',0,9)
ice=mat('Witchlight','40efff',0,5);sun=mat('Sunstone','ff5826',0,5)
cloth=[mat('Vermilion','aa2632'),mat('Peacock','087088')]
line=mat('Star brass','edb967',.42,.4)
V=[];F=[];I=[]
def face(points,m):
    i=len(V);V.extend(points);F.append(tuple(range(i,len(V))));I.append(m)
def solid(a,b,m):
    # Shared vertices within each course for bevels
    n=len(a);i=len(V);V.extend(a+b)
    F.extend([tuple(reversed(range(i,i+n))),tuple(range(i+n,i+2*n))]);I.extend([m,m])
    for j in range(n):
        k=(j+1)%n;F.append((i+j,i+k,i+n+k,i+n+j));I.append(m)
def flush(c,name,bevel=0):
    d=bpy.data.meshes.new(name);d.from_pydata(V,[],F)
    for k in sorted(set(I)):d.materials.append(mats[k])
    ids={k:j for j,k in enumerate(sorted(set(I)))}
    d.polygons.foreach_set('material_index',[ids[k] for k in I]);d.update()
    o=obj(c,name,d)
    if bevel:
        b=o.modifiers.new('Worn edges','BEVEL');b.width=bevel;b.segments=1
    V.clear();F.clear();I.clear();return o
def xy(x,y,a,u,v):return x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a)
def box(x,y,z,w,d,h,m,a=0):
    q=[xy(x,y,a,u*w/2,v*d/2) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    solid([(X,Y,z) for X,Y in q],[(X,Y,z+h) for X,Y in q],m)
def cone(x,y,z,r,R,h,m,n=8,a=0,dx=0,dy=0):
    def ring(x,y,r,z):return [(x+r*cos(a+i*tau/n),y+r*sin(a+i*tau/n),z) for i in range(n)]
    solid(ring(x,y,r,z),ring(x+dx,y+dy,R,z+h),m)
def band(x,y,r,w,m,z=.018,n=96):
    for i in range(n):
        face([(x+R*cos(t),y+R*sin(t),z) for R,t in [(r,i*tau/n),(r+w,i*tau/n),(r+w,(i+1)*tau/n),(r,(i+1)*tau/n)]],m)
def sigil(x,y,r,m):
    for i in range(8):
        a=i*pi/4
        def p(u,v):return (*xy(x,y,a,r*u,r*v),.036)
        tip=p(.95 if i%2==0 else .7,0)
        face([p(.26,0),p(.39,-.115),tip],m);face([p(.26,0),tip,p(.39,.115)],gold)
    band(x,y,r*.25,r*.025,m,.04,48)
    band(x,y,r*.44,r*.012,m,.03,64)
box(0,0,-1.05,52,52,1,dark)
for j in range(32):
    for i in range(26):
        x=-25+2*i+(j%2)
        box(x-(.5 if x==26 else 0),-24.21875+j*1.5625,-.075,.977 if x==26 else 1.977,1.541,.075,rng.choice(pavers))
flush(floor,'Pavement • level zero',.012)
cone(0,0,.001,8,8,.01,block,96)
for r,w,m in [(8,.14,gold),(7.7,.06,line),(6.9,.09,gold),(4.9,.06,gold),(2.2,.09,line)]:band(0,0,r,w,m)
for i in range(48):
    a=tau*i/48
    box(7.36*cos(a),7.36*sin(a),.019,.41 if i%3==0 else .18,.09,.005,line,a)
    if i%6==0:box(8*cos(a),8*sin(a),.025,.58,.58,.005,line,a+pi/4)
sigil(0,0,6.8,line)
cone(0,0,.014,1.5,1.5,.008,dark,48)
for i in range(40):
    a,b=i*tau/40,(i+1)*tau/40
    face([(1.45*cos(a),1.45*sin(a),.044),(1.45*cos(b),1.45*sin(b),.044),(.29+1.14*cos(b),1.14*sin(b),.044),(.29+1.14*cos(a),1.14*sin(a),.044)],line)
flush(floor,'Meridian • broken sun')
def light(name,loc,color,power,r):
    l=bpy.data.lights.new(name,'POINT');l.energy=power;l.color=color;l.shadow_soft_size=r
    obj(lights,name,l).location=loc
def brazier(x,y,z):
    cone(x,y,z,.29,.58,.43,iron);cone(x,y,z+.38,.61,.61,.1,gold)
    for i in range(7):
        a=i*tau/7
        cone(x+.28*cos(a),y+.28*sin(a),z+.46,.17,.008,.47+.22*sin(4*a),amber,5,a,.11*cos(a),.11*sin(a))
    cone(x,y,z+.45,.29,.01,1.03,hot,6,0,.12)
    light('Coal glow',(x,y,z+1.02),(1,.26,.055),480,.65)
def pier(x,y,h,a,w):
    box(x,y,0,w,w,h-.05,block,a)
    for z,b,t,m in [(0,.26,.32,dark),(.32,.17,.16,edge),(h-.46,.08,.1,gold),(h-.22,.2,.22,edge)]:
        box(x,y,z,w+b,w+b,t,m,a)
def wall(x,y,a,length,h,outer):
    w=1.42 if outer else 1.16
    box(x,y,0,length,w-.09,h-.19,dark,a)
    rows=5 if outer else 3
    for j in range(rows):
        n=round(length/2)+j%2
        for k in range(n):
            box(*xy(x,y,a,length*((k+.5)/n-.5),0),j*(h-.25)/rows,length/n-.027,w,(h-.25)/rows-.025,block if (j+k)%3 else pavers[3],a)
    box(x,y,h-.26,length,w+.14,.26,edge,a)
    box(x,y,h-.015,length,.25,.03,iron,a)
    if not outer:
        for t in [-1,1]:
            X,Y=xy(x,y,a,t*length/2,0)
            pier(X,Y,h+.28,a,1.37)
            box(X,Y,h+.28,.85,.85,.055,iron,a)
            box(X,Y,h+.34,.47,.47,.025,line,a+pi/4)
        flush(cover,'Sight break',.045)
for sign in [-1,1]:
    wall(0,sign*13,0,7.4,2.38,False)
    for t in [-1,1]:wall(sign*13,t*6,-sign*t*.56+pi/2,6.9,2.38,False)
    wall(sign*25.8,0,pi/2,52.95,3.8,True)
    for t in [-1,1]:
        wall(t*14.54,sign*25.8,0,21.08,3.8,True)
        # Raised corner bastions behind the diagonal wall
        pts=[(sign*x,t*y) for x,y in [(19.4,25.7),(25.7,19.4),(25.7,25.7)]]
        if sign*t<0:pts.reverse()
        solid([(x,y,0) for x,y in pts],[(x,y,3.54) for x,y in pts],block)
        pier(sign*25.8,t*25.8,4.2,0,1.72)
        box(sign*25.8,t*25.8,4.2,.92,.92,.09,gold,pi/4)
        wall(sign*22.2,t*22.2,-sign*t*pi/4,10.4,4.35,True)
        pier(sign*22.2,t*22.2,4.7,pi/4,2.3)
        brazier(sign*22.2,t*22.2,4.7)
        for X,Y in [(25.8,18.5),(18.5,25.8),(25.8,8),(10.8,25.8)]:
            pier(sign*X,t*Y,4.23,0,1.72)
        for X,Y in [(24,8),(10.8,24)]:
            pier(sign*X,t*Y,1.6,0,1.28);brazier(sign*X,t*Y,1.6)
    flush(shell,'Cinder parapet',.044)
for idx,t in enumerate([-1,1]):
    gem=[sun,ice][idx]
    name=['Ember','Rime'][idx]
    y=t*25.55
    box(0,y,0,8,.6,6.35,dark)
    for i in range(-7,8):
        x=i*.46
        box(x,y-t*.45,0,.14,.23,2.38+math.sqrt(12.25-x*x),iron)
    for z in [1,2.5,4.1]:
        box(0,y-t*.59,z,7,.14,.19,gold)
    for i in range(19):
        a,b=i*pi/19+.006,(i+1)*pi/19-.006
        def arch(Y):return [(r*cos(k),Y,2.4+r*sin(k)) for r,k in [(3.46,a),(4.36,a),(4.36,b),(3.46,b)]]
        solid(arch(y+1.09),arch(y-1.09),edge if i%2 else pavers[1])
    for u in [-1,1]:
        x=u*4.22
        pier(x,y,6.24,0,1.98)
        cone(x,y,6.24,1.34,.4,1.54,iron,4,pi/4)
        cone(x,y,7.78,.41,.01,.95,gold,4,pi/4)
        X=u*6.92
        box(X,y-t*.7,1.3,1.85,.13,3.8,cloth[idx])
        box(X,y-t*.7,5.1,2.39,.24,.16,gold)
        for k in [-1,1]:box(X+k*.81,y-t*.78,1.3,.063,.05,3.8,gold)
        for m,r,H in [(gold,.73,.81),(cloth[idx],.49,.86),(gem,.24,.92)]:
            q=[(X,y-t*H,3.2+r*1.6),(X+r,y-t*H,3.2),(X,y-t*H,3.2-r*1.6),(X-r,y-t*H,3.2)]
            face(q,m)
        box(x,y-t*1.04,1.1,.19,.1,4.24,gem)
    for r,w,m in [(2.95,.16,gold),(2.63,.045,gem),(1.72,.05,gold)]:band(0,t*20,r,w,m)
    sigil(0,t*20,2.0,gem)
    for i in range(17):
        a=(i+.5)*pi/17
        X=3.79*cos(a);Z=2.4+3.79*sin(a)
        box(X,y-t*1.16,Z,.12,.1,.12,gem)
    for k in [-1,1]:
        box(k*1.16,y-t*.69,1.36,.055,.12,2.35,gold)
    for r,H,m in [(.75,.72,gold),(.61,.76,iron),(.38,.8,gem)]:
        face([(0,y-H*t,2.7+1.6*r),(r,y-H*t,2.7),(0,y-H*t,2.7-1.6*r),(-r,y-H*t,2.7)],m)
    for i in [-1,1]:light(name,(i*2.7,t*22.87,2.3),[(1,.11,.015),(.03,.57,1)][idx],680,1)
    flush(gates,name+' • portcullis',.035)
    obj(gates,name+' • spawn',None).location=(0,t*20,.02)
s.world=bpy.data.worlds.new('Nightfall')
s.world.use_nodes=True
bg=s.world.node_tree.nodes.get('Background')
bg.inputs[0].default_value=(.028,.033,.068,1);bg.inputs[1].default_value=.55
moon=bpy.data.lights.new('High moon','SUN');moon.energy=1.5;moon.color=(.61,.76,1);moon.angle=.15
obj(lights,'Moon',moon).rotation_euler=(.42,-.49,-.27)
def camera(title,at,width,goal=(0,0,0)):
    d=bpy.data.cameras.new(title);o=obj(views,title,d);o.location=at
    o.rotation_euler=(Vector(goal)-Vector(at)).to_track_quat('-Z','Y').to_euler()
    d.type='ORTHO';d.ortho_scale=width;d.clip_end=400;return o
top=camera('Plan',(0,0,86),60)
hero=camera('Gallery',(28,-70,89),74)
play=camera('Duel',(9,-32,23),33,(0,4,0))
s.camera=hero
s.render.engine='CYCLES';s.cycles.samples=12;s.cycles.max_bounces=2;s.cycles.use_denoising=True
s.render.resolution_percentage=100;s.render.resolution_x=1100;s.render.resolution_y=980
s.view_settings.exposure=.45
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active;sp.overlay.show_overlays=False
        sp.region_3d.view_perspective='CAMERA';sp.region_3d.view_camera_zoom=0
        sp.shading.type='MATERIAL';sp.shading.use_scene_lights=True;sp.shading.use_scene_world=True
