"""Blender 5. Build Vesperion, Keeper of the Last Choir."""
import bpy, bmesh
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
art = root/'art/vesperion'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='vesperion'
out=root/'assets/models/monsters/vesperion.glb'
if bpy.app.background:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.name="Vesperion"
else:
    scene=bpy.data.scenes.new("Vesperion")
    bpy.context.window.scene=scene
scene.render.fps=30
link=scene.collection.objects.link
mats=[]
def mat(name,metal,rough,glow=0):
    m=bpy.data.materials.new(name)
    m.use_backface_culling=False
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    pigment=m.node_tree.nodes.new('ShaderNodeVertexColor')
    pigment.layer_name='Pigment'
    m.node_tree.links.new(pigment.outputs['Color'],p.inputs['Base Color'])
    if glow:
        m.node_tree.links.new(pigment.outputs['Color'],p.inputs['Emission Color'])
        p.inputs['Emission Strength'].default_value=glow
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    mats.append(m)
    return len(mats)-1
verts=[]; faces=[]; ids=[]; weights={}; joints={}; smooth=[]
def joint(name,p,parent=None):
    global part
    part=name
    joints[name]=(V(p),parent)
    weights[name]=[]
def vert(p,bone=None):
    k=len(verts)
    verts.append(V(p))
    b=bone or part
    if isinstance(b,str): weights[b].append((k,1.))
    else:
        for j,w in b.items(): weights[j].append((k,w))
    return k
def face(indices,m,soft=False):
    faces.append(indices); ids.append(m); smooth.append(soft)
def tube(points,radii,m,N=10,axis=(1,0,0),bones=None,soft=False):
    # Parallel transport the section frame to keep the tail and curving horns continuous.
    p=list(map(V,points))
    a=V(axis)
    for i,c in enumerate(p):
        t=(p[min(i+1,len(p)-1)]-p[max(0,i-1)]).normalized()
        if abs(a.dot(t))>.995: a=t.orthogonal()
        a=(a-t*a.dot(t)).normalized()
        b=t.cross(a)
        r=radii[i]
        x,y=r if isinstance(r,tuple) else (r,r)
        row=[vert(c+a*x*cos(j*tau/N)+b*y*sin(j*tau/N),bones[i] if bones else None) for j in range(N)]
        color=m[max(i-1,0)] if isinstance(m,list) else m
        if not i: face(row[::-1],color)
        else:
            for j in range(N):
                face([prev[j-1],prev[j],row[j],row[j-1]],color,soft)
        prev=row
    face(row,color)



# Palette indices are baked into the mesh. Five surfaces cover all the
# enamel colours, recesses, filigree, porcelain and the luminous inlays.
pigments=[]
def dye(layer,h):
    pigments.append((layer,tuple((k/255)**2.2 for k in bytes.fromhex(h))))
    return len(pigments)-1

velvet=mat('Vestments',.07,.72)
bronze=mat('Filigree',.65,.27)
ceramic=mat('Porcelain',.19,.33)
window=mat('Rose glass',.32,.23,.46)
fire=mat('Wick',0,.47,1.9)
ink=dye(velvet,'170F2D')
fold=dye(velvet,'38255D')
teal=dye(velvet,'126273')
seam=dye(velvet,'228B93')
brass=dye(bronze,'B1692A')
gold=dye(bronze,'F5B845')
leaf=dye(bronze,'FFE299')
bone=dye(ceramic,'FFEDCB')
ivory=dye(ceramic,'BBA6A0')
glass=[dye(window,c) for c in ('4631A3','2B82DC','11B9B2','94F6DB','A343A1','692A85')]
soul=dye(fire,'4BFFDF')
ruby=dye(fire,'FF215C')
def rad(a):
    return V((cos(a),0,sin(a)))
def gem(a,b,r,m,n=5):
    a,b=V(a),V(b)
    tube([a,a.lerp(b,.41),b],[.002,r,.002],m,n)
def star(p,w,h,m):
    gem(p-V((0,0,h)),p+V((0,0,h)),w,m,4)
def hoop(center,r,w,m,n=24):
    tube([center+rad(tau*i/n)*r for i in range(n+1)],[w]*(n+1),m,4,(0,1,0))
def plate(pts,peak,m,lip):
    pts=list(map(V,pts))
    center=sum(pts,V())/len(pts)
    delta=V(peak)-center
    rim=[vert(p) for p in pts]
    cut=[vert(p.lerp(center,.17)+delta*.39) for p in pts]
    top=vert(peak)
    for i in range(len(pts)):
        face([rim[i-1],rim[i],cut[i],cut[i-1]],lip)
        face([cut[i-1],cut[i],top],m)
    face(rim[::-1],m)
def bell(a,r):
    tube([a+V((0,0,r*z)) for z in [1.73,1.41,.63,.24,.135,0]],
         [r*k for k in [.2,.56,.64,.96,.93,1]],[leaf,teal,brass,gold,leaf],7)
    star(a-V((0,0,r*.31)),r*.3,r*.72,soul)

joint('Root',(0,0,2.4))
tube([(0,0,z) for z in [.41,1.16,1.89,2.26,2.62,2.94,3.21]],
     [.04,.54,.32,.41,(.719,.402),.37,.209],[ink,fold,ink,fold,ink,teal],14)
# A closed pleated under-robe, under eighteen articulated split panels.
for i in range(18):
    a=tau*i/18
    v=V((sin(a),-cos(a),0))
    u=V((cos(a),sin(a),0))
    def at(r,z,w=0): return v*r+V((0,0,z))+u*w
    joint('Vestment'+str(i),at(.38,2.1),'Root')
    tip=.25+.21*(1-cos(a*5))
    # A keel down the pleat catches the light as the Keeper rises.
    for j,(r,z,width,ridge,m) in enumerate([
        (.36,2.16,.082,.064,brass),(.50,1.86,.137,.094,teal),
        (.75,1.34,.19,.096,fold),(.83,1.07,.151,.09,teal),
        (.91,tip+.17,.104,.057,ink),(.94,tip+.12,.091,.052,gold),
        (.99,tip,.008,.01,brass)]):
        row=[vert(at(r+ridge*(1-abs(s)),z,width*s)) for s in (-1,-.82,0,.82,1)]
        if j:
            for k in range(4):
                face([prev[k],prev[k+1],row[k+1],row[k]],
                     (brass if k in (0,3) and i%3==0 else m if k!=2 or j>4 else (fold if i%2 else seam)))
        prev=row
    plate([at(.6,1.89),at(.81,1.39,-.138),at(.98,tip+.3),at(.81,1.39,.138)],
          at(.99,1.31),glass[1 if i%2 else 2],gold)
    if i%3==0:
        star(at(1.005,1.24),.055,.16,soul)
        bell(at(.997,tip-.075),.079)
    if i%2==0:
        # A second, shorter brocade petal and pointed gold fringe.
        plate([at(.48,2.22),at(.55,1.97,-.177),at(.767,1.52,-.126),
               at(.926,1.19),at(.767,1.52,.126),at(.55,1.97,.177)],
              at(.842,1.694),fold,leaf)
        gem(at(.84,1.716),at(.962,1.286),.058,gold)
part='Root'
for h,r,m in [(1.98,.442,gold),(2.05,.42,brass),(2.17,.423,leaf)]:
    tube([(0,0,h-.049),(0,0,h+.039)],[r,r-.017],m,16)
for sign in [-1,1]:
    def p(x,y,z): return V((sign*x,y,z))
    part='Root'
    for i in range(5):
        z=2.92-i*.145
        tube([p(.03,-.467,z-.24),p(.39,-.391,z-.11),p(.68-.054*i,-.12,z),p(.29,.28,z+.02)],
             [.018,.067,.044,.008],[leaf,brass,teal],6)
        gem(p(.12,.377,z-.28),p(.68-.054*i,.135,z),.065,gold)
    for i in range(5):
        a=p(.38+.089*i,-.13,2.698-.063*i)
        end=a+p(.36+.067*i,.24,.658-.13*i)
        plate([a-p(.106,.09,.07),a+p(.18,-.086,-.063),end,a+p(.028,0,.24)],
              a.lerp(end,.48)-V((0,.17,0)),glass[2 if i%2 else 0],gold)
        gem(a-p(.02,.14,0),end,.057,leaf)
    for i in range(3):
        tag=str(sign)+'_'+str(i)
        a=p(.53,.07,2.75-.247*i)
        b=p(1.16+.159*i,.087,2.99-.621*i)
        c=p(1.46+.47*i-.174*i*i,-.387,3.58-.954*i)
        joint('Arm'+tag,a,'Root')
        tube([a,a.lerp(b,.39),a.lerp(b,.68),b],
             [.154,.139,.108,.098],[ink,teal,brass],7)
        joint('Elbow'+tag,b,'Arm'+tag)
        tube([b,b.lerp(c,.13),b.lerp(c,.21),b.lerp(c,.5),b.lerp(c,.83),b.lerp(c,.92),c],
             [.093,.167,.176,.141,.085,.097,.069],[ink,gold,teal,fold,gold,brass],7)
        gem(b+p(0,-.139,0),c+p(0,-.071,0),.067,gold)
        gem(b+p(.005,-.19,0),b.lerp(c,.61)+p(0,-.158,0),.037,soul)
        star(b,.135,.17,brass)
        joint('Palm'+tag,c,'Elbow'+tag)
        d=p(.122,-.203,.149-i*.143)
        tube([c,c+d*.7,c+d],[.07,.127,.097],bone,7)
        for j in range(5):
            f=(j-2)*.049
            q=c+d+p(f,0,-f*.48)
            tube([q,q+p(f*.66,-.092,.106-i*.093),q+p(f*.92,-.219,.15-i*.123),
                  q+p(f*.51,-.316,.043-i*.079)],[.034,.03,.021,.001],[bone,brass,leaf],5)
        # One weighted wrist chime per hand. The six corresponding summons
        # start at these sockets in the client.
        joint('Chime'+tag,c,'Elbow'+tag)
        end=c+p(.069,.029,-.49-.083*(i%2))
        tube([c,end],[.014,.01],brass,4)
        star(c.lerp(end,.31),.052,.085,ruby)
        bell(end,.143)

# The reliquary set into the ribs continues through to the back.
part='Root'
for side in [-1,1]:
    loc=V((0,side*.54,2.52))
    hoop(loc,.334,.047,brass,20)
    hoop(loc+V((0,side*.043,0)),.28,.018,leaf,20)
    for j in range(8):
        v=rad(tau*j/8)
        gem(loc+v*.193,loc+v*(.47 if j%2==0 else .397),.055,gold)
    for r,depth,m in [(.256,.031,ink),(.191,.17,leaf),(.157,.243,glass[0]),(.112,.318,soul)]:
        star(loc+V((0,side*depth,0)),r,r*1.52,m)

joint('Mask',(0,0,3.04),'Root')
# Deep brow, a divided avian muzzle and swept cheek blades.
tube([(0,y,z) for y,z in [(-.59,2.946),(-.548,3.085),(-.383,3.314),(-.23,3.538),(-.163,3.727)]],
     [(.09,.072),(.131,.128),(.242,.181),(.312,.219),(.097,.107)],[ivory,bone,ivory,bone],9)
tube([(0,.005,z) for z in [2.94,3.21,3.54,3.71]],[.17,.34,.31,.08],[ink,fold,teal],10)
for sign in [-1,1]:
    plate([p(.027,-.651,3.29),p(.251,-.613,3.497),p(.436,-.311,3.601),
           p(.324,-.362,3.281),p(.072,-.636,3.171)],p(.201,-.669,3.321),ink,brass)
    gem(p(.055,-.696,3.272),p(.322,-.652,3.432),.069,soul)
    gem(p(.17,-.739,3.29),p(.175,-.735,3.433),.026,leaf)
    gem(p(.032,-.671,3.005),p(.092,-.64,3.107),.031,ink)
    plate([p(0,-.626,3.284),p(.043,-.581,3.598),p(.412,-.317,3.699),
           p(.633,-.036,3.842),p(.343,-.522,3.498)],p(.175,-.686,3.515),bone,gold)
    plate([p(.104,-.6,3.204),p(.363,-.422,3.377),p(.525,-.229,3.485),p(.241,-.546,3.035),
           p(.114,-.71,2.91)],p(.248,-.652,3.231),ivory,bone)
    gem(p(.194,-.581,3.152),p(.155,-.653,2.864),.044,gold)
    tube([p(.185,-.15,3.54),p(.352,-.148,3.798),p(.755,-.109,3.925),p(1.12,-.068,4.145),p(1.247,-.024,4.538)],
         [.129,.102,.077,.054,.002],[brass,gold,brass,bone],7)
    for j in range(4):
        a=p(.326+.222*j,-.133,3.781+.103*j)
        tube([a,a+p(.056,0,.24),a+p(-.089,.051,.56+.093*cos(j*2))],[.068,.045,.002],[gold,bone],6)
        gem(a+p(.035,0,.19),a+p(.145,0,.387),.047,soul)
    a=p(.752,-.123,3.926)
    tube([a,a+p(0,0,-.395)],[.012,.01],brass,4)
    star(a+p(0,0,-.391),.069,.132,ruby)
for w,depth,m in [(.158,-.608,gold),(.106,-.685,ink),(.068,-.763,ruby)]:
    star(V((0,depth,3.652)),w,w*2.35,m)
gem((0,-.255,3.655),(0,-.025,4.273),.098,leaf)

# Two counter-rotating rose windows. The inner tracery is open, so the
# silhouette of the face and the six hands remains clear at a distance.
C=V((0,.68,2.824))
for k,r in enumerate([1.23,1.786]):
    joint('Wheel'+str(k),C,'Root')
    hoop(C,r,.036,gold,60)
    hoop(C,r-.081,.024,teal,60)
    for j in range(24):
        a=tau*j/24
        v=rad(a)
        gem(C+v*(r-.135),C+v*(r+(.32 if j%3==0 else .104)),.062,soul if j%3==0 else brass)
        if k:
            # Faceted lancets edged with lead and gold on both sides.
            left=C+rad(a-.129)*1.69
            right=C+rad(a+.129)*1.69
            foot=C+v*1.225
            shoulder=C+v*1.526
            plate([foot,shoulder+(left-right)*.45,left,right,shoulder+(right-left)*.45],
                  C+v*1.513+V((0,-.087,0)),glass[[1,2,4,0,2,1][j%6]],brass)
            tube([left,foot,right],[.018,.024,.018],gold,4)
            gem(foot+V((0,-.07,0)),C+v*1.655+V((0,-.108,0)),.043,leaf if j%2 else soul)
            if j%3==0:
                for s in (-1,1):
                    start=C+v*1.71
                    end=C+v*2.095
                    tube([start,start.lerp(end,.43)+rad(a+pi/2)*s*.112,end],[.027,.023,.005],gold,4)
        elif j%2==0:
            hoop(C+v*.968,.197,.023,brass,12)
            gem(C+v*.843,C+v*1.088,.083,glass[3])
            gem(C+v*.454,C+v*.822,.036,gold)
            gem(C+v*.678,C+v*.89,.027,soul)
mesh=bpy.data.meshes.new(key.title())
mesh.from_pydata(verts,[],faces)
obj=bpy.data.objects.new(key+" shell",mesh)
link(obj)
for m in mats: mesh.materials.append(m)
color=mesh.color_attributes.new(name='Pigment',type='BYTE_COLOR',domain='CORNER')
for p,i,soft in zip(mesh.polygons,ids,smooth):
    p.material_index,tint=pigments[i]
    for idx in p.loop_indices: color.data[idx].color=(*tint,1)
    p.use_smooth=soft
for name,indices in weights.items():
    group=obj.vertex_groups.new(name=name)
    for index,w in indices: group.add([index],w,'REPLACE')
bm=bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
bm.to_mesh(mesh)
bm.free()
mesh.update()
assert not mesh.validate(), "Invalid geometry"
arm=bpy.data.armatures.new(key.title())
rig=bpy.data.objects.new(key.title(),arm)
link(rig)
obj.parent=rig
obj.modifiers.new("Scales", 'ARMATURE').object=rig
bpy.context.view_layer.objects.active=rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
for name,(p,parent) in joints.items():
    b=arm.edit_bones.new(name)
    b.head=p
    b.tail=p+V((0,0,.25))
    if parent: b.parent=arm.edit_bones[parent]
bpy.ops.object.mode_set(mode='OBJECT')
rig.animation_data_create()
def pose(name,x=0,y=0,z=0,up=0,forward=0):
    b=rig.pose.bones[name]
    b.rotation_mode='XYZ'
    b.rotation_euler=tuple(map(radians,(x,z,-y)))
    b.location=(0,up,forward)
    for field in ['rotation_euler','location']: b.keyframe_insert(field,frame=frame)
def ease(a,b,x):
    u=max(0.,min(1.,(x-a)/(b-a)))
    return u*u*(3-2*u)

# At 30 Hz the downbeat is frame 64. Godot scales the lead-in to the
# server's windup, including the shortened second phase.
for name,length in [('Idle',120),('Walk',60),('Run',40),('Attack',84),('Hit',16),('Death',72)]:
    act=bpy.data.actions.new(name)
    rig.animation_data.action=act
    for frame in range(length+1):
        t=frame/length
        w=t*tau
        pace=1 if name=='Walk' else 1.65 if name=='Run' else 0
        sink=ease(.19,1,t) if name=='Death' else 0
        buckle=ease(0,.27,t) if name=='Death' else 0
        hit=ease(0,.21,t)*(1-ease(.21,1,t)) if name=='Hit' else 0
        beat=frame/64 if name=='Attack' else 0
        rise=ease(0,.79,beat)*(1-ease(.81,1,beat))
        fall=ease(.837,1,beat)*(1-ease(1,1.31,beat))
        ring=sin((beat-1)*23)*(1-ease(1,1.31,beat)) if beat>1 else 0
        sway=sin(w)*(1-buckle)
        lean=7*pace-11*hit-12*rise+16*fall+4*ring+35*buckle
        twist=5*sway+8*rise-3*fall
        pose('Root',lean,3*sway+12*sink,twist,
             up=.098*sway+.5*rise-.29*fall-5.62*sink+.12*buckle,
             forward=.12*fall-.11*rise-.12*hit)
        pose('Mask',-8+4*sway+5*rise-19*fall+22*hit+24*buckle,
             3*sin(w*2),-twist*.79+4*sin(2*w))
        for i in range(18):
            a=tau*i/18
            flare=4*sin(w+a*3)+10*rise+21*fall-8*ring-13*buckle
            pose('Vestment'+str(i),-flare*cos(a)-pace*11-lean*.47,
                 -flare*sin(a),3*sin(2*w+a*2)-twist*.47)
        for k in range(2):
            turn=13*sin(w)+51*ease(0,.84,beat)-78*ease(.78,1.1,beat)+27*ease(1.1,1.31,beat)
            pose('Wheel'+str(k),-.68*lean,(1-2*k)*(turn+87*sink))
        for sign in (-1,1):
            for i in range(3):
                tag=str(sign)+'_'+str(i)
                # The pairs lift in canon, then strike together. The suspended
                # clappers oppose the arm rotation and trail the downstroke.
                start=i*.232
                cue=ease(start,start+.221,beat)*(1-ease(.808+i*.012,1,beat))
                flick=sin(w+i*1.25)-sin(i*1.25)
                drop=fall*(39-i*7)
                sweep=-(9+7*i)*cue+drop+20*buckle-12*hit+4*flick
                reach=-pace*10-8*cue-29*fall-6*ring+3*sway
                crook=5*flick-12*cue+drop*.52+7*ring+14*buckle
                pose('Arm'+tag,-lean*.48,sign*sweep,sign*reach)
                pose('Elbow'+tag,6*flick+12*cue-19*fall,sign*crook,sign*(-14*cue-11*fall))
                pose('Palm'+tag,11*flick-22*cue+43*fall+12*ring,sign*5*sway,sign*9*cue)
                pose('Chime'+tag,-lean*.45-12*cue+18*fall+9*sway,
                     sign*(-sweep-crook+21*ring+14*fall-6*flick))
    track=rig.animation_data.nla_tracks.new()
    track.name=name
    track.strips.new(name,0,act)
    track.mute=name!='Idle'
    act.use_fake_user=True
    rig.animation_data.action=None
scene.frame_start=0
scene.frame_end=120
scene.frame_set(0)
bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB',use_active_scene=True,
    export_animation_mode='NLA_TRACKS',export_anim_single_armature=False,export_force_sampling=True,
    export_all_vertex_colors=True,export_frame_range=False,export_optimize_animation_size=True)
result=dict(triangles=len(mesh.loop_triangles),bones=len(joints),size=out.stat().st_size)
rig.hide_set(True)
print(result)
if bpy.app.background:
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            view.overlay.show_overlays=False
            view.shading.color_type='VERTEX'
            view.region_3d.view_distance=9.
            view.region_3d.view_location=(0,0,2.45)
            view.region_3d.view_rotation=Euler((radians(80),0,radians(-13))).to_quaternion()
    bpy.ops.wm.save_as_mainfile(filepath=str(art/'Vesperion.blend'),compress=True)
else:
    bpy.data.libraries.write(str(art/'Vesperion.blend'),{scene},fake_user=True,compress=True)
