"""Rebuild the decorative GLB with Blender -b --factory-startup -P tools/build_lair_relics.py.

Authored in the same XY plane as build_dragon_lair. The original cavern stays
the only source of collision. Vault crystals use facet UVs. Other batches use UV.x to select a relic finish.
"""
import bpy
import math
import random
from math import cos, sin, tau, pi, radians
from mathutils import Vector as V
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / 'assets/worlds/dragon_lair/relics.glb'
rng = random.Random(6021)
bpy.ops.wm.read_factory_settings(use_empty=True)
stone = (0.13, .125, .20)
slate = (.21, .22, .31)
bronze = (.42, .235, .15)
gold = (.82, .53, .24)
gilt = (1, .77, .39)
silk = (.43, .06, .16)
amethyst = (.64, .29, 1)
ice = (.37, .82, 1)
glow = (1, .46, .10)
up = V((0, 0, 1))
east = V((1, 0, 0))
north = V((0, 1, 0))
vertices, faces, paint, uv = [], [], [], []


def facet(points, color, kind=0, weight=0.0, shade=1.0):
    i = len(vertices)
    vertices.extend(points)
    faces.append(tuple(range(i, i+len(points))))
    paint.extend([tuple(min(1., c*shade) for c in color) + (1.,)] * len(points))
    for j in range(len(points)):
        v = weight[j] if isinstance(weight, list) else weight
        uv.append((kind, 1.0-v))  # glTF reverses texture V


def batch(name):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    colors = mesh.color_attributes.new(name="Color", type='BYTE_COLOR', domain='POINT')
    for dst, c in zip(colors.data, paint):
        dst.color = c
    mesh.uv_layers.new()
    for dst, coord in zip(mesh.uv_layers.active.data, uv):
        dst.uv = coord
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    vertices.clear()
    faces.clear()
    paint.clear()
    uv.clear()


def circle(center, x, y, angle):
    return center + x*cos(angle) + y*sin(angle)


def spindle(a, b, profile, color, sides=6, kind=0, phase=0, crystal=None):
    """Faceted lathe, profile in fractional distance along the axis and metres."""
    axis = (b-a).normalized()
    x = axis.cross(east if abs(axis.x)<.8 else north).normalized()
    y = axis.cross(x)
    for i in range(sides):
        t = phase + i*tau/sides
        v, w = circle(V(), x, y, t), circle(V(), x, y, t+tau/sides)
        hue = rng.uniform(.86, 1.04)
        for (u, r), (f, s) in zip(profile, profile[1:]):
            p, q = a.lerp(b, u), a.lerp(b, f)
            corners = [p+v*r, p+w*r, q+w*s, q+v*s]
            heights = [u, u, f, f]
            if not s:
                corners.pop()
                heights.pop()
            if not r:
                corners.pop(0)
                heights.pop(0)
            if crystal is None:
                facet(corners, color, kind, heights, hue)
            else:
                # The cap and hanging points taper to U=.5. Store the
                # remaining width with the palette and per-face brightness.
                start = len(vertices)
                vertices.extend(corners)
                faces.append(tuple(range(start, start + len(corners))))
                for t, v_coord in zip(([0, 1, 1, 0] if s else [0, 1, .5]), heights):
                    uv.append((t, 1.0-v_coord))
                    paint.append((crystal, color[0] * 4 * hue, float(t != .5), 1.0))


def bar(a, b, r, color, kind=0, sides=5):
    spindle(a, b, [(0, r), (1, r)], color, sides, kind)


def ring(c, x, y, radius, width, color, segments=48, kind=1):
    for i in range(segments):
        a, b = tau*i/segments, tau*(i+1)/segments
        v, w = circle(V(), x, y, a), circle(V(), x, y, b)
        facet([c+v*radius, c+v*(radius+width), c+w*(radius+width), c+w*radius], color, kind)


def wall(deg):
    a = radians(deg)
    x, y = cos(a), sin(a)
    r = 33.5 / (abs(x)**2.8+abs(y)**2.8)**(1/2.8)
    r *= 1+.05*sin(3*a+.7)+.03*sin(5*a+2.1)+.02*sin(9*a+.3)+.02*sin(13*a+1)
    return V((x, y, 0)), V((-y, x, 0)), r


def lantern(p, scale, color):
    def at(z):
        return p+up*z*scale
    spindle(at(-.96), at(.96), [(0, 0), (.48, .41*scale), (.55, .4*scale), (1, 0)], color, 6, 2)
    for s in (-1, 1):
        spindle(at(s*.5), at(s*1.03), [(0, .28*scale), (.24, .26*scale), (1, .055*scale)], gold, 6, 1)


def brazier(c, d, x):
    # Three hooked prongs cradle a bowl of everfire.
    bar(c + d*2.7-up*.7, c, .26, bronze, 1)
    spindle(c-up*.84, c, [(0, .18), (.32, .53), (.82, 1.04), (1, 1.06), (1, 0)], bronze, 9, 1)
    bar(c-up*.15, c, 1.09, gold, 1, 9)
    for k in range(3):
        v = circle(V(), d, x, k*tau/3)
        spindle(c+v*.93-up*.21, c+v*1.12+up*.82, [(0, .15), (1, 0)], gold, 5, 1)
    for k in range(6):
        v = circle(V(), d, x, k*tau/5)
        p = c+v*(.54 if k else 0)
        b = p + up*(rng.uniform(.83, 1.59) if k else 2.15) - v*.22
        spindle(p, b, [(0, .34), (.36, .29), (.69, .14), (1, 0)], glow, 5, 4)
    for k in range(12):
        p = c+up*rng.uniform(.6, 3.1)+x*rng.uniform(-.88,.88)+d*rng.uniform(-.46,.46)
        spindle(p, p+up*.12, [(0,0), (.4,.033), (1,0)], gilt, 3, 5)


def standard(c, d, x):
    # Bordered fork-tail silk with the same split-pupil crest as the reliquary.
    def cloth(t, f, offset=0.0):
        bottom = 5.5 + max(0., f-.6)*2.5*(1.41*abs(t)-.57*cos(3*pi*t))
        return c + x*t*1.62 - up*f*bottom - d*(.25+.17*cos(3*pi*t)+.18*f+offset)
    bar(c-x*2.0, c+x*2.0, .095, gold, 1)
    for i in range(20):
        u, v = i*.1-1, i*.1-.9
        for j in range(7):
            h, l = j/7, (j+1)/7
            col = gold if i in (0, 19) or j==0 else silk
            facet([cloth(u,h), cloth(v,h), cloth(v,l), cloth(u,l)], col, 3, [h,h,l,l], .8+.18*cos((u+v)*pi*3))
    def mark(u,v):
        pts = [(u,.49-.155*(1-abs(u)/.8)),(v,.49-.155*(1-abs(v)/.8)),
               (v,.49+.155*(1-abs(v)/.8)),(u,.49+.155*(1-abs(u)/.8))]
        for k in range(2):
            a,b = pts[k*2:k*2+2]
            coords = [a,b,(b[0],b[1]+.034),(a[0],a[1]+.034)]
            facet([cloth(t,f,.05) for t,f in coords], gilt, 3, [f for t,f in coords])
    for i in range(-8,8):
        mark(i*.1, (i+1)*.1)
    facet([cloth(t,f,.064) for t,f in [(0,.21),(.13,.5),(0,.81),(-.13,.5)]],
          gilt,3,[.21,.5,.81,.5])


def niche(deg):
    d,x,r = wall(deg)
    c = d*(r-3.85)
    # Corbelled window elevated above the player. A pointed arch made of
    # individual voussoirs brackets the banner, with gold on the inside lip.
    for sign in (-1,1):
        p = c + x*sign*2.43
        bar(p+up*1.1+d*5.7,p+up*4.5,.83,slate)
        bar(p+up*4.5,p+up*12.2,.53,slate,0,8)
        for z in [4.5, 5, 11.6, 12.1]:
            bar(p+up*z,p+up*(z+.21),.68,gold if z in (5,11.6) else bronze,1,8)
        def arc(t):
            return c+x*sign*(2.43*(1.-t**1.95))+up*(12.15+4.4*t)
        for k in range(7):
            a,b = arc(k/7),arc((k+1)/7)
            bar(a,b,.55,stone if k%2 else slate,0,6)
            bar(a-d*.5,b-d*.5,.087,gold,1)
        brazier(p-d*1.04+up*5.64,d,x)
        spindle(p+up*12,p+x*sign*.52+up*15,[(0,.49),(.35,.38),(1,0)], bronze,6,1)
    standard(c-d*.56+up*12.23,d,x)
    lantern(c+up*15.3-d*.56,.92,amethyst)
    spindle(c+d*4.25+up*.4,c+up*4.45,[(0,.38),(.6,.81),(1,1.53)],slate,8)
    spindle(c+up*3.94,c+up*4.5,[(0,1.15),(.9,1.67),(1,1.71)],bronze,8,1)
    for h in [4.48,12.12]:
        bar(c-x*2.55+up*h,c+x*2.55+up*h,.33,bronze,1)
        bar(c+d*6+up*h,c+up*h,.47,stone)


# Irregular columnar joints break up the bare cave walls. The feet sit
# against solid rock and the upper fan continues out of the ceiling.
# Match the nearest foreground growth.
stations = [(0,1), (24,1), (45,0), (135,0), (164,0), (180,1),
            (225,1), (252,1), (282,0), (315,0), (338,1), (360,1)]
for side in range(4):
    for i in range(29):
        deg = side*90+i*90/29
        if abs(deg-270)<10 or abs(deg-90)<17:
            continue
        d,x,r = wall(deg)
        w = rng.uniform(.98,1.94)
        h = rng.uniform(4.5,17.4)
        foot = d*(r+.06)
        top = d*(r-1.6-.009*h*h) + x*rng.uniform(-.74,.74)+up*h
        blue = min(stations, key=lambda a: abs(a[0]-deg))[1]
        spindle(foot-up*.4, top, [(0,w*1.3),(.64,w),(.94,w*.86),(1,w*.26),(1,0)],
                rng.choice([stone,slate,(.16,.145,.225)]), 6, 0, rng.random(), crystal=blue)
        if i%2:
            tip = d*(r-5.04)+up*rng.uniform(11.9,19.5)
            spindle(d*(r-1.25)+up*27,tip,[(0,w*1.51),(.55,w*.74),(.72,w*.48),(1,0)],stone, crystal=blue)
    batch("VaultCrystal_%d"%side)
    for a in [[19,54],[127,161],[203,246],[294,338]][side]:
        niche(a)
    batch("Vault_%d"%side)

# An eclipse reliquary framing the ancient dragon skeleton.
hub = V((0, 25.65, 13.42))
for r, w, mat in [(8.6,.24,bronze),(8.44,.065,gilt),(7.7,.1,gold),(6.93,.06,bronze)]:
    ring(hub,east,up,r,w,mat,96)
for j in range(48):
    a = tau*j/48
    d = circle(V(),east,up,a)
    x = circle(V(),east,up,a+pi/2)
    l = 3.35 if not j%6 else (1.86 if not j%2 else .65)
    if d.z < -.87:
        l *= .32
    c = hub+d*8.83
    facet([c-x*.32,c+d*l,c+d*.43], gold,1)
    facet([c+x*.32,c+d*l,c+d*.43], bronze,1)
    facet([c-x*.16-d*.7,c-d*1.28,c+x*.16-d*.7,c-d*.32],amethyst if j%3 else gilt,2)
for sign in (-1,1):
    c = hub+east*sign*8.7
    bar(c+north*8,c,.34,bronze,1)
    for n in range(3):
        a = c+east*sign*(n*.86)+up*(.72*n)
        b = a-up*(6.55-n*1.45)
        bar(a+up*.7+north*8,a,.085,gold,1)
        bar(a,b,.044,gold,1)
        lantern(b,.72,ice if n==1 else amethyst)
    # A hooked votive blade driven into the gold pile.
    a = radians(58 if sign==1 else 122)
    d, x, r = wall(math.degrees(a))
    base = d*r*.82
    for i in range(3):
        p = base+x*(i-1)*1.12
        v = (up+x*(i-1)*.39).normalized()
        q = p+v*(3.92 if i==1 else 2.97)
        bar(p, q,.235,slate,0,4)
        bar(q-.65*x, q+.65*x,.105,gold,1)
        bar(q,q+v*.67,.095,bronze,1)
        lantern(q+v*.66,.23,glow)

# Brood shrine. Three egg shells set into the existing north-wall boulder.
d, x, r = wall(86)
base = d*(r-5.57) + x*1.9
for i, color in enumerate([glow,gilt,ice]):
    c = base+x*(i-1)*1.66
    h = [3.8,4.62,3.54][i]
    spindle(c-up*.25,c+up*h,[(0,.49),(.16,.73),(.35,.8),(.61,.74),(.89,.43),(1,0)],stone,9)
    for sign in (-1,1):
        spindle(c+d*.15+x*sign*.74, c+x*sign*1.25+up*2, [(0,.33),(.4,.25),(1,0)],bronze,5,1)
    for f, radius in [(.35,.803),(.61,.745)]:
        p = c+up*(-.25+(h+.25)*f)
        bar(p,p+up*.08,radius,gold,1,9)
    lantern(c-d*.75+up*(-.25+(h+.25)*.61),.65,color)
batch('Reliquary')

# Floor: an inlaid brass compass. Only a few millimetres above the stone
# and below all gameplay discs. The forward points align with the radial ticks.
for i in range(16):
    t = i*tau/16
    d = circle(V(),east,north,t)
    x = circle(V(),east,north,t+pi/2)
    length = 18.86 if i%2==0 else 17.53
    for s in (-1,1):
        a, b, c = d*14.77, d*15.38+x*s*.49, d*length
        offset = up*.010
        facet([a+offset,b+offset,c+offset], bronze if s==1 else slate,6)
        facet([b+offset,b+x*s*.084+offset,c+offset], gold,6)
        a,b,c = d*5.39, d*6.4+x*s*.42, d*(9.64 if i%2==0 else 7.79)
        facet([a+offset,b+offset,c+offset],bronze if s==1 else slate,6)
    p = d*15.72+up*.017
    facet([p-d*.53,p+x*.21,p+d*.53,p-x*.21],slate,6)
for r in [5.36,14.67,19.12,19.37,22.17]:
    ring(up*.011,east,north,r,.048,bronze,160,6)
batch("Marquetry")

print("Relics triangles",sum(len(o.data.loop_triangles) for o in bpy.context.scene.objects))
bpy.ops.export_scene.gltf(filepath=str(OUT), export_format='GLB', export_materials='NONE',
                          export_vertex_color='ACTIVE', export_texcoords=True,
                          export_yup=True, export_animations=False)
