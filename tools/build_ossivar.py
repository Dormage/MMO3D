"""Blender 5. Build Ossivar, the Hollow King."""
import bpy, bmesh, numpy as np
from mathutils import Vector as V
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
art = root/'art/ossivar'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='ossivar'
out=root/'assets/models/monsters/ossivar.glb'
scene=bpy.data.scenes.new("Ossivar")
bpy.context.window.scene=scene
scene.render.fps=30
link=scene.collection.objects.link
mats=[]
def mat(name,h,metal=.12,rough=.44,glow=0):
    m=bpy.data.materials.new(name)
    m.use_backface_culling=False
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    c=[(k/255)**2.2 for k in bytes.fromhex(h)]+[1]
    m.diffuse_color=c
    for field,value in [('Base Color',c),('Metallic',metal),('Roughness',rough),
                        ('Emission Color',c),('Emission Strength',glow)]:
        p.inputs[field].default_value=value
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
    # Parallel transport the section frame to keep the ribs and curving spines continuous.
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

night=mat('Ink','110d20',.16)
gold=mat('Old gold','c8803b',.62,.31)
rim=mat('Electrum','ffd788',.53,.24,.14)
jade=mat('Spirit','20ffdd',glow=2.1)
bone=mat('Weathered ivory','dec69b',.06,.53)
shade=mat('Sepulchral ochre','875442',.12)
wine=mat('Funeral silk','731c43',.12)
iron=mat('Blackened bronze','382844',.55,.37)
def ball(p,r,m,n=8):
    tube([V(p)+V((0,0,r[2]*cos(i*pi/5))) for i in range(6)],
         [(max(.001,r[0]*sin(i*pi/5)),max(.001,r[1]*sin(i*pi/5))) for i in range(6)],m,n)
def gem(p,w,h,m=jade):
    p=V(p)
    tube([p+V((0,0,z)) for z in (-h,-.12*h,.28*h,h)],
         [.001,(w,w*.58),(w*.83,w*.45),.001],m,6)
def setting(p,w,h):
    x,y,z=p
    gem(p,w*1.36,h*1.22,gold)
    gem((x,y-w*.43,z),w*1.08,h*.99,night)
    gem((x,y-w*.78,z),w*.82,h*.82)
def fang(a,b,r,m):
    a,b=V(a),V(b)
    tube([a,a.lerp(b,.24),b],[r*.71,r,.002],m,5)
def line(pts,r,m,n=4):
    tube(pts,[r]*len(pts),m,n)
def hoop(p,w,h,r,m,n=12):
    line([V(p)+V((w*cos(a),0,h*sin(a))) for a in np.linspace(0,tau,n+1)],r,m)
def skull(p,k):
    # Gilt reliquary on the belt and both layered pauldrons.
    x,y,z=p
    def at(a,b,c): return V((x+a*k,y+b*k,z+c*k))
    tube([at(0,0,t) for t in [-.8,-.25,0,.61,.92]],
         [(k*a,k*b) for a,b in [(.29,.2),(.56,.29),(.85,.35),(.7,.29),(.2,.14)]],bone,8)
    for s in (-1,1):
        ball(at(s*.34,-.29,.19),(.249*k,.104*k,.227*k),night,6)
        gem(at(s*.34,-.387,.19),.08*k,.126*k)
        fang(at(s*.54,-.22,-.13),at(s*.37,-.31,-.98),k*.126,bone)
    fang(at(0,-.34,-.35),at(0,-.388,.01),k*.128,night)
    gem(at(0,-.28,.68),k*.132,k*.28,gold)

joint('Root',(0,0,2.38))
joint('Chest',(0,.09,2.55),'Root')
joint('Mantle',(0,.4,4.23),'Chest')
joint('Train',(0,1.08,2.33),'Mantle')
# A continuous pleated mantle flares into notched tails. All decorative seams
# use the same bend weights as the silk, including through the lift and slam.
def cloth(x,t):
    fold=cos(x*pi*8)
    z=4.34-4.03*t+.3*x*x+t**6*(.31*abs(sin(x*13))+.187*abs(sin(x*21)))
    return V((x*(1.31+.93*t+.18*sin(6*t)),.36+1.23*t-.74*x*x+.22*t*t+.123*fold,z))
for i in range(17):
    t=i/16
    row=[]
    for j in range(65):
        x=j/32-1
        mix=min(1.,max(0.,(t-.23)*2.1))
        row.append(vert(cloth(x,t),{'Mantle':1-mix,'Train':mix}))
        if i and j:
            m=wine if (j-1)%8 in (2,3,4,5,6,7) else iron
            if j in (1,64) or i==15: m=gold
            if i==12 and j%8 in (4,5): m=rim
            face([prev[j-1],prev[j],row[j],row[j-1]],m,True)
    prev=row
for s in (-1,1):
    part='Mantle'
    tube([(s*.14,.55,4.12),(s*.75,.47,4.38),(s*1.23,.52,4.83),(s*1.51,.79,5.39)],
         [(.29,.14),(.52,.26),(.31,.18),.002],[iron,wine,iron],7,axis=(0,0,1))
    line([(s*.18,.29,4.35),(s*.72,.36,4.74),(s*1.51,.79,5.39)],.049,gold)
    joint('Sash'+str(s),(s*.53,0,2.38),'Root')
    for j in range(3):
        x=s*(.39+j*.196)
        tube([(x,0,2.45),(x*1.29,-.19,1.94),(x*1.65,-.31,1.2+j*.24),
              (x*2.08,.16,.58+j*.26),(x*2.3,.52,.33+j*.28)],
             [(.19,.084),(.196,.094),(.176,.06),(.081,.046),.004],
             [gold,wine if j==1 else iron,wine,rim],6)
joint('Tabard',(0,-.4,2.26),'Root')
tube([(0,-.41,2.28),(0,-.7,1.85),(0,-.79,.93),(0,-.99,.53),(0,-.98,.14)],
     [(.44,.16),(.5,.135),(.396,.153),(.23,.075),.003],[gold,iron,wine,gold],8)
for s in (-1,1):
    line([(s*.39,-.77,1.96),(s*.29,-.91,1.),(0,-1.02,.35)],.033,gold)
    line([(s*.067,-.845,1.82),(s*.21,-.941,1.28),(0,-.986,.85)],.023,rim)
gem((0,-.957,1.32),.072,.281)
part='Root'
tube([(0,0,2.05),(0,0,2.28),(0,0,2.43),(0,0,2.51)],
     [(.82,.52),(.91,.585),(.84,.59),(.69,.46)],[gold,iron,gold],12)
skull((0,-.68,2.25),.428)
for s in (-1,1):
    for i in range(3):
        tube([(0,.08,2.25+i*.12),(s*.65,.16,2.21+i*.16),(s*(.96-.1*i),.08,2.37+i*.22)],
             [.195,.17,.01],[shade,bone],7)
    for i in range(3):
        setting((s*(.43+.164*i),-.5+i*.107,2.27),.077,.152)

part='Chest'
for i in range(9):
    z=2.34+i*.253
    tube([(0,.09,z),(0,.1,z+.13),(0,.1,z+.25)],[.24,.148,.22],[shade,bone],7)
# Twin swept arches protect the heart. The crown and belt repeat this motif.
for s in (-1,1):
    for i in range(6):
        z=4.109-i*.237
        r=1.135-.055*i
        tube([(0,.16,z),(s*r*.77,.32,z+.08),(s*r,0,z),(s*r*.85,-.54,z-.126),
              (s*(.52-.031*i),-.76,z-.24),(s*(.24+.076*sin(i*.81)),-.8,z-.136)],
             [.105,.147,.122,.094,.069,.021],[shade,bone,bone,bone,rim],7)
    tube([(s*.078,-.49,4.18),(s*.69,-.61,4.12),(s*1.27,-.32,4.25)],
         [.121,.129,.19],bone,7)
    line([(0,-.81,2.84),(s*.48,-.77,3.54),(0,-.816,4.19)],.051,gold,5)
    line([(0,-.82,2.93),(s*.35,-.73,3.59),(0,-.82,4.08)],.019,jade)
    for i in range(5):
        a=i/4
        hoop((s*(.27+.63*a),-.83+.116*a,4.04-.09*sin(a*pi)+.2*a),.099,.054,.021,rim,7)
joint('Phylactery',(0,-.75,3.51),'Chest')
gem((0,-.75,3.51),.293,.516)
gem((0,-.916,3.51),.123,.382,night)
gem((0,-.985,3.51),.066,.262,jade)
for s in (-1,1):
    part='Chest'
    ball((s*1.35,0,4.137),(.684,.63,.495),iron,10)
    for j in range(3):
        x=1.38+j*.117
        z=4.136-j*.213
        tube([(s*x,0,z+.155),(s*x,0,z-.032),(s*x,0,z-.111)],
             [(.66,.629),(.754,.671),(.775,.69)],[iron,gold if j!=1 else rim],9)
    for i in range(4):
        x=s*(1.04+.274*i)
        z=4.41-i*.146
        tube([(x,0,z-.253),(x,0,z),(x+s*.186,.012,z+.284),(x+s*(.36+.18*i),.235,z+.85-i*.13)],
             [.18,.214,.15,.003],[gold,shade,bone],7)
    skull((s*1.42,-.678,4.016),.382)
    hoop((s*1.73,-.663,3.793),.114,.145,.029,rim)
    gem((s*1.73,-.679,3.52),.085,.173)
    joint('Arm'+str(s),(s*1.31,0,4),'Chest')
    tube([(s*1.31,0,4),(s*1.56,0,3.59),(s*1.97,-.08,3.07),(s*2,-.08,2.95)],
         [.281,.19,.174,.259],[shade,bone,shade],8)
    ball((s*2,-.08,2.95),(.314,.29,.275),iron)
    joint('Forearm'+str(s),(s*2,-.08,2.95),'Arm'+str(s))
    for k in (-1,1):
        tube([(s*2,-.08,2.95),(s*(2.25+k*.161),-.53,2.63),(s*2.29,-1.05,2.4)],[.161,.108,.13],bone,7)
    tube([(s*2.14,-.38,2.75),(s*2.19,-.49,2.71),(s*2.24,-.56,2.655),(s*2.29,-1,2.42),(s*2.29,-1.06,2.4)],
         [.377,.394,.326,.263,.277],[gold,rim,iron,gold],9)
    setting((s*2.284,-.921,2.788),.115,.21)
    fang((s*2.39,-.41,2.74),(s*2.87,-.04,3.32),.16,bone)
    joint('Hand'+str(s),(s*2.28,-1.087,2.405),'Forearm'+str(s))
    for i in range(5):
        d=(i-2)*.155
        x=s*(2.29+d)
        start=V((s*2.28,-1.05,2.4))
        knuckle=V((x,-1.337,2.13+abs(d)*.32))
        tube([start,start.lerp(knuckle,.42),knuckle],[.104,.068,.088],[shade,bone],6)
        ball(knuckle,(.101,.09,.102),shade,6)
    joint('Claws'+str(s),(s*2.28,-1.33,2.154),'Hand'+str(s))
    for i in range(5):
        d=(i-2)*.155
        h=1.393+.133*abs(i-2)
        x=s*(2.29+d)
        tube([(x,-1.33,2.13+abs(d)*.32),(x+s*d*.6,-1.45,1.97+abs(d)*.26),
              (x+s*d*.83,-1.51,h+.186),(x+s*d*.79,-1.59,h+.106),(x,-1.814,h)],
             [.089,.085,.064,.08,.003],[bone,bone,shade,rim],6)


joint('Mask',(0,0,4.42),'Chest')
tube([(0,-.49,4.69),(0,-.48,4.92),(0,-.42,5.09),(0,-.35,5.53),(0,-.23,5.94),(0,-.18,6.11)],
    [(.36,.34),(.47,.52),(.68,.56),(.7,.61),(.54,.51),.32],bone,12)
ball((0,-.811,4.638),(.443,.197,.274),night)
for s in (-1,1):
    fang((s*.063,-1.047,4.954),(s*.03,-1.06,5.17),.083,night)
    ball((s*.329,-.919,5.273),(.281,.13,.243),night,10)
    # Deep sockets, angular eye slits and a lower orbital ridge.
    tube([(s*.11,-1.058,5.224),(s*.302,-1.058,5.264),(s*.509,-1.01,5.348)],
         [.001,.101,.002],jade,6)
    gem((s*.317,-1.151,5.269),.027,.073,night)
    tube([(s*.041,-1.079,5.327),(s*.296,-1.102,5.436),(s*.538,-.969,5.563),(s*.76,-.654,5.637)],
         [.069,.113,.154,.016],[bone,bone,shade],7)
    line([(s*.148,-.991,5.104),(s*.345,-.982,5.027),(s*.61,-.819,5.182)],.063,shade,5)
    tube([(s*.68,-.642,5.189),(s*.573,-.845,5.047),(s*.421,-1.,4.743)],
         [.128,.157,.01],bone,6)
    fang((s*.662,-.661,5.136),(s*.96,-.55,5.043),.086,bone)
    line([(s*.347,-.944,5.59),(s*.41,-1.035,5.532),(s*.36,-1.09,5.495)],.016,night)
    tube([(s*.53,-.196,5.535),(s*.88,-.11,5.609),(s*1.168,.021,5.864),
          (s*1.29,.06,6.206),(s*1.18,-.086,6.463),(s*1.011,-.381,6.632)],
         [.238,.214,.162,.117,.075,.002],[iron,shade,bone,bone,rim],8)
    for j in range(2):
        x=s*(.721+j*.24)
        tube([(x,-.14+j*.062,5.56+j*.12),(x+s*.065,-.127+j*.068,5.576+j*.137)],
             [.26-j*.037,.25-j*.038],gold,8)
    hoop((s*.756,-.474,5.044),.103,.173,.033,rim)
    gem((s*.756,-.472,4.774),.073,.161)
# Eroded diadem with obsidian flutes, gold piping and the soul stone.
tube([(0,-.31,5.584),(0,-.31,5.704),(0,-.31,5.896),(0,-.31,5.988)],
     [.711,.795,.771,.739],[rim,iron,gold],16)
for i in range(12):
    a=tau*i/12
    radial=V((sin(a),-cos(a),0))
    p=V((0,-.31,5.74))
    h=.48+.31*(i%2==0)+.29*(i==0)
    tube([p+radial*.71,p+radial*.765+V((0,0,h*.36)),p+radial*.938+V((0,0,h))],
         [.162,.147,.002],[gold,rim],5)
    fang(p+radial*.81,p+radial*.948+V((0,0,h*.824)),.098,iron)
    gem(p+radial*.911+V((0,0,h*.188)),.055,.084,jade)
setting((0,-1.227,5.829),.159,.318)
for i in range(-4,5):
    fang((i*.089,-1.01+.005*i*i,4.892),(i*.091,-1.09+.004*i*i,4.717-.148*(abs(i)==3)),.062,bone)
joint('Jaw',(0,-.38,4.89),'Mask')
for s in (-1,1):
    tube([(s*.47,-.44,4.92),(s*.4,-.79,4.449),(0,-1.,4.31)],[.122,.141,.129],bone,7)
    fang((s*.256,-.931,4.368),(s*.16,-.968,4.156),.082,bone)
for i in range(-3,4):
    fang((i*.106,-1+.038*abs(i),4.386),(i*.113,-1.06+.033*abs(i),4.561),.059,bone)
gem((0,-1.138,4.309),.068,.111,gold)

# Each chain owns only its side of the body. A leaked active joint would
# pull the opposite pauldron or the tabard off the torso during casting.
for s in (-1,1):
    for limb in ('Arm','Forearm','Hand','Claws'):
        owned=weights[limb+str(s)]
        assert owned and all(s*verts[i].x>0 for i,w in owned if w>0), limb
mesh=bpy.data.meshes.new(key.title())
mesh.from_pydata(verts,[],faces)
obj=bpy.data.objects.new(key+" shell",mesh)
link(obj)
for m in mats: mesh.materials.append(m)
for p,i,soft in zip(mesh.polygons,ids,smooth):
    p.material_index=i
    p.use_smooth=soft
for name,indices in weights.items():
    group=obj.vertex_groups.new(name=name)
    for index,w in indices:
        if w>0: group.add([index],w,'REPLACE')
bm=bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
bm.to_mesh(mesh)
bm.free()
mesh.update()
assert not mesh.validate(), "Invalid geometry"
uv=mesh.uv_layers.new()
for p in mesh.polygons:
    idx=max(range(3),key=lambda j: abs(p.normal[j]))
    for i in p.loop_indices:
        point=mesh.vertices[mesh.loops[i].vertex_index].co
        uv.data[i].uv=(point[(idx+1)%3]*.35,point[(idx+2)%3]*.35)
arm=bpy.data.armatures.new(key.title())
rig=bpy.data.objects.new(key.title(),arm)
link(rig)
obj.parent=rig
obj.modifiers.new("Vestments", 'ARMATURE').object=rig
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

def ease(a,b,t):
    t=max(0.,min(1.,(t-a)/(b-a)))
    return t*t*(3-2*t)

# A one-handed cast and a two-handed invocation. The client samples the
# anticipation up to the contact frame at the server's chosen cast speed.
for name,length in [('Idle',120),('Walk',54),('Run',36),('Attack',70),('Nova',89),('Hit',16),('Death',68)]:
    act=bpy.data.actions.new(name)
    rig.animation_data.action=act
    for frame in range(length+1):
        t=frame/length
        w=t*tau
        pace=1 if name=='Walk' else 1.58 if name=='Run' else 0
        sink=ease(.15,.95,t) if name=='Death' else 0
        hit=ease(0,.24,t)*(1-ease(.25,1,t)) if name in ('Hit','Death') else 0
        big=name=='Nova'
        p=frame/(69 if big else 50) if big or name=='Attack' else 0
        end=1.+20./(69 if big else 50)
        # Recoil follows the release. Cloth and finger tips settle last.
        def swing(delay):
            draw=ease(.05+delay,.68+delay,p)*(1-ease(.72+delay,.98+delay,p))
            snap=ease(.71+delay,.975+delay,p)*(1-ease(1.+delay,end,p))
            return draw,snap
        lift,snap=swing(0.)
        trail,follow=swing(.097)
        wave=sin(w)*(1-sink)
        sway=sin(w+.7)*(1-sink)
        breath=sin(w*2-.55)*(1-sink)
        turn=0 if big else 21*lift-13*snap
        pose('Root',3*pace-7*hit-4*lift+5*snap+45*sink,2*wave,turn*.24,
             up=.12*wave+.15+.33*lift-.15*snap-2.85*sink,forward=.38*snap-.18*lift)
        pose('Chest',2*sway+4*pace-12*hit-11*lift+(21 if big else 11)*snap+32*sink,
             2*wave-6*snap,turn*.76+3*wave)
        pose('Mask',5+3*breath+6*lift-8*snap-5*pace-13*hit+22*sink,4*wave,-.8*turn+8*sway)
        pose('Jaw',-4+3*sway-20*trail-10*follow-13*hit-9*sink)
        pose('Mantle',6+4*wave+8*pace+6*trail-5*follow,2*sway,5*wave)
        pose('Train',4+6*sway+5*pace+11*follow,3*wave,5*breath)
        pose('Tabard',-4+4*wave+4*pace-9*trail+14*follow,4*sway)
        pose('Phylactery',y=6*sway,z=14*wave+68*lift-12*snap,up=.034*wave)
        for d in (-1,1):
            side=str(d)
            ripple=sin(w-.72*d)
            active=1. if d>0 or big else .27
            raise_arm,strike=swing(.02 if d<0 else -.043)
            pose('Sash'+side,3+6*ripple+11*pace+12*follow,-d*(4+5*wave+9*trail),5*sway)
            pose('Arm'+side,6*ripple-4*pace+12*hit-57*raise_arm*active+(-13 if big else -61)*strike*active+21*sink,
                 -d*(4+3*sway+(27 if big else 18)*raise_arm-12*strike),-d*(7*wave+29*strike*active))
            pose('Forearm'+side,-6*sway-6*pace-39*lift*active+(39 if big else 4)*snap*active+12*sink,
                 -d*(4*ripple+12*lift),-d*(8+9*lift))
            pose('Hand'+side,-7*wave-19*trail+15*follow,6*ripple,-d*(13*lift+6*snap))
            pose('Claws'+side,10+9*ripple+21*trail-22*follow+26*hit)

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
    export_frame_range=False,export_optimize_animation_size=True)
result=dict(triangles=len(mesh.loop_triangles),bones=len(joints),size=out.stat().st_size)
bpy.data.libraries.write(str(art/'Ossivar.blend'),{scene},fake_user=True,compress=True)
print(result,flush=True)
