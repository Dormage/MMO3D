"""Blender 5 background --factory-startup --python tools/build_aerie_detail.py.
Decorative render batches only. Source points use sky_archipelago's (x,z,height).
"""
import gzip
import json
import random
from collections import defaultdict, Counter
from math import sin, cos, tau, pi, hypot, atan2, ceil
from pathlib import Path
import bpy
import numpy as np

root = Path(__file__).resolve().parents[1]
with gzip.open(root/'art/archipelago/batches.json.gz') as f:
    source = json.load(f)
rng = random.Random(7901)
rand, pick = rng.uniform, rng.choice
groups = defaultdict(list)
gold, bronze, light, blue, dark = 'eeb45d','aa6c37','fff1be','239bb3','244367'


def polar(p,a,r,h=0):
    return p[0]+r*cos(a),p[1]+r*sin(a),p[2]+h


def face(kind,points,c):
    x,z,_ = points[0]
    if kind.startswith('Gorget_'):
        # A dragon's carving shares that dragon's animated stone shader.
        groups[kind].append((points,bytes(round(255*(v/255.)**2.2) for v in bytes.fromhex(c)).hex()))
        return
    if kind in ('Crown','Bloom'):
        kind = 'Garden'
    groups[f'{kind}_{int((x+154)//44)}_{int((z+154)//44)}'].append((points,c))


def lathe(kind,p,profile,n=8):
    last = []
    for h,w,c in profile:
        ring = [polar(p,k*tau/n,w,h) for k in range(n)]
        if last:
            for k in range(n):
                face(kind,[last[k-1],last[k],ring[k],ring[k-1]],c)
        last = ring
    face(kind,last,profile[-1][2])


def leaf(kind,p,a,length,width,h,c,fold=.08):
    mid = polar(p,a,length*.49,h*.57+fold)
    end = polar(p,a,length,h)
    left,right = [polar(mid,a+s*pi/2,width,-fold) for s in (-1,1)]
    face(kind,[p,left,mid],c)
    face(kind,[left,end,mid],c)
    face(kind,[mid,end,right],c)
    face(kind,[mid,right,p],c)


def bloom(p,r,petals,color):
    for j in range(petals):
        a = j*tau/petals
        face('Garden',[p,polar(p,a-.43,r,r*.48),polar(p,a+.43,r,r*.32)],color)
    face('Garden',[polar(p,j*pi*.5,r*.37,r*.22) for j in range(4)],'ffcf58')


def paving(p,r):
    # Radial, individually cut limestone tiles, gilt tracery and compass points.
    for n,u,v,c,h in [(32,.025,.78,'44768b',.021),(32,.78,.805,gold,.024),
                      (32,.805,.963,'d4c393',.022),(32,.963,.987,bronze,.019),
                      (32,.987,1,light,.016)]:
        for i in range(n):
            a = i*tau/n
            b = (i+1)*tau/n-.004
            shade = pick(['e8dbb8','eedfba','fff0c8','d3c7ac']) if u==.025 else c
            face('Inlay',[polar(p,t,d*r,h) for t,d in [(a,u),(a,v),(b,v),(b,u)]],shade)
    for i in range(16):
        a = tau*i/16
        for sign,c in [(-1,blue),(1,dark)]:
            face('Inlay',[polar(p,a,.1*r,.032),polar(p,a+sign*.168,.35*r,.032),
                          polar(p,a,r*(.777 if i%2==0 else .551),.032)],c)
        for t,d,w,c in [(a,.884,.061,blue),(a+pi/16,.88,.031,bronze)]:
            face('Inlay',[polar(p,t+da,r*(d+dr),.033) for da,dr in [(0,w),(.043,0),(0,-w),(-.043,0)]],c)
    lathe('Inlay',p,[(.033,.234*r,bronze),(.039,.21*r,gold),(.042,.18*r,blue)],16)


def architraves():
    paving((0,0,0),4.6)
    for x,z,h,u,v,k in json.loads((root/'data/sky_spans.json').read_text()):
        length = hypot(u-x,v-z)
        a = atan2(v-z,u-x)
        def deck(t,w,y):
            return polar(polar((x,z,h),a,t),a+pi/2,w,y+(k-h)*t/length-.36*sin(pi*t/length))
        for side in (-1,1):
            for t in (0,length):
                p = deck(t,side*2,0)
                lathe('Brass',p,[(-.29,.34,dark),(.21,.341,dark),(.26,.34,gold),
                      (.38,.253,bronze),(1.21,.19,dark),(1.33,.266,gold),(1.48,.29,bronze),
                      (1.56,.342,light),(1.73,.26,blue),(1.8,.31,gold)])
                for j in range(4):
                    leaf('Brass',polar(p,a+j*pi/2,.27,1.67),a+j*pi/2,.15,.076,.46,gold)
                # Outward-facing silk streamers with gold hem and a pointed swallowtail.
                for j in range(12):
                    def flag(s,d):
                        return deck(t+d*(.78 if t==0 else -.78),side*(2.12+s*.161+.25*d),
                                    1.65-d*(1.15+.56*abs(s-6)/6)+.105*sin(s*.89))
                    for top,bot,c in [(0,.092,gold),(.092,.84,'188593'),(.84,.93,gold),(.93,1,dark)]:
                        face('Silk',[flag(j,top),flag(j+1,top),flag(j+1,bot),flag(j,bot)],c)
            # Ferrules on the shorter posts, brass studs and dark edge stringers.
            count = ceil(length/3.5)
            for i in range(1,count):
                p = deck(length*i/count,side*2,0)
                lathe('Brass',p,[(1.07,.19,gold),(1.15,.202,light),(1.29,.034,bronze)],6)
            count = ceil(length/.49)
            for i in range(count):
                t = (i+.5)*length/count
                face('Brass',[deck(t+dt,side*(1.72+dw),.062) for dt,dw in [(-.073,0),(0,.064),(.073,0),(0,-.064)]],gold)
                face('Brass',[deck((i+j)*length/count,side*w,.051) for j,w in [(0,1.89),(0,1.99),(1,1.99),(1,1.89)]],bronze)
        for t in (0,length):
            for j in range(-4,5):
                p = deck(t,j*.416,.074)
                face('Brass',[polar(p,a+b*pi/2,.168 if b%2==0 else .123) for b in range(4)],light if j%2==0 else blue)


def ponds():
    # Triangulation interior edges occur twice. The single edges are the actual lip.
    edges = Counter()
    lips = [pts[0] for pts,_ in source['Cascade']]
    def over_falls(p):
        return any(abs(p[0]-x)<.48 and abs(p[1]-z)<.48 for x,z,h in lips)
    for points,_ in source['Lagoon']:
        for j in range(3):
            edges[tuple(sorted((tuple(points[j-1]),tuple(points[j]))))] += 1
    for (a,b),count in edges.items():
        if count>1: continue
        x,z,h = a
        angle = atan2(b[1]-z,b[0]-x)
        length = hypot(b[0]-x,b[1]-z)
        if over_falls(polar(a,angle,length*.5)): continue
        for j in range(ceil(length*2.7)):
            p = polar(a,angle,j*.37)
            r = rand(.14,.43)
            lathe('Bank',p,[(-.21,r*.79,dark),(.062,r,pick(['728895','7c8e92','67758b'])),
                         (r*.47+.033,.66*r,pick(['a9c2a8','88aa92','cfc7a7']))],5)
            if rng.random()<.54:
                for k in range(8):
                    leaf('Garden',p,k*2.4,rand(.1,.45),.048,rand(.24,.76),pick(['469d72','8fc867','cdde7d']))
                if rng.random()<.46: bloom(polar(p,0,0,.49),.145,6,'ffe0a6')
    # Floating lotus colonies, confined to the interiors of larger triangles.
    for points,_ in source['Lagoon']:
        a,b,c = points
        area = abs((b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1]))
        if area<4 or rng.random()>.34: continue
        u,v = rand(.21,.42),rand(.21,.4)
        p = tuple(x*u+y*v+z*(1-u-v) for x,y,z in zip(*points))
        if over_falls(p): continue
        for j in range(rng.randint(2,5)):
            q = polar(p,j*2.4,rand(.46,.61) if j else 0,.031+j*.003)
            r = rand(.18,.334)
            for k in range(9):
                face('Pads',[q,polar(q,j+.62*k,r),polar(q,j+.62*(k+1),r)],'4ba978' if k%2 else '59bf85')
            if not j: bloom(polar(q,0,0,.038),.247,8,pick(['ff9fbb','fff3cd']))


def groves():
    # The original crowns have two seven-sided lobes and seven outer bracts.
    crowns = [q for q,c in source['Needles'] if len(q)==4]
    assert len(crowns)%63==0
    for i in range(0,len(crowns),63):
        row = np.array(crowns[i:i+28]).reshape(-1,3)
        x,z,h = row.mean(axis=0)
        r = (row[:,0].max()-row[:,0].min())*.5
        p = x,z,h
        autumn = x< -55 and z< -50
        palette = ['eda15e','ffbf64','df7758'] if autumn else ['74d596','adeb9e','4dbc90','b7ec83']
        for j in range(38):
            a = j*2.4
            height = j/38
            dist = r*(1.12-.91*height)
            q = polar(p,a,dist*.79,r*(height*.71-.18))
            leaf('Crown',q,a+.55,r*rand(.29,.613),r*.142,r*(height-.66)*.52,pick(palette),r*.125)
        # Hanging racemes in the wind; vary the blossom dye by island.
        colors = ['ffaabd','f78ead','ffdaba'] if z<45 else ['ceacff','a17dff','c195eb']
        for j in range(3):
            a = rand(0,tau)
            q = polar(p,a,r*.956,r*.043)
            for k in range(6):
                tip = polar(q,k*2.4,r*.086,-k*.216*r)
                w = r*(.19-.022*k)
                face('Bloom',[polar(tip,a,-w),polar(tip,a+1.57,w,.188*r),
                              polar(tip,a,w),polar(tip,a,0,-.246*r)],pick(colors))
                face('Bloom',[polar(tip,a+1.57,-w),polar(tip,a,w,.188*r),
                              polar(tip,a+1.57,w),polar(tip,a,0,-.246*r)],pick(colors))
    # Replace the identical upright purple spikes with low scattered wildflowers.
    for i in range(0,len(source['Petals']),56):
        p = source['Petals'][i][0][0]
        if hypot(*p[:2])<5.2: continue
        color = pick(['ffd258','ff99a7','fff2b7','c3a2ff','fff6e2'])
        for j in range(7):
            a = j*2.4
            q = polar(p,a,rand(0,.52),.034)
            leaf('Garden',q,a,.26,.081,rand(.13,.41),pick(['57aa74','9bd66d','387e65']))
            if j<4: bloom(polar(q,a,.16,.176),rand(.134,.216),5,color)
    for x,h,z,s,kind in json.loads((root/'data/sky_crystals.json').read_text()):
        for j in range(19):
            a = j*2.4
            q = polar((x,z,h),a,rand(1.09,1.58)*s)
            leaf('Garden',q,a,.57,.147,rand(.21,.76),pick(['378b71','93c868','4cbaa9']))
            if j%4==0: bloom(polar(q,a,.39,.33),.16,6,'ffd37a')


def vines():
    # Trail flowering tendrils from the existing ivy on the outer cliff faces.
    # Five stems, each with two four-sided segments and three caps.
    assert len(source['Ivy'])%55==0
    for i in range(0,len(source['Ivy']),55):
        stems = source['Ivy'][i:i+55]
        for j in (0,2,4):
            root = np.mean(stems[11*j+5][0],axis=0)
            end = np.mean(stems[11*j+10][0],axis=0)
            for k in range(7):
                p = root+(end-root)*(k/7)
                a = j+k*2.4
                leaf('Ivy',p,a,rand(.29,.64),.134,-.43,pick(['81c063','4aab78','96d684']),.048)
            if j==2:
                for k in range(5):
                    leaf('Ivy',end,k*tau/5,.21,.122,-.72,'f3a5cc',.034)


def dragon_carvings():
    # Local coordinates match dragon() in sky_archipelago. The original stone
    # head and wing vertices are displaced by the same amounts as these pieces.
    bone,ivory,patina,lapis = 'd1c5a5','f6edcd','669497','2cd6ed'
    for i,(x,h,z,a) in enumerate(json.loads((root/'data/sky_dragons.json').read_text())):
        group = f'Gorget_{i}'
        def place(pt):
            u,v,y = pt
            return x+cos(a)*u-sin(a)*v,z+sin(a)*u+cos(a)*v,h+y
        def blade(pts,widths,colors):
            axis = np.subtract(pts[-1],pts[0])
            axis /= np.linalg.norm(axis)
            right = np.cross(axis,(0.,1.,0.))
            right /= np.linalg.norm(right)
            up = np.cross(axis,right)
            for j,(pt,w) in enumerate(zip(pts,widths)):
                ring = [place(pt+w*(right*cos(k*tau/6)+up*sin(k*tau/6))) for k in range(6)]
                if j:
                    for k in range(6):
                        face(group,[prev[k-1],prev[k],ring[k],ring[k-1]],colors[j-1])
                prev = ring
        # Crown jewel and channel down the nose.
        blade([(-.4,-1.69,7.67),(-.4,-1.57,8.07),(-.4,-1.19,8.88)],
              [.34,.293,.012],[gold,lapis])
        blade([(-.4,-1.57,7.93),(-.4,-2.14,7.79),(-.4,-3.3,7.11)],
              [.24,.129,.026],[gold,ivory])
        for side in (-1,1):
            # Swept cheek plates with two shorter fins, crown and tusks.
            for j in range(3):
                y = 7.52-j*.26
                blade([(-.4+.49*side,-1.51,y),(-.4+.89*side,-1.12,y-.04),
                       (-.4+side*(1.91-.17*j),-.34+j*.12,y+.37)],
                      [.25,.24,.009],[patina,ivory if j==0 else bone])
            blade([(-.4+side*.41,-1.37,7.53),(-.4+side*.86,-.67,8.04),
                   (-.4+side*1.1,-.38,8.61),(-.4+side*1.27,-.56,9.21)],
                  [.23,.278,.154,.009],[bone,gold,ivory])
            blade([(-.4+side*.28,-2.67,7.12),(-.4+side*.393,-2.68,6.83),
                   (-.4+side*.52,-2.41,6.34)],[.149,.139,.014],[gold,bone])
            # Lapped scales over the breast and carved vanes on the wing ridges.
            for j in range(6):
                y = 3.46+.47*j
                depth = -.97+j*.174
                q = [(.24,depth+.31,y+.36),(.81,depth+.32,y+.21),(.18,depth-.36,y-.48),
                     (-.04,depth-.22,y+.18),(.4,depth-.33,y+.11)]
                crown = [place((side*u,v,w)) for u,v,w in q]
                for k,c in enumerate([bone,patina,ivory,gold]):
                    face(group,[crown[k-1 if k else 3],crown[k],crown[4]],c)
            for j in range(5):
                u = 2.4+j*.91
                y = 5.86+min(j,2)*.455-max(j-2,0)*.112
                v = .51+min(j,2)*.17
                blade([(side*u,v,y-.2),(side*(u+.48),v,y+.27),
                       (side*(u+1.13),v+.095,y+.69-j*.07)],
                      [.29,.221,.012],[patina,gold if j%2==0 else ivory])


def sanctuaries():
    # Match the outer orbit and three levitating spires of each encounter.
    # Keep the inner floor low and matte so combat telegraphs are legible.
    for p,sides,jewel,slate,pale in [
            ((92,-95,12),6,'af79df','635079','c5bcdc'),
            ((-93,95,6),12,'36aebd','335978','93cec6'),
            ((-97,-102,10),8,'ee8741','723c43','efbd87')]:
        for i in range(72):
            a,b = i*tau/72,(i+1)*tau/72-.004
            for u,v,c in [(.001,2.1,slate),(2.1,2.18,gold),(2.18,4.97,pale),
                          (4.97,5.08,bronze),(5.08,5.85,slate),(5.85,5.97,gold)]:
                face('Inlay',[polar(p,t,d,.013) for t,d in [(a,u),(a,v),(b,v),(b,u)]],c)
        for i in range(sides):
            a = i*tau/sides
            for sign,c in [(-1,jewel),(1,slate)]:
                def tile(coords):
                    return [polar(p,a+sign*dx*pi/sides,r,.023) for dx,r in coords]
                if sides==6: # Prismarch's cut amethyst
                    face('Inlay',tile([(0,.64),(.71,3.54),(0,4.94)]),c)
                    face('Inlay',tile([(.71,3.54),(.87,3.63),(0,4.94)]),gold)
                elif sides==12: # swept azure scales
                    face('Inlay',tile([(0,2.18),(.91,2.81),(.77,3.54),(0,4.7)]),c)
                    face('Inlay',tile([(0,4.7),(.77,3.54),(1,3.62),(0,4.97)]),gold)
                else: # Eclipse rays
                    face('Inlay',tile([(0,4.96),(.54,2.18),(0,1.53)]),c)
                    face('Inlay',tile([(.64,2.18),(1,2.18),(1,3.71)]),bronze)
        for k in (-1,0,1):
            a = atan2(p[1],p[0])+k*.83
            q = polar(p,a,7,3.433)
            lathe('Brass',q,[(1.46,.755,slate),(1.59,.77,gold),(1.72,.736,bronze),
                             (1.87,.705,jewel),(1.96,.707,gold)],7)
            for i in range(7):
                angle = tau*i/7
                leaf('Brass',polar(q,angle,.55,1.64),angle,.38,.162,1.15,gold)
    for x,h,z,a in json.loads((root/'data/sky_dragons.json').read_text()):
        p = x,z,h
        for i in range(10):
            u,v = a+i*tau/10,a+(i+1)*tau/10
            for y,r in [(.23,2.26),(.56,1.93),(.9,1.6)]:
                face('Brass',[polar(p,t,r,d) for t,d in [(u,y-.062),(u,y),(v,y),(v,y-.062)]],gold)
            for side in (-1,1):
                face('Inlay',[polar(p,t,r,.018) for t,r in [(u,2.18),(u+side*.208,2.39),
                     (u,2.95 if i%2 else 3.38)]],dark if side<0 else blue)


def export():
    scene = bpy.data.scenes.new('Aerie detail')
    bpy.context.window.scene = scene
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
            ids = [verts.setdefault((x,-z,h),len(verts)) for x,z,h in points]
            if c not in palette: palette[c] = [*(v/255. for v in bytes.fromhex(c)),1.]
            colors.extend([palette[c]]*len(ids))
            faces.append(ids)
        mesh.from_pydata(list(verts),[],faces)
        mesh.materials.append(mat)
        pigment = mesh.color_attributes.new(name='Paint',type='BYTE_COLOR',domain='CORNER')
        pigment.data.foreach_set('color',np.asarray(colors,dtype=np.float32).ravel())
        mesh.update()
        scene.collection.objects.link(bpy.data.objects.new(key,mesh))
    bpy.ops.export_scene.gltf(filepath=str(root/'assets/worlds/island/aerie_detail.glb'),
        export_format='GLB',use_active_scene=True,export_animations=False,export_vertex_color='ACTIVE')


architraves()
ponds()
groves()
vines()
sanctuaries()
dragon_carvings()
export()
