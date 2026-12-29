"""Run python3 tools/reedwater_fields.py, then blender -b --factory-startup -P tools/build_reedwater.py.
Add "-- crossings" to build only the bridges after the first four: the big model stays as it is.
Render-only, spatially batched Living Wetlands scenery. Coordinates use Godot Y up.
"""
from collections import defaultdict
from math import sin, cos, tau, pi
from pathlib import Path
import random
import re
import ast
import sys

import bpy
import numpy as np
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
sites = np.load(root/'art/wetlands/banks.npz')
height, shore, road, ao = (sites[k] for k in ('height','shore','road','ao'))
rng = random.Random(9259)
rand, pick = rng.uniform, rng.choice
groups = defaultdict(list)
lamps = []
coal, iron = '151428','343047'
bone, tooth, shadow = 'cab393','f0dcad','826865'
brass, gold, gilt = '926039','d29647','ffe097'
mint, sea, amber = '96ffe2','27beac','ffb545'
claret, silk = '782448','dd554e'
cedar, oak, ash, teal = '673432','955239','ce9355','1d796e'


def face(kind, pts, paint):
    x,y,z = pts[0]
    key = f'{kind}_{int((x+154)//36)}_{int((z+154)//36)}'
    groups[key].append((pts,paint))


def ring(p,r,a,h=0):
    return p[0]+r*cos(a),p[1]+h,p[2]+r*sin(a)


def lathe(p,profile,n=8,kind='Carving'):
    prev = []
    for h,r,c in profile:
        rim = [ring(p,r,(i+.5)*tau/n,h) for i in range(n)]
        if prev:
            for j in range(n):
                face(kind,[prev[j-1],prev[j],rim[j],rim[j-1]],c)
        prev = rim
    face(kind,rim,c)


def tube(pts,radii,c,n=6,kind='Carving'):
    """Tapered, jointed sweep. Parallel transport keeps tight curves untwisted."""
    path = list(map(Vector,pts))
    prev = []
    for i,p in enumerate(path):
        axis = (path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
        right = (right-axis*axis.dot(right)).normalized() if i else axis.orthogonal().normalized()
        up = axis.cross(right)
        r = radii[i] if isinstance(radii,list) else radii
        rim = [tuple(p+(right*cos(tau*j/n)+up*sin(tau*j/n))*r) for j in range(n)]
        paint = c[i] if isinstance(c,list) else c
        if prev:
            for j in range(n):
                face(kind,[prev[j-1],prev[j],rim[j],rim[j-1]],paint)
        else:
            face(kind,rim[::-1],paint)
        prev = rim
    face(kind,rim,paint)


def cut(pts,tip,c,kind='Carving'):
    for j in range(len(pts)):
        face(kind,[pts[j-1],pts[j],tip],c[j%len(c)] if isinstance(c,list) else c)


def jewel(x,y,z,w,h,color,kind='Glass'):
    cut([(x,y+h,z),(x+w,y,z),(x,y-h,z),(x-w,y,z)],(x,y,z+w*.56),color,kind)



def cell(x,z):
    return int(3*(z+128)),int(3*(x+128))


def hover(p,h):
    return p[0],p[1]+h,p[2]


def lantern(p,r=.32,spirit=False):
    """Pierced lotus lantern with a suspended glass seed."""
    lamps.append((p,spirit))
    kind = 'Carving'
    lathe(p,[(-1.68*r,.05,brass),(-r,.75*r,brass),(-.83*r,r,gold)],7,kind)
    lathe(p,[(-.86*r,.51*r,amber),(0,.91*r,sea if spirit else 'ff9732'),
             (.86*r,.59*r,mint if spirit else 'ffea8b')],7,'Light')
    for j in range(7):
        a = (j+.5)*tau/7
        cut([ring(p,r*.77,a,-.93*r),ring(p,1.08*r,a+.32,-.34*r),ring(p,1.42*r,a,.61*r),
             ring(p,1.08*r,a-.32,-.34*r)],ring(p,r*1.22,a,-.14*r),[brass,teal,sea,gold],kind)
        tube([ring(p,r*.94,a,-.68*r),ring(p,r*.97,a,.15*r),ring(p,r*.72,a,r)],.021,brass,4,kind)
    lathe(p,[(.84*r,1.07*r,brass),(1.02*r,1.11*r,gold),(1.52*r,.24*r,teal),(1.69*r,.12*r,gilt)],7)
    for j in range(3):
        q = ring(p,r*.29,j*tau/3,-1.47*r)
        tube([q,hover(q,-r*.63),hover(q,-r*1.23)],[.027,.073,.02],silk,4,'Ribbon')


def spans():
    # Keep surveyed deck centerline and rail widths paired with the collision proxies.
    text = (root/'scripts/wetland_spans.gd').read_text()
    table = text.split('const SPANS :=')[1].split('static func')[0]
    return ast.literal_eval(re.sub(r'Vector2', '', table.strip()))


def bridge(idx,start,end,h,width=None):
    x,z = start
    dx,dz = end[0]-x,end[1]-z
    length = (dx**2+dz**2)**.5
    width = width or (2.15 if x>0 else 1.38)
    def p(t,u=0,y=0):
        v = float(np.interp(t,np.linspace(0,1,len(h)),h))
        return x+t*dx-dz*u/length,v+y,z+t*dz+dx*u/length
    pitch = [teal,claret,'386294','146059'][idx%4]
    count = int(round(length/.43))
    for j in range(count):
        u = width+rand(.07,.19)
        a,b = (j+.012)/count,(j+.988)/count
        # Rough sawn planks, beveled end grain and alternating brass pegs.
        plank = pick([oak,'844031','934733','b96940','90503b'])
        face('Board',[p(t,k*u,.017) for t,k in [(a,1),(a,-1),(b,-1),(b,1)]],plank)
        for k in (-1,1):
            face('Board',[p(a,k*u,.017),p(b,k*u,.017),p(b,k*u,-.137),p(a,k*u,-.137)],cedar)
            if j%2==0:
                lathe(p((a+b)*.5,k*(width-.28)),[(.015,.057,iron),(.044,.045,brass)],5,'Board')
            face('Board',[p(a,k*(width-.1),.027),p(b,k*(width-.1),.027),p(b,k*(width-.19),.027),
                          p(a,k*(width-.19),.027)],gold if j%5==1 else pitch)
        face('Board',[p(a,u,.017),p(a,-u,.017),p(a,-u,-.14),p(a,u,-.14)],cedar)
    for center in [.065,.5,.935]:
        def medallion(d,y,c):
            pts = [p(center+d*cos(i*tau/4)/length,d*sin(i*tau/4),y) for i in range(4)]
            face('Board',pts,c)
        # Sample each corner at its actual curved deck elevation.
        for j,c in enumerate([iron,gold,pitch,gilt]):
            medallion((.8-.17*j)*width/1.76,.054+j*.009,c)
    sections = max(4,round(length/3.15))
    for k in (-1,1):
        for u in (width*.78,width+.041):
            tube([p(j/(len(h)-1),k*u,-.25) for j in range(len(h))],.184,cedar,6,'Board')
        for j in range(sections+1):
            t = j/sections
            site = p(t,width*k)
            tall = j==0 or j==sections
            r = .181 if tall else .127
            top = 2.22 if tall else .96
            lathe(site,[(-site[1]-1,r*1.29,iron),(-.47,r*1.09,'343741'),(-.3,r*1.52,brass),
                        (-.22,r*1.52,gold),(-.15,r,brass),(.65,r,cedar),
                        (.84,r*1.18,brass),(top,r,oak),(top+.06,r*1.33,gold),
                        (top+.16,r*1.1,pitch),(top+.26,.035,gilt)],7,'Board')
            for offset in (.39,.456,.522):
                lathe(site,[(offset,r+.023,brass),(offset+.041,r+.021,ash)],7,'Board')
            if tall:
                arm = p(t,k*(width+.71),2.44)
                tube([hover(site,1.72),p(t,k*(width+.37),2.27),arm,hover(arm,.26)],
                     [.115,.116,.085,.014],[oak,cedar,gold,gilt],7,'Board')
                tube([arm,hover(arm,-.46)],.024,iron,5)
                lantern(hover(arm,-.938),.31,idx==2)
            elif j%2==1:
                lantern(hover(site,1.51),.204,idx==2)
            if not j:
                continue
            for y in (.49,.84):
                def rope(tick):
                    return p((j-1+tick)/sections,width*k,y-.233*sin(tick*pi))
                tube([rope(i/8) for i in range(9)],.041 if y<.7 else .064,ash,5,'Board')
            for tag in range(3):
                t = (j-.85+tag*.349)/sections
                q = p(t,width*k,.69)
                tube([q,hover(q,-.57)],[.022,.021],gold,4,'Board')
            # Moss hangs over the shallow channel. Leave the planks clear.
            for m in range(10):
                t = (j-rand(.05,.95))/sections
                q = p(t,k*(width+.216),-.085)
                face('Weed',[p(t-.15/length,k*(width+.24),-.11),hover(q,.12),
                             p(t+.15/length,k*(width+.24),-.07),hover(q,-rand(.23,.89))],pick(['849936','438442','2d6958']))


def lotus(p,r,c):
    for j in range(12):
        a = tau*j/12
        h = r*(.77 if j%2==0 else .44)
        tip = ring(p,r*(.66 if j%2==0 else 1.09),a,h)
        cut([p,ring(p,r*.56,a-.39,h*.25),tip,ring(p,r*.56,a+.39,h*.25)],
            ring(p,r*.43,a,h*.76),[c,'ff8c96',c,'ffe5b6'],'Petal')
    lathe(p,[(0,r*.34,gold),(r*.34,r*.25,amber),(r*.45,.023,gilt)],6,'Light')


def channels():
    # Lilies cluster just offshore and banks grow beds of pickerelweed and sedges.
    for j in range(5100):
        x,z = rand(-108,108),rand(-98,92)
        t = cell(x,z)
        if not -.95<shore[t]<1.1 or road[t]>.46:
            continue
        p = (x,height[t]-.16,z)
        for i in range(9):
            a = rand(0,tau)
            q = ring(p,rand(.06,.64),a)
            tip = ring(q,rand(.25,.68),a,rand(.39,1.19))
            face('Weed',[ring(q,.082,a-1.6),tip,ring(q,.082,a+1.6)],pick(['4a7844','83b255','439965','999735']))
        if j%4==0:
            q = hover(p,1.25)
            tube([p,q],.022,'386644',4,'Weed')
            tube([hover(q,-.32),q,hover(q,.084)],[.059,.071,.003],pick(['bf7bf6','e58aba','fe9945']),5,'Weed')
        if j%3:
            continue
        for k in range(7):
            a = rand(0,tau)
            u,_,v = ring(p,rand(.86,4.8),a)
            sample = cell(u,v)
            if shore[sample]<.52 or road[sample]>.22:
                continue
            pt = (u,.064+rand(0,.026),v)
            r = rand(.19,.57)
            for m in range(9):
                face('Petal',[pt,ring(pt,r,m*tau/10+a,.013),ring(pt,r,(m+1)*tau/10+a,.014)],'38986e' if m%2 else '4a9561')
            if k%4==0:
                lotus(hover(pt,.025),r*.81,pick(['ec6097','db75c3','c996ff']))

def drape(p,length,shade,kind='Weed'):
    phase = rand(0,tau)
    width = rand(.046,.124)
    pts = [ring(p,.082,s*.9+phase,-length*s/5) for s in range(6)]
    for i in range(5):
        a,b = pts[i],pts[i+1]
        face(kind,[ring(a,width*.4,phase),ring(a,-width*.4,phase),ring(b,-width*.4,phase),ring(b,width*.4,phase)],shade)
        for side in (-1,1):
            t = phase+side*1.52
            cut([a,ring(a,width*1.64,t+.41,-.09),ring(a,width*2.7,t,-.41),
                 ring(a,width*1.46,t-.38,-.16)],ring(a,width*1.88,t,-.195),shade,kind)


def sluice():
    # The long axis of the three stone arches is rotated 40 degrees.
    def p(u,v,h):
        return 77+u*.766044+v*.642788,h,31-u*.642788+v*.766044
    for s in (-1,1):
        for j in range(7):
            u = -8.67+j*2.89
            t = p(u,s*1.14,5.08)
            lathe(t,[(0,.26,coal),(.21,.32,shadow),(.36,.24,brass),(.95,.21,iron),(1.05,.27,gold)],6)
            if j%2==0:
                lantern(hover(t,1.51),.31,True)
            if j>0:
                tube([p(u-k*2.89/7,s*1.14,6.03-.39*sin(k*pi/7)) for k in range(8)],.061,brass,5)
        for j in range(34):
            drape(p(rand(-8.81,8.81),s*1.46,5.2),rand(.4,2.1),pick(['70a640','287750','95ad5d']))
        for u in (-6,0,6):
            for j in range(10):
                a = j*pi/10
                b = (j+.97)*pi/10
                plate = [p(u+r*cos(t),1.71*s,1.32+r*sin(t)) for r,t in [(2.41,a),(2.41,b),(2.77,b),(2.77,a)]]
                cut(plate,p(u+2.6*cos(a+.14),1.87*s,1.32+2.6*sin(a+.14)),[iron,shadow,iron,brass])
    # Rotating paddle wheel, axle keyed into the central arch.
    def wheel(r,a,b):
        return p(r*cos(a),3.0+b,2.12+r*sin(a))
    tube([p(0,1.1,2.12),p(0,4.14,2.12)],[.265,.27],iron,10)
    for s in (-1,1):
        for r,c in [(2.04,oak),(2.39,gold)]:
            tube([wheel(r,j*tau/32,s*.66) for j in range(33)],.112,c,6,'Wheel')
        for j in range(8):
            a = j*tau/8
            tube([wheel(.2,a,s*.62),wheel(2.24,a,s*.62)],[.16,.104],cedar,5,'Wheel')
        tube([p(0,3+s*.57,2.12),p(0,3+s*.89,2.12)],[.67,.49],gold,10,'Wheel')
    for j in range(16):
        a = j*tau/16
        face('Wheel',[wheel(r,a,s) for r,s in [(1.99,-.75),(2.6,-.75),(2.6,.75),(1.99,.75)]],oak if j%2 else ash)
        face('Wheel',[wheel(2.6,t,s) for t,s in [(a,-.75),(a+.076,-.75),(a+.076,.75),(a,.75)]],teal)


def watching_flower():
    # Fit a convex cornea to the original tilted iris plane.
    center = (-13.33,8.93,-11.05)
    def eye(r,a,d):
        u,v = r*cos(a),r*sin(a)
        return center[0]+u,center[1]+d*.88836-v*.45915,center[2]+d*.45915+v*.88836
    for i in range(48):
        a,b = i*tau/48,(i+1)*tau/48
        for j in range(8):
            def arc(k,t):
                r = 1.94*k/8
                return eye(r,t,.48*(1-(k/8)**2))
            pts = [arc(j,a),arc(j+1,a),arc(j+1,b)]
            if j:
                pts.append(arc(j,b))
            face('Iris',pts,mint)
        if i%3==0:
            cut([eye(1.86,a,.09),eye(2.14,a+.11,.12),eye(2.56,a,.34),eye(2.14,a-.11,.12)],
                eye(2.14,a,.37),[brass,gold,claret,gold])
    # Tiered rosettes at the ends of the creeping tendrils.
    for j in range(28):
        a = j*tau/28
        x,_,z = ring(center,rand(4.4,6.27),a)
        y = height[cell(x,z)]
        if road[cell(x,z)]>.33 or y<.15:
            continue
        p = (x,y-.134,z)
        top = ring(p,.31,a,rand(.46,1.24))
        tube([p,ring(p,.16,a,.37),top],[.081,.052,.025],'37524a',5)
        lotus(top,rand(.24,.57),pick([claret,'e52d60','cd4b85']))


def hollow_court():
    # SM_RibCourt's six-metre processional road runs diagonally from the
    # southwest. Follow the slab edges, clear of the arch sockets.
    for j in range(5):
        for s in (-1,1):
            x = 73.292+(j-4)*2.66+s*1.845
            z = -49.781-(j-4)*2.078+s*2.36
            base = (x,height[cell(x,z)]-.26,z)
            h = .95 if j%2 else 1.48
            lathe(base,[(0,.48,iron),(.4,.42,iron),(.5,.32,brass),(h,.18,'43314b'),
                  (h+.08,.28,gold),(h+.14,.29,iron)],6)
            lantern(hover(base,h+.75),.36,True)
            for i in range(3):
                a = tau*i/3
                tube([ring(base,.2,a,h),ring(base,.52,a,h+.41),ring(base,.49,a,h+.89)],
                     [.122,.099,.009],bone,5)
    # Patinated rib sockets and ragged drapes growing from the arches.
    for i in range(5):
        for s in (-1,1):
            x,z = 83.25+(i-2)*1.21+8.41*s*.898,-57.38+(i-2)*2.46-8.41*s*.439
            p = (x,2.21,z)
            lathe(p,[(-.65,.85,iron),(.38,.87,iron),(.52,.77,brass),(.7,.62,iron)],7)
    for x,z in [(80.6,-62.8),(84.6,-55)]:
        for i in range(8):
            drape((x+rand(-.32,.32),11.09,z+rand(-.15,.15)),rand(.41,2.05),'336c64')


def willow(x,z,size,hue):
    # Swamp cypress with prop roots, layered boughs and flowering streamers.
    y = height[cell(x,z)]-.5 if max(abs(x),abs(z))<123 else -2
    p = (x,y,z)
    scale = size/10
    twist = rand(0,tau)
    trunk = [p,hover(p,size*.26),ring(p,scale*.62,twist,size*.52),ring(p,scale*.55,twist+2,size*.81)]
    tube(trunk,[1.34*scale,.72*scale,.57*scale,.31*scale],['322337','332536','483042','654454'],8,'Tree')
    for i in range(7):
        a = i*tau/7+twist
        foot = ring(p,rand(1.42,3.8)*scale,a,-1)
        tube([trunk[1],ring(p,1.45*scale,a,size*.18),foot],
             [.59*scale,.41*scale,.19*scale],'432b37',5,'Tree')
        branch = ring(p,rand(2.43,4.64)*scale,a,rand(.65,1.12)*size)
        tube([trunk[2],ring(p,2*scale,a+.18,size*.64),branch],
             [.41*scale,.33*scale,.17*scale],['432b37','483141','5b3e46'],5,'Tree')
        palette = (['146654','298c76','7ab04e','499055'] if hue==0 else
                   ['51345c','903e74','bd6181','725277'])
        r = scale*rand(1.81,2.52)
        # Loose layers of leaf fans rather than solid hemispheres.
        cut([ring(branch,r*rand(.49,.84),k*tau/10,rand(-.27,.06)) for k in range(10)],
            hover(branch,r*.39),palette,'Crown')
        for j in range(16):
            a = tau*j/16+rand(-.091,.091)
            foot = ring(branch,rand(.06,.32)*r,a,r*rand(.23,.41))
            middle = ring(branch,rand(.45,.69)*r,a,r*rand(.26,.51))
            tip = ring(branch,rand(.87,1.19)*r,a,r*rand(-.39,.19))
            cut([foot,ring(middle,.23*r,a-1.6),tip,ring(middle,.31*r,a+1.6)],
                hover(middle,.14),[palette[2],palette[1],palette[3],palette[2]],'Crown')
            # Split the ends into drooping fronds with a pale vein.
            length = rand(.67,1.71)*r
            for k in range(3):
                t = a+(k-1)*.19
                base = ring(branch,r*.57,t,.22*r)
                knee = ring(branch,rand(.71,1.11)*r,t,-.22*length+.12*r*sin(j*2.7+k))
                end = ring(branch,rand(.54,1.16)*r,t+.23*sin(j*4.),-length*rand(.6,1.12))
                wide = r*rand(.065,.17)
                cut([base,ring(knee,wide,t-1.57),end,ring(knee,wide,t+1.57)],
                    ring(knee,.14,t),[palette[2],palette[1],palette[0],palette[3]],'Crown')
                if k==1:
                    tip2 = hover(end,-rand(.44,1.38))
                    face('Crown',[ring(knee,.054,t+1.57),ring(knee,.054,t-1.57),tip2],palette[2])
                    lathe(tip2,[(-.19,.01,gold),(0,.084,gold),(.17,.032,mint if not hue else silk)],4,'Light')


def groves():
    for i,(x,z) in enumerate([(23,5),(39,25),(-26,-1),(-30,-31),(-73,-58),(-58,-43),
                               (-25,-20),(81,22),(66,34),(5,-24),(40,-7),(90,-71)]):
        willow(x,z,rand(7.6,10.77),i%3==0)
    # Patches of flowering reeds on the approach to each of the four crossings.
    for start,end,_ in spans()[:4]:
        for point in (start,end):
            for i in range(32):
                u,_,v = ring((point[0],0,point[1]),rand(2.8,6.45),rand(0,tau))
                t = cell(u,v)
                if height[t]<.08 or road[t]>.31:
                    continue
                foot = (u,height[t]-.09,v)
                stalk = hover(foot,rand(.43,1.11))
                tube([foot,stalk],.026,'41994b',4,'Weed')
                lotus(stalk,.185,pick(['ef577a','ffc258','b282ee']))
    # Thinner layers of trees over the distant horizon.
    for i in range(105):
        a = i*tau/105
        d = rand(138,162)/max(abs(cos(a)),abs(sin(a)))
        p = (d*cos(a),-3,d*sin(a))
        h = rand(13,34)
        tube([p,ring(p,2,a,h*.66),hover(p,h)],[2.5,1.8,1.12],'242637',6,'Skyline')
        for j in range(3):
            r = rand(5.5,10)
            lathe(ring(p,r*.56,a+j*2,h+j*2),[(-4,.85,'324662'),(0,r,'1f454d'),
                  (r*.44,r*.73,'366566'),(.75*r,.12*r,'548073')],7,'Skyline')

def export(name):
    scene = bpy.data.scenes.new('Reedwater')
    bpy.context.window.scene = scene
    for i,((x,y,z),spirit) in enumerate(lamps):
        socket = bpy.data.objects.new(('Spirit_' if spirit else 'Ember_')+str(i),None)
        socket.location = (x,-z,y)
        scene.collection.objects.link(socket)
    mat = bpy.data.materials.new('Pigment')
    mat.use_nodes = True
    attr = mat.node_tree.nodes.new('ShaderNodeVertexColor')
    attr.layer_name = 'Paint'
    mat.node_tree.links.new(attr.outputs[0],mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    palette = {}
    for key,rows in groups.items():
        mesh = bpy.data.meshes.new(key)
        verts,faces,colors = {},[],[]
        for points,c in rows:
            ids = [verts.setdefault((x,-z,h),len(verts)) for x,h,z in points]
            if c not in palette: palette[c] = [*(v/255. for v in bytes.fromhex(c)),1.]
            colors.extend([palette[c]]*len(ids))
            faces.append(ids)
        mesh.from_pydata(list(verts),[],faces)
        mesh.materials.append(mat)
        pigment = mesh.color_attributes.new(name='Paint',type='BYTE_COLOR',domain='CORNER')
        pigment.data.foreach_set('color',np.asarray(colors,dtype=np.float32).ravel())
        mesh.update()
        scene.collection.objects.link(bpy.data.objects.new(key,mesh))
    bpy.ops.export_scene.gltf(filepath=str(root/'assets/worlds/wetlands'/name),
        export_format='GLB',use_active_scene=True,export_animations=False,export_vertex_color='ACTIVE')

if 'crossings' in sys.argv:
    for idx,span in enumerate(spans()[4:]):
        bridge(idx+4,*span)
    export('reedwater_crossings.glb')
    raise SystemExit
for idx,span in enumerate(spans()[:4]):
    bridge(idx,*span)
sluice()
watching_flower()
hollow_court()
channels()
groves()
export('reedwater_detail.glb')
