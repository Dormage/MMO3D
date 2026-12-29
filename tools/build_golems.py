"""Build the three Graveyard guardians in separate Blender 5 scenes."""
import bpy, bmesh, random, sys, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, exp, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
sys.path.insert(0,str(root/'tools'))
from brawl_rig import Brawler,about,ease,rush,windup,recovery,FRAMES
SMASH=1.05 # Length of the smash's recovery in monster_strike.gd, in seconds.
art = root / 'art/golems'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
result = {}
models = []
for variant in (1,2,3):
    key = 'golem%d'%variant
    out = root / ('assets/models/monsters/'+key+'.glb')
    scene = bpy.data.scenes.new(key.title())
    bpy.context.window.scene = scene
    scene.render.fps = 30
    link = scene.collection.objects.link
    rng = random.Random(138+variant)
    n = 512
    rand = np.random.default_rng(42)
    y,x = np.mgrid[0:n,0:n] / n
    def noise(res):
        g = rand.normal(size=(res,res))
        i,j = (x*res).astype(int),(y*res).astype(int)
        a,b = x*res-i,y*res-j
        return sum(g[(i+u)%res,(j+v)%res]*(a if u else 1-a)*(b if v else 1-b)
                   for u in (0,1) for v in (0,1))
    # Fine inclusions and mineral veins on planar projections.
    f = noise(6)*.52+noise(17)*.25+noise(51)*.12+noise(126)*.07
    vein = np.exp(-abs(3*f+noise(4))*19)
    v = np.clip(.94+.14*f+.04*noise(256)-.18*vein,.57,1.26)
    base,shadow,edge,bright = [
        ('a96542','4f2b24','ce8754','f6b775'),
        ('d6c9b0','695973','fff0cd','fff7e2'),
        ('354365','141525','586b93','8496b3')][variant-1]
    rgba=np.stack([v*(c/255) for c in bytes.fromhex(base)]+[v*0+1],axis=2)
    tex = bpy.data.images.new(key+' mineral',width=n,height=n,alpha=False)
    tex.pixels.foreach_set(rgba.astype('f').ravel())
    tex.pack()
    mats=[]
    def mat(name,h,metal=.12,rough=.44,glow=0,mineral=False):
        m=bpy.data.materials.new(name)
        m.use_nodes=True
        p=m.node_tree.nodes.get('Principled BSDF')
        c=[(k/255)**2.2 for k in bytes.fromhex(h)]+[1]
        m.diffuse_color=c
        for field,value in [('Base Color',c),('Metallic',metal),('Roughness',rough),
                            ('Emission Color',c),('Emission Strength',glow)]:
            p.inputs[field].default_value=value
        if mineral:
            t=m.node_tree.nodes.new('ShaderNodeTexImage')
            t.image=tex
            t.location=(-360,260)
            m.node_tree.links.new(t.outputs[0],p.inputs['Base Color'])
        mats.append(m)
        return len(mats)-1
    rock=mat('Granite',base,.26 if variant==3 else .04,.72,mineral=True)
    seam=mat('Cleft',shadow,.1,.76)
    lip=mat('Chipped edge',edge,.16,.53)
    black=mat('Socket','160f20')
    light=mat('Soul','ffac1d' if variant!=2 else 'b52dff',.05,.26,2.1)
    if variant==2:
        amethyst=mat('Amethyst','8022bd',.25,.25,.18)
        facet=mat('Orchid','dc62fb',.14,.28,.32)
        point=mat('Lilac','ffbefa',.1,.22,.35)
    if variant==3:
        metal=mat('Copper','c5572c',.48,.33)
        gold=mat('Beaten bronze','fa9648',.44,.31)
        steel=mat('Cobalt','265799',.49,.29)
        frost=mat('Ice','41bcff',.34,.26,.45)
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
    def tube(points,radii,m,N=10,axis=(1,0,0),bones=None,soft=True):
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
    def stone(p,r,rot=(0,0,0),m=rock,chip=True):
        # Offset octagonal courses, with chipped corners and a tight lower bevel.
        R=Euler(tuple(map(radians,rot))).to_matrix()
        sides=[(-.66,-1),(.56,-1),(1,-.58),(1,.54),(.55,1),(-.59,1),(-1,.52),(-1,-.56)]
        for i,(z,width) in enumerate([(-1,.56),(-.65,.91),(.19,1),(.77,.85),(1,.54)]):
            row=[]
            for a,b in sides:
                shift=lambda: rng.uniform(-.082,.082)
                row.append(vert(V(p)+R@V(((width*a+shift())*r[0],(width*b+shift())*r[1],(z+shift()*(abs(z)<1))*r[2]))))
            if i==0: face(row[::-1],m)
            else:
                for j in range(8):
                    color=lip if chip and i==4 and rng.random()<.54 else m
                    face([prev[j-1],prev[j],row[j],row[j-1]],color)
            prev=row
        face(row,m)
    def gem(p,d,r):
        a,b=V(p),V(d)
        tube([a,a+.19*b,a+.75*b,a+b],[.74*r,r,.81*r,.004],[seam,amethyst,facet],5,soft=False)
        for k in (-11,-8,-4): ids[k]=facet if k!=-4 else point
    def blade(p,d,r):
        a,b=V(p),V(d)
        curve_out=V((.28 if p[0]>0 else -.28,-.05,0))
        tube([a,a+.27*b+.5*curve_out,a+.61*b+curve_out,a+.82*b+.77*curve_out,a+b],
             [r,.94*r,.63*r,.35*r,.004],
             [rock,steel,steel,frost],6,soft=False)
        for k in (-19,-18,-13,-12,-7,-6): ids[k]=frost
    joint('Root',(0,0,.91))
    stone((0,.04,1.03),(.61,.43,.4),m=seam,chip=False)
    joint('Chest',(0,0,1.12),'Root')
    stone((0,.07,1.56),(.75,.51,.63))
    stone((0,.12,2.07),(.96,.61,.59))
    for j in range(2):
        stone((0,-.415,1.2+.325*j),(.44+.06*j,.162,.225),(0,0,0))
    for s in (-1,1):
        stone((s*.39,-.395,1.94),(.485,.263,.335),(7,-s*28,0))
        stone((s*.41,.59,2.07),(.514,.205,.405),(-10,26*s,0))
        if variant==1:
            stone((s*.503,.39,2.57),(.315,.35,.47),(14,s*31,0))
        if variant==2:
            gem((s*.41,.37,2.42),(s*.39,.24,1.14 if s>0 else .8),.24)
            gem((s*.3,.57,1.96),(s*.29,.49,.59),.17)
        if variant==3:
            blade((s*.35,.43,2.01),(s*.58,.64,.98),.265)
            tube([(0,-.661,1.995),(.42*s,-.688,1.78),(.68*s,-.651,1.62)],[.034,.024,.004],metal,5)
    if variant==3:
        # Cog halo is fixed to the shoulders and frames the moving face.
        for j in range(16):
            a=tau*j/16
            stone((.786*sin(a),-.365,2.61+.82*cos(a)),(.195,.143,.152),(0,j*22.5,0),metal,False)
            if j%2==0:
                stone((.94*sin(a),-.37,2.61+.96*cos(a)),(.126,.164,.132),(0,j*22.5,0),metal,False)
                stone((.83*sin(a),-.53,2.61+.84*cos(a)),(.068,.028,.065),(0,j*22.5,0),gold,False)
        stone((0,-.69,1.977),(.256,.098,.25),(0,45,0),metal,False)
        stone((0,-.793,1.977),(.18,.044,.18),(0,45,0),light,False)
        tube([(0,-.66,1.84),(0,-.616,1.44),(0,-.59,1.15)],[.049,.029,.006],gold,5)
    joint('Head',(0,-.44,2.28),'Chest')
    stone((0,-.672,2.49),(.486,.407,.46))
    stone((0,-1.035,2.437),(.42,.09,.181),m=black,chip=False)
    for s in (-1,1):
        stone((s*.192,-1.127,2.45),(.113 if variant!=1 else .079,.04,.055),(0,-s*25,0),light,False)
        stone((s*.222,-1.045,2.633),(.259,.144,.123),(3,-s*21,0))
        stone((s*.383,-.932,2.316),(.083,.136,.15),(0,s*13,0))
    stone((0,-1.002,2.207),(.335,.154,.108))
    if variant==2:
        gem((0,-.83,2.773),(0,-.1,.96),.193)
        for j in range(-2,3):
            stone((j*.111,-1.15,2.256),(.041,.032,.072),(0,0,0),seam,False)
    else:
        stone((0,-.992,2.814),(.275,.18,.183),(0,45,0))
    for s in (-1,1):
        suffix='.R' if s<0 else '.L'
        joint('Thigh'+suffix,(.375*s,0,1.06),'Root')
        stone((.432*s,.015,.833),(.302,.355,.336),(0,-s*11,0))
        joint('Shin'+suffix,(.453*s,-.03,.638),'Thigh'+suffix)
        stone((.455*s,.034,.466),(.233,.261,.254),m=seam,chip=False)
        stone((.455*s,-.147,.571),(.257,.215,.198),(0,s*17,0))
        joint('Boot'+suffix,(.46*s,0,.253),'Shin'+suffix)
        stone((.46*s,-.112,.201),(.337,.445,.201))
        for k in (-1,1):
            stone((.46*s+.142*k,-.455,.14),(.145,.153,.127))
        joint('Bicep'+suffix,(.889*s,.01,2.19),'Chest')
        stone((1.012*s,.0,2.139),(.473,.515,.54),(5,30*s,0))
        stone((1.236*s,.01,1.791),(.326,.374,.381),(0,27*s,0))
        if variant==2:
            gem((1.11*s,-.098,2.411),(.45*s,.085,.57),.158)
            gem((1.25*s,.206,2.04),(.43*s,.24,.31),.119)
        if variant==3:
            for j in range(2):
                blade(((1.04+j*.185)*s,-.2,2.11-.208*j),(.42*s,.16,1.24-j*.26),.215)
        joint('Forearm'+suffix,(1.352*s,0,1.566),'Bicep'+suffix)
        stone((1.405*s,-.111,1.407),(.31,.339,.349),m=seam,chip=False)
        stone((1.533*s,-.29,1.217),(.397,.44,.495),(-23,-s*15,0))
        if variant==1:
            stone((1.76*s,-.197,1.519),(.187,.284,.351),(8,s*33,0))
        if variant==2:
            gem((1.589*s,-.399,1.452),(.492*s,.12,1.038 if s<0 else .655),.214)
            gem((1.756*s,-.43,1.062),(.48*s,-.284,.398),.127)
        if variant==3:
            for j in range(2):
                blade((1.583*s,-.56,1.165-.212*j),((.58+.18*j)*s,.065,.96-.351*j),.166)
        joint('Fist'+suffix,(1.551*s,-.42,.952),'Forearm'+suffix)
        stone((1.58*s,-.492,.745),(.435,.424,.406),(-11,0,0))
        for j in range(3):
            stone(((1.58+j*.245-.245)*s,-.82,.687),(.14,.141,.233),(-7,0,0))
        stone((1.238*s,-.692,.809),(.161,.191,.232),(-12,s*25,0))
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
        for index,w in indices: group.add([index],w,'REPLACE')
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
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
    obj.modifiers.new("Stone", 'ARMATURE').object=rig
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
    body=Brawler(rig,joints,(1.58,-.49,.745))
    pose=body.pose
    def curve(*samples):
        return float(np.interp(t,np.linspace(0,1,len(samples)),samples))
    def stand(moved,feet):
        """Feet stay where they were put while the body moves over them."""
        for s,(x,y,z) in feet.items():
            body.leg(s,joints['Boot'+('.R' if s<0 else '.L')][0]+V((x*s,y,z))-moved)
    def punches():
        p,k=windup(frame),recovery(frame)*.9
        step=ease(.45,.95,p)*(1-ease(.48,.8,k))
        hop=.13*(sin(pi*ease(.45,.95,p))+sin(pi*ease(.48,.8,k)))
        moved,_=body.punches(ribs=(1.42,.5,1.45),low=(1.35,-.05,.9),guard=(.85,-1.0,1.6),blow=(.1,-3.3,1.5),drive=.7)
        # Left foot leads, right foot pushes.
        stand(moved,{1:(.05*step,-.55*step,hop),-1:(.1*step,.12*step,0)})
    def smash():
        """Both fists overhead, then straight down into the ground on the damage tick."""
        p,k=windup(frame),recovery(frame)*SMASH
        home=ease(.42,SMASH-.05,k)
        dip=ease(0,.14,p)*(1-ease(.12,.34,p))
        lift=ease(.06,.48,p)
        fall=rush((p-.5)/.5)
        jolt=sin(k*70)*exp(-k*16)*(k>0)
        lean=(7*dip-20*lift*(1-fall)+49*fall+3*jolt)*(1-home)
        chest=about('X',lean)
        up=(-.12*dip+.02*lift*(1-fall)-.34*fall+.03*jolt)*(1-home)
        forward=(-.12*lift*(1-fall)+.42*fall)*(1-home)
        pose('Root',up=up,forward=forward)
        body.turn('Chest',chest)
        body.turn('Head',about('X',lean*.45),chest)
        moved=V((0,-forward,up))
        for s in (-1,1):
            rest,pole=body.hang(s,chest)
            high=V((.47*s,.30,3.62))
            down=V((.46*s,-2.62,.36))-moved
            at=rest.lerp(high,lift)+V((.25*s,-1.0,0))*sin(pi*lift)
            at=at.lerp(down,fall)+V((0,-.85,.5))*sin(pi*fall)
            at=at.lerp(rest,home)+V((.2*s,-.2,.25))*sin(pi*home)
            wide=V((s,.25,.1)).lerp(V((s,.1,.7)),fall)
            body.arm(s,at,pole.lerp(wide,lift*(1-home)),chest)
        brace=lift*(1-home)
        stand(moved,{s:(.12*brace,(-.22 if s>0 else .10)*brace,.10*sin(pi*lift)*(s>0)+.08*sin(pi*home)*(s>0)) for s in (-1,1)})
    def march(t,run):
        """Speeds over ground, in game: 1.3 m/s and 2.08 m/s. They are repeated in
        population_actor.gd (STRIDES), where playback follows the real speed."""
        duty=.46 if run else .6
        seconds=(22 if run else 24)/30
        phase,pelvis,lean=body.stride(t,(2.08 if run else 1.3)/.7*seconds*duty,duty,lift=.3 if run else .2,
            drop=.15 if run else .1,bob=-.035 if run else .025,yaw=13 if run else 10,sway=.05 if run else .09,toe=.57,heel=.3)
        reach=cos(tau*phase[1])
        chest=about('X',13 if run else 7)@about('Z',(15 if run else 11)*reach)@about('Y',(4 if run else 6)*lean)
        body.turn('Chest',chest,pelvis)
        b=rig.pose.bones['Chest']; b.location=(0,0,0); b.keyframe_insert('location',frame=frame)
        body.turn('Head',about('X',4 if run else 2)@about('Z',3*reach),chest)
        for s in (-1,1):
            suffix='.R' if s<0 else '.L'
            swing=cos(tau*(phase[s]-.04))
            pose('Bicep'+suffix,(25 if run else 22)*swing,s*-4)
            pose('Forearm'+suffix,-(24 if run else 14)+8*swing)
            pose('Fist'+suffix,5)
    for name,length in [('Idle',96),('Walk',24),('Run',22),('Attack',FRAMES),('Smash',FRAMES),('Hit',12),('Death',48)]:
        act=bpy.data.actions.new(name)
        rig.animation_data.action=act
        for frame in range(length+1):
            body.frame=frame
            if name in ('Attack','Smash'):
                punches() if name=='Attack' else smash()
                continue
            if name in ('Walk','Run'):
                march(frame/length,name=='Run')
                continue
            t=frame/length
            w=t*tau
            idle=sin(w) if name=='Idle' else 0
            fall=curve(0,.09,.27,.24,.63,1,.92,1) if name=='Death' else 0
            hit=curve(0,.99,.73,.32,0) if name=='Hit' else 0
            pose('Root',up=-.49*fall,forward=-.1*hit)
            pose('Chest',-4+idle*2+12*hit-61*fall,0,9*hit,up=.045*idle)
            pose('Head',7*hit-12*fall,0,5*idle)
            for s in (-1,1):
                suffix='.R' if s<0 else '.L'
                bend=48*fall
                pose('Thigh'+suffix,-bend)
                pose('Shin'+suffix,2*bend)
                pose('Boot'+suffix,-bend)
                pose('Bicep'+suffix,17*hit+39*fall,
                     s*(3*idle-11*fall))
                pose('Forearm'+suffix,-6-4*idle+21*fall)
                pose('Fist'+suffix,5)
        track=rig.animation_data.nla_tracks.new()
        track.name=name
        track.strips.new(name,0,act)
        track.mute=name!='Idle'
        act.use_fake_user=True
        rig.animation_data.action=None
    scene.frame_start=0
    scene.frame_end=96
    scene.frame_set(0)
    bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB',use_active_scene=True,
        export_animation_mode='NLA_TRACKS',export_anim_single_armature=False,export_force_sampling=True,
        export_frame_range=False,export_optimize_animation_size=True)
    result[key]=dict(triangles=len(mesh.loop_triangles),bones=len(joints),size=out.stat().st_size)
    models.append((scene,rig,obj))

gallery=bpy.data.scenes.new("Golem Court")
bpy.context.window.scene=gallery
for i,(scene,rig,obj) in enumerate(models):
    instance=bpy.data.objects.new(scene.name+' preview',None)
    group=bpy.data.collections.new(scene.name+' meshes')
    group.objects.link(rig)
    group.objects.link(obj)
    instance.instance_type='COLLECTION'
    instance.instance_collection=group
    instance.location.x=(i-1)*4.95
    gallery.collection.objects.link(instance)
bpy.data.libraries.write(str(art/'Golems.blend'),{gallery,*[m[0] for m in models]},fake_user=True,compress=True)
