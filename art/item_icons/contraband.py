"""Render the icons of green spice and white powder:
  blender -b --factory-startup -P art/item_icons/contraband.py -- OUT_DIR"""
import bpy, math, random, sys
from mathutils import Vector
out = sys.argv[sys.argv.index("--") + 1]

def paint(name, color, rough=.6, glow=0., noise=0., other=None, sheen=0.):
    m = bpy.data.materials.new(name); m.use_nodes = True
    n = m.node_tree.nodes; b = n["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Base Color"].default_value = (*color, 1)
    if sheen: b.inputs["Sheen Weight"].default_value = sheen
    if other:
        t = n.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = noise
        r = n.new("ShaderNodeValToRGB")
        r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = .38, .62
        r.color_ramp.elements[0].color = (*color, 1); r.color_ramp.elements[1].color = (*other, 1)
        m.node_tree.links.new(t.outputs["Fac"], r.inputs["Fac"])
        m.node_tree.links.new(r.outputs["Color"], b.inputs["Base Color"])
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1); b.inputs["Emission Strength"].default_value = glow
    return m

def mesh(name, verts, faces, m, smooth=True):
    d = bpy.data.meshes.new(name); d.from_pydata(verts, [], faces); d.materials.append(m)
    o = bpy.data.objects.new(name, d); bpy.context.scene.collection.objects.link(o)
    if smooth:
        for p in d.polygons: p.use_smooth = True
    return o

def lathe(name, rows, m, folds=0, depth=0., n=96):
    v, f = [], []
    for i, (r, z, w) in enumerate(rows):
        for j in range(n):
            a = math.tau * j / n
            k = r * (1 + depth * w * (math.sin(folds * a) + .4 * math.sin(folds * 1.7 * a + 1)))
            v.append((k * math.cos(a), k * math.sin(a), z + .05 * w * depth * 4 * math.sin(folds * .5 * a)))
            if i: f.append(((i-1)*n+j, (i-1)*n+(j+1)%n, i*n+(j+1)%n, i*n+j))
    return mesh(name, v, f, m)

def scene(kind):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    random.seed(4)
    sc = bpy.context.scene
    green = kind == "green_spice"
    cloth = paint("cloth", (.36, .13, .035) if green else (.16, .05, .33), .85, noise=5,
                  other=(.52, .22, .07) if green else (.27, .09, .5), sheen=.5)
    cord = paint("cord", (.95, .6, .12), .35)
    gold = paint("gold", (1, .62, .13), .22); gold.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 1
    # An open pouch: belly, tied neck, flaring lip that folds outwards.
    lathe("pouch", [(.02,0,0),(.62,.01,0),(.98,.13,.1),(1.16,.42,.2),(1.15,.76,.35),(.98,1.06,.6),(.84,1.2,1),
                    (.86,1.3,1),(1.02,1.42,1),(1.2,1.5,1),(1.25,1.47,1),(1.2,1.43,1),(.98,1.36,1),(.8,1.25,1)], cloth, 13, .035)
    for z in (1.17, 1.24):
        bpy.ops.mesh.primitive_torus_add(major_radius=.88, minor_radius=.042, location=(0,0,z), major_segments=64)
        bpy.context.object.data.materials.append(cord)
        for p in bpy.context.object.data.polygons: p.use_smooth = True
    for x, l in ((-.1,.42),(.12,.55)):
        c = bpy.data.curves.new("tail","CURVE"); c.dimensions = "3D"; c.bevel_depth = .035
        s = c.splines.new("BEZIER"); s.bezier_points.add(2)
        for p, q in zip(s.bezier_points, ((x*.5,-.9,1.2),(x*1.5,-1.12,1.2-l*.5),(x*2.4,-1.2,1.2-l))):
            p.co = q; p.handle_left_type = p.handle_right_type = "AUTO"
        o = bpy.data.objects.new("tail", c); sc.collection.objects.link(o); c.materials.append(cord)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=.075, location=(x*2.4,-1.2,1.2-l-.04)); bpy.context.object.data.materials.append(gold)
        for p in bpy.context.object.data.polygons: p.use_smooth = True
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.1, location=(0,-.95,1.2)); bpy.context.object.data.materials.append(gold)
    for p in bpy.context.object.data.polygons: p.use_smooth = True

    def heap(r):  # height of the pile at this distance
        return 1.3 + .78 * max(0, 1 - (r/1.0)**1.6)
    if green:
        base = paint("base", (.03,.2,.02), .9, noise=30, other=(.1,.42,.03))
        lathe("heap", [(1.0*(1-i/16)+.001, heap(1.0*(1-i/16)), 0) for i in range(17)], base)
        tones = [paint("l%d"%i, c, .55, .12) for i, c in enumerate([(.1,.5,.03),(.2,.72,.05),(.42,.9,.1),(.05,.33,.05),(.6,.95,.2)])]
        def flake(p, s, up=.5):
            m = random.choice(tones); w = random.uniform(.35,.6)
            v = [(-1,0,0),(-.35,w,.16),(.45,w*.8,.12),(1.1,0,-.05),(.45,-w*.8,.12),(-.35,-w,.16),(0,0,-.02)]
            o = mesh("flake", v, [(0,1,6),(1,2,6),(2,3,6),(3,4,6),(4,5,6),(5,0,6)], m, False)
            o.scale = (s,)*3; o.location = p
            o.rotation_euler = (random.uniform(-up,up), random.uniform(-up,up), random.uniform(0,6.3))
        for i in range(620):
            r = math.sqrt(random.random())*.98; a = random.uniform(0,math.tau)
            flake((r*math.cos(a), r*math.sin(a), heap(r)+random.uniform(-.01,.05)), random.uniform(.055,.115), 1.)
        for i in range(34):
            a = random.uniform(-2.7,-.4); r = random.uniform(1.18,1.75)
            flake((r*math.cos(a), r*math.sin(a), .04), random.uniform(.05,.09))
        for a, s, z in ((2.3,.5,2.05),(.75,.44,2.02),(1.5,.56,2.2)):  # leaves on top
            m = tones[2]
            v = [(0,0,0)]; f = []
            for i in range(1,9):
                t = i/8; w = .34*math.sin(math.pi*min(1,t*.95+.04))**.8
                h = .22*math.sin(t*2.4)
                v += [(t,-w,h+.09),(t,0,h),(t,w,h+.09)]
            f += [(0,1,2),(0,2,3)]
            for i in range(7):
                k = 1+i*3; f += [(k,k+3,k+4,k+1),(k+1,k+4,k+5,k+2)]
            o = mesh("leaf", v, f, m); o.scale = (s*1.7,)*3; o.location = (0,0,z-.2); o.rotation_euler = (0,-.55,a)
            o.modifiers.new("t","SOLIDIFY").thickness = .02
    else:
        white = paint("powder", (.6,.64,.78), .95, 0, 60, (.48,.53,.7))
        def pile(name, R, z0, H, at, n=80, k=40):
            v, f = [], []
            for i in range(k):
                r = R*(i/(k-1))
                for j in range(n):
                    a = math.tau*j/n
                    e = r*(1+.07*math.sin(3*a+1)+.04*math.sin(7*a))
                    h = H*max(0,1-(r/R)**1.45) + .035*H*math.sin(9*a+r*14)*math.sin(r/R*3.1) + random.uniform(-.008,.008)
                    v.append((at[0]+e*math.cos(a), at[1]+e*math.sin(a), z0+h))
                    if i: f.append(((i-1)*n+j, i*n+j, i*n+(j+1)%n, (i-1)*n+(j+1)%n))
            return mesh(name, v, f, white)
        pile("heap", 1.0, 1.32, .92, (0,0))
        pile("spill", .62, 0, .26, (.95,-1.05)); pile("spill2", .34, 0, .13, (-.85,-1.2))
        for i in range(110):
            a = random.uniform(-2.9,-.1); r = random.uniform(1.25,1.95)
            bpy.ops.mesh.primitive_ico_sphere_add(radius=random.uniform(.012,.035), location=(r*math.cos(a), r*math.sin(a), .02))
            bpy.context.object.data.materials.append(white)
        spark = paint("spark", (.55,.85,1), .3, 5)
        for x, y, z, s in ((-.42,-.6,1.98,.13),(.5,-.55,1.9,.1),(.05,-.4,2.4,.15),(1.12,-1.3,.33,.09)):  # four-pointed glints
            v = []
            for i in range(8):
                a = math.tau*i/8; r = s*(1.5 if i%2==0 else .28)
                v.append((r*math.cos(a), 0, r*math.sin(a)))
            o = mesh("spark", v, [tuple(range(8))], spark, False); o.location = (x,y,z); o.rotation_euler = (-.45,0,.2)

    def lamp(p, e, c, size):
        d = bpy.data.lights.new("l","AREA"); d.energy = e; d.color = c; d.size = size
        o = bpy.data.objects.new("l", d); sc.collection.objects.link(o); o.location = p
        o.rotation_euler = (Vector((0,0,1)) - Vector(p)).to_track_quat("-Z","Y").to_euler()
    lamp((-3,-4,5.5), 420, (1,.95,.86), 2); lamp((4,-2,2), 110, (.7,.8,1), 3); lamp((1,4.5,3.5), 520, (.6,.8,1) if not green else (.8,1,.6), 1.5)
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.45,.42,.55,1); w.node_tree.nodes["Background"].inputs[1].default_value = .45
    cam = bpy.data.cameras.new("c"); cam.type = "ORTHO"; cam.ortho_scale = 3.75
    o = bpy.data.objects.new("c", cam); sc.collection.objects.link(o); o.location = (0,-7,5.2)
    o.rotation_euler = (Vector((.05,-.15,1.03)) - o.location).to_track_quat("-Z","Y").to_euler(); sc.camera = o
    sc.render.engine = "CYCLES"; sc.cycles.samples = 96; sc.cycles.use_denoising = True
    sc.render.film_transparent = True; sc.render.resolution_x = sc.render.resolution_y = 512
    sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "Medium High Contrast"
    sc.render.image_settings.color_mode = "RGBA"; sc.render.filepath = f"{out}/{kind}.png"
    bpy.ops.render.render(write_still=True)

for kind in sys.argv[sys.argv.index("--") + 2:] or ("green_spice", "white_powder"): scene(kind)
