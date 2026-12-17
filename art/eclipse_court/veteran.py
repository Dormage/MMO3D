# Blender Python. Local -Y faces the player.
import bpy, math
from mathutils import Vector
from pathlib import Path
out=Path(__file__).resolve().parents[2]/'assets/models'
s=bpy.data.scenes.new("Varric • the Unbroken")
bpy.context.window.scene=s
def mat(name,color,metal=0):
    m=bpy.data.materials.new(name);m.use_nodes=True
    c=tuple((int(color[i:i+2],16)/255)**2.2 for i in [0,2,4])+(1,)
    m.diffuse_color=c
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=c;p.inputs['Metallic'].default_value=metal
    return m
skin=mat("Copper","b76642");light=mat("Scar","f09769");steel=mat("Mail","435068",.48)
gold=mat("Brass","e7a54a",.55);hide=mat("Harness","492727");black=mat("Pitch","22192a")
beard=mat("Ash","b8ac9f");red=mat("Crimson","a32232");wood=mat("Walnut","91452a")
def finish(m):
    o=bpy.context.object;o.data.materials.append(m);return o
def ball(p,r,m,rot=0):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,location=p)
    o=finish(m);o.scale=r;o.rotation_euler.y=rot
def rod(a,b,r,R,m,n=10):
    v=Vector(b)-Vector(a)
    bpy.ops.mesh.primitive_cone_add(vertices=n,radius1=r,radius2=R,depth=v.length,location=Vector(a)+v*.5)
    finish(m).rotation_euler=v.to_track_quat('Z','Y').to_euler()
def belt(z,r,h,m):
    rod((0,0,z),(0,0,z+h),r,r,m,16)
for t in [-1,1]:
    x=t*.2
    rod((t*.14,0,.96),(x,0,.53),.168,.124,black)
    rod((x,0,.55),(x,0,.65),.15,.16,hide)
    ball((x,-.09,.57),(.14,.11,.15),steel)
    if t<0:
        ball((x,-.07,.106),(.15,.23,.106),hide)
        rod((x,0,.13),(x,0,.53),.1,.14,steel)
        for z in [.17,.44]:rod((x,0,z),(x,0,z+.04),.139,.139,gold)
    else:
        rod((x,0,0),(x,0,.51),.045,.084,wood)
        for z,r in [(0,.061),(.34,.09),(.43,.11)]:rod((x,0,z),(x,0,z+.064),r,r,gold)
rod((0,0,.85),(0,0,1.52),.245,.36,skin,16)
for t in [-1,1]:
    ball((.166*t,-.212,1.48),(.233,.154,.18),skin)
    ball((t*.4,0,1.52),(.215,.204,.221),skin)
    ball((t*.478,-.022,1.316),(.161,.164,.257),skin,-t*.3)
    rod((t*.46,0,1.34),(t*.49,0,1.26),.17,.169,red)
    rod((t*.53,-.01,1.16),(t*.46,-.20,.91),.15,.10,hide)
    for k in [0,.45,.87]:
        v=Vector((-.07*t,-.19,-.25));p=Vector((t*.53,-.01,1.16))+v*k
        rod(p,p+v*.11,.156-k*.05,.156-k*.05,gold)
    ball((t*.46,-.23,.86),(.116,.115,.128),skin)
    for j in range(4):ball((t*.46+.043*(j-1.5),-.315,.847),(.03,.036,.048),skin)
belt(.84,.29,.16,red);belt(.97,.298,.1,hide)
rod((0,-.31,1.015),(0,-.36,1.015),.1,.088,gold,6)
rod((0,-.31,.98),(0,-.29,.52),.16,.07,red,4)
rod((-.28,-.20,1.05),(.35,-.29,1.63),.079,.092,hide,6)
rod((-.03,-.335,1.26),(.17,-.37,1.46),.08,.08,hide,6)
ball((.14,-.433,1.424),(.066,.031,.066),gold)
for z,r,m in [(1.48,.268,gold),(1.53,.28,steel),(1.61,.25,gold),(1.65,.23,steel)]:
    rod((.413,0,z),(.413,0,z+.092),r,r-.05,m)
for i in [-1,0,1]:
    rod((.42+i*.105,0,1.71),(.46+i*.166,0,1.86-.05*abs(i)),.057,.001,gold,6)
belt(1.63,.163,.22,skin)
ball((0,-.022,1.929),(.211,.195,.267),skin)
ball((0,-.107,1.821),(.201,.165,.188),beard)
for i in range(-2,3):
    rod((i*.065,-.208,1.84),(i*.052,-.188,1.593+.035*abs(i)),.071,.012,beard,6)
for t in [-1,1]:
    ball((.20*t,0,1.914),(.053,.038,.075),skin)
    ball((.083*t,-.202,1.958),(.043,.024,.021),black)
    ball((.083*t,-.212,2.0),(.075,.026,.02),beard,-t*.28)
    ball((.061*t,-.264,1.85),(.085,.041,.036),beard,t*.29)
    ball((.169*t,.06,2.02),(.047,.132,.099),beard)
ball((0,-.218,1.925),(.049,.059,.071),skin)
rod((-.13,-.205,2.092),(-.06,-.232,1.903),.01,.006,light,5)
ball((.086,-.222,1.96),(.066,.023,.058),hide)
rod((.05,-.206,1.93),(.179,-.104,2.069),.018,.018,hide)
rod((-.38,-.16,.09),(-.465,-.24,1.12),.028,.028,hide)
rod((-.38,-.16,.09),(-.442,-.215,.677),.009,.076,steel,4)
rod((-.63,-.225,.684),(-.272,-.225,.684),.038,.038,gold)
ball((-.465,-.24,1.12),(.063,.063,.071),gold)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.join()
bpy.context.object.name='Varric'
bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
bpy.ops.export_scene.gltf(filepath=str(out/'varric.glb'),use_active_scene=True,use_selection=True,export_animations=False)
