"""Builds the Black Dragon, final boss of the Black Dragon Lair.

Run headless from the project directory:
    blender -b --factory-startup --python tools/build_black_dragon.py

It builds the mesh, the armature, the eight boss actions (Idle, Walk, Fly,
Attack, Breath, Roar, Hit, Death), exports
assets/models/monsters/black_dragon.glb and saves art/black_dragon/BlackDragon.blend.

The builder follows tools/build_azure_dragon.py: one low-poly mesh with
generated textures, rigid/blended vertex groups, and every bone pointing +Z
so the pose helper can use one common local frame for every limb.
"""
import bpy, bmesh, json, math, sys
import numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians, degrees, acos, atan2, hypot

root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
out = root / "assets/models/monsters/black_dragon.glb"
blend_out = root / "art/black_dragon/BlackDragon.blend"
report = root / "art/black_dragon/build_report.json"
out.parent.mkdir(parents=True, exist_ok=True)
blend_out.parent.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Scene
# ---------------------------------------------------------------------------
if "--factory-startup" in sys.argv:
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for s in list(bpy.data.scenes):
        if s != bpy.context.scene:
            bpy.data.scenes.remove(s)

scene = bpy.data.scenes.new("Black Dragon")
bpy.context.window.scene = scene
scene.render.fps = 30
link = scene.collection.objects.link

# ---------------------------------------------------------------------------
# Obsidian scale texture. Staggered dark scales with a violet lip and shadowed
# interstices, in the same family as the Azure Dragon's cobalt scales.
# ---------------------------------------------------------------------------
n = 1024
rand = np.random.default_rng(77)
y, x = np.mgrid[0:n, 0:n] / n


def noise(res):
    g = rand.normal(size=(res, res))
    i, j = (x * res).astype(int), (y * res).astype(int)
    a, b = x * res - i, y * res - j
    return sum(g[(i + u) % res, (j + v) % res] * (a if u else 1 - a) * (b if v else 1 - b)
               for u in (0, 1) for v in (0, 1))


f = noise(6) * .50 + noise(17) * .25 + noise(51) * .13 + noise(126) * .12
u, w = x * 22, y * 26
q = (u + .5 * (w.astype(int) % 2)) % 1 - .5
d = (w - .85 * q * q) % 1
v = np.clip(.66 + .10 * f + .22 * d - .30 * np.exp(-d * 18) + .16 * np.exp((d - 1) * 22), .08, 1.0)
rgba = np.stack((.09 + .22 * v, .065 + .16 * v, .13 + .35 * v, np.ones_like(v)), axis=2)
tex = bpy.data.images.new('Obsidian scales', width=n, height=n, alpha=False)
tex.pixels.foreach_set(rgba.astype('f').ravel())
tex.colorspace_settings.name = 'sRGB'
tex.pack()

mats = []


def mat(name, h, metal=.12, rough=.44, glow=0, scales=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = next(node for node in m.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
    c = [(k / 255) ** 2.2 for k in bytes.fromhex(h)] + [1]
    m.diffuse_color = c
    for field, value in [('Base Color', c), ('Metallic', metal), ('Roughness', rough),
                         ('Emission Color', c), ('Emission Strength', glow)]:
        p.inputs[field].default_value = value
    if scales:
        t = m.node_tree.nodes.new('ShaderNodeTexImage')
        t.image = tex
        t.location = (-360, 260)
        m.node_tree.links.new(t.outputs[0], p.inputs['Base Color'])
    mats.append(m)
    return len(mats) - 1


obsidian = mat("Obsidian scales", "1c1830", .28, .44, scales=True)
deep = mat("Deep obsidian", "0b0913", .30, .50)
ridge = mat("Ridge plate", "211a35", .26, .44)
edge = mat("Violet edge", "382e5c", .26, .42)
silver = mat("Moonstone", "b7a6ee", .20, .28)
spiketip = mat("Spike tip", "443366", .15, .40, .02)
tip = mat("Spirit tip", "6d5b9f", .08, .35, .02)
belly = mat("Belly plate", "2c2642", .25, .50)
wingbone = mat("Wing bone", "17132a", .26, .46)
web = mat("Wing membrane", "31224d", .06, .52, .10)
eye = mat("Eye glow", "a678ff", .05, .22, 3.2)
pupil = mat("Pupil", "04030a", 0, .50)
maw = mat("Maw", "3a1742", .05, .45, .55)
tongue = mat("Tongue", "7c3368", .08, .40, .20)
teeth = mat("Teeth", "9f8bbf", .10, .30)

# ---------------------------------------------------------------------------
# Mesh helpers
# ---------------------------------------------------------------------------
verts = []
faces = []
ids = []
weights = {}
joints = {}
smooth = []
part = 'Body'


def joint(name, p, parent=None):
    global part
    part = name
    joints[name] = (V(p), parent)
    weights[name] = []


def vert(p, bone=None):
    k = len(verts)
    verts.append(V(p))
    b = bone or part
    if isinstance(b, str):
        weights[b].append((k, 1.))
    else:
        for j, wt in b.items():
            weights[j].append((k, wt))
    return k


def face(indices, m, soft=False):
    faces.append(indices)
    ids.append(m)
    smooth.append(soft)


def tube(points, radii, m, N=10, axis=(1, 0, 0), bones=None, soft=True):
    """Parallel-transport a ring section along a path. m may be a material or a
    per-ring material list."""
    p = list(map(V, points))
    a = V(axis)
    prev = None
    for i, c in enumerate(p):
        t = (p[min(i + 1, len(p) - 1)] - p[max(0, i - 1)]).normalized()
        if abs(a.dot(t)) > .995:
            a = t.orthogonal()
        a = (a - t * a.dot(t)).normalized()
        b = t.cross(a)
        r = radii[i]
        rx, ry = r if isinstance(r, tuple) else (r, r)
        row = [vert(c + a * rx * cos(j * tau / N) + b * ry * sin(j * tau / N),
                    bones[i] if bones else None) for j in range(N)]
        color = m[max(i - 1, 0)] if isinstance(m, list) else m
        if not i:
            face(row[::-1], color)
        else:
            for j in range(N):
                face([prev[j - 1], prev[j], row[j], row[j - 1]], color, soft)
        prev = row
    face(row, color)


def oval(p, r, m, rot=(0, 0, 0), N=10, soft=True):
    R = Euler(tuple(map(radians, rot))).to_matrix()
    angles = [pi * (i / 7 - .5) * .94 for i in range(8)]
    tube([V(p) + R @ V((0, 0, r[2] * sin(t))) for t in angles],
         [(r[0] * cos(t), r[1] * cos(t)) for t in angles], m, N, R @ V((1, 0, 0)), soft=soft)


def spike(a, b, c, r, m=silver, end=spiketip):
    tube([a, b, c], [r, r * .61, .006], [m, end], 8, soft=False)


def keel(a, b, c, w, m):
    # A raised blade-shaped plate with a sharp central ridge.
    tube([a, b, c], [(w * .56, w * .28), (w, w * .46), (.009, .009)], m, 4, soft=False)


def hook(a, b, c, d, r, m=ridge, end=tip, N=9):
    tube([a, b, c, d], [r, r * .82, r * .45, .008], [m, m, end], N, soft=False)


# ---------------------------------------------------------------------------
# Torso
# ---------------------------------------------------------------------------
joint('Body', (0, 0, 5.30))
part = 'Body'
oval((0, .30, 5.30), (2.30, 3.45, 2.30), obsidian, N=24)
oval((0, -1.55, 5.65), (2.35, 2.25, 2.45), obsidian, N=24)
oval((0, 1.65, 5.10), (2.15, 2.35, 2.15), obsidian, N=24)

# Segmented belly plates following the underside.
for i in range(9):
    yy = -2.65 + i * .66
    zz = 3.17 + .18 * math.exp(-((yy + 1.55) / 1.4) ** 2)
    oval((0, yy, zz), (1.46, .40, .36), belly, (0, 0, 0), N=16)

# A single row of chunky dorsal blades. Tallest over the shoulders, a second
# smaller crown over the hips, rather than an even stegosaurus comb.
for yy, hgt in [(-3.00, .80), (-2.35, 1.30), (-1.70, 1.12), (-1.05, .96), (-.40, .88),
                (.25, .84), (.90, .84), (1.55, .94), (2.20, 1.12), (2.85, 1.02), (3.40, .84)]:
    top = 7.65 + .55 * math.exp(-((yy + 1.55) / 1.4) ** 2)
    spike((0, yy, top - .40), (0, yy + .34, top + hgt * .56), (0, yy + .90, top + hgt),
          .47, ridge, edge)

# Flank plates: two rows of large overlapping scales on each side of the ribcage.
for s in (-1, 1):
    for i, yy in enumerate([-2.15, -1.45, -.75, -.05, .65, 1.30]):
        zz = 6.53 - .06 * i
        keel((s * 1.78, yy + .66, zz + .60), (s * 2.18, yy, zz + .02), (s * 2.22, yy - .66, zz - .58),
             .58, edge if i == 0 else ridge)
    for i, yy in enumerate([-2.15, -1.35, -.55, .25, 1.10]):
        zz = 4.90
        keel((s * 1.90, yy + .56, zz + .40), (s * 2.24, yy, zz - .05), (s * 2.18, yy - .56, zz - .40),
             .48, ridge)

# Shoulder and hip spikes over the limb roots.
for s in (-1, 1):
    for j in range(3):
        base = V((s * 1.72, -2.80 + j * .50, 7.30 - j * .13))
        spike(base, base + V((s * .38, .16, .28)), base + V((s * .90, .88, .06)), .37, ridge, edge)
    for j in range(2):
        base = V((s * 1.52, 1.88 + j * .58, 6.73 - j * .10))
        spike(base, base + V((s * .32, .10, .24)), base + V((s * .72, .74, .02)), .30, ridge, edge)

# ---------------------------------------------------------------------------
# Neck
# ---------------------------------------------------------------------------
joint('Neck', (0, -2.75, 6.55), 'Body')
joint('Head', (0, -6.40, 8.30), 'Neck')
npts = [(0, -2.45, 6.40), (0, -3.25, 7.15), (0, -4.10, 7.75),
        (0, -4.95, 8.15), (0, -5.75, 8.30), (0, -6.35, 8.30)]
nr = [1.90, 1.72, 1.48, 1.28, 1.12, 1.02]
nb = ['Body', {'Body': .45, 'Neck': .55}, 'Neck', 'Neck',
      {'Neck': .7, 'Head': .3}, {'Neck': .3, 'Head': .7}]
part = 'Neck'
tube(npts, nr, obsidian, 20, bones=nb)
for i in range(1, 6):
    p = V(npts[i])
    r = nr[i]
    base = p + V((0, .22, r * .68))
    spike(base, base + V((0, .38, .42)), base + V((0, .92, .86 - .08 * i)), .32 - .02 * i, ridge, edge)
for i in range(1, 5):
    p = V(npts[i])
    r = nr[i]
    oval(p + V((0, -r * .28, -r * .72)), (r * .62, r * .38, r * .28), belly, (-16, 0, 0), N=16)
for s in (-1, 1):
    for i in (1, 2, 3, 4):
        p = V(npts[i])
        r = nr[i]
        base = p + V((s * r * .80, 0, r * .20))
        spike(base, base + V((s * .30, -.10, .18)), base + V((s * .58, -.40, .52)),
              .22, ridge, edge)

# ---------------------------------------------------------------------------
# Head
# ---------------------------------------------------------------------------
part = 'Head'
oval((0, -6.95, 8.20), (1.17, 1.48, 1.04), obsidian, (8, 0, 0), N=22)
tube([(0, -7.60, 8.12), (0, -8.40, 7.98), (0, -9.15, 7.82), (0, -9.65, 7.75)],
     [(.94, .70), (.83, .56), (.66, .40), (.38, .23)], obsidian, 18)
oval((0, -9.55, 7.86), (.46, .34, .31), obsidian, N=14)

# Nose ridge and brow plates.
for j in range(4):
    yy = -6.88 - j * .60
    zz = 9.05 - .16 * j
    keel((0, yy, zz), (0, yy - .20, zz + .28), (0, yy - .78, zz + .05), .32, ridge if j else edge)
for s in (-1, 1):
    keel((s * .52, -7.90, 8.94), (s * .84, -7.58, 9.15), (s * 1.12, -6.82, 9.10), .38, edge)

# Eyes: dark socket, violet glow, vertical slit.
for s in (-1, 1):
    oval((s * .95, -7.68, 8.50), (.34, .42, .26), deep, (12, 0, -s * 38), N=14)
    oval((s * .99, -7.75, 8.50), (.24, .30, .12), eye, (15, 0, -s * 38), N=16)
    oval((s * 1.13, -7.63, 8.51), (.065, .085, .20), pupil, (15, 0, -s * 38), N=8)
for s in (-1, 1):
    oval((s * .26, -9.60, 8.08), (.085, .12, .06), pupil, (10, 0, 0), N=8)

# Horns: a long swept-back crown pair, a shorter cheek pair and a jaw barb.
for s in (-1, 1):
    hook((s * .60, -6.72, 8.88), (s * .82, -6.25, 9.30), (s * .97, -5.68, 9.66), (s * 1.08, -4.98, 10.05),
         .36, ridge, tip)
    hook((s * 1.02, -7.16, 8.70), (s * 1.28, -6.68, 9.02), (s * 1.50, -6.18, 9.22), (s * 1.66, -5.58, 9.30),
         .23, ridge, edge)
    hook((s * .98, -7.38, 7.95), (s * 1.28, -6.96, 8.02), (s * 1.54, -6.50, 8.00), (s * 1.72, -6.00, 7.92),
         .21, ridge, edge)
    hook((s * 1.05, -7.78, 7.82), (s * 1.33, -7.40, 7.74), (s * 1.53, -7.00, 7.60), (s * 1.63, -6.62, 7.42),
         .15, ridge, edge)
    # Brow ridges / eye plates.
    spike((s * .79, -8.02, 8.80), (s * 1.00, -7.76, 9.05), (s * 1.12, -7.36, 9.12), .25, ridge, edge)

# Nose horn.
spike((0, -9.05, 8.18), (0, -9.20, 8.52), (0, -9.28, 8.86), .17, ridge, tip)

# Mouth cavity, weighted to the upper head.
oval((0, -8.30, 7.60), (.64, 1.10, .36), maw, (4, 0, 0), N=18)

# Upper teeth and fangs.
for s in (-1, 1):
    for j, yy in enumerate([-9.28, -8.82, -8.36, -7.90]):
        xx = (.31 + .14 * j) * s
        base = V((xx, yy, 7.56 - .02 * j))
        spike(base, base + V((0, 0, -.27)), base + V((0, .01, -.54 if j < 2 else -.40)),
              .078, teeth, teeth)
    base = V((s * .38, -9.36, 7.58))
    spike(base, base + V((0, 0, -.36)), base + V((0, .05, -.72)), .11, teeth, teeth)

# ---------------------------------------------------------------------------
# Lower jaw
# ---------------------------------------------------------------------------
joint('Jaw', (0, -6.95, 7.66), 'Head')
part = 'Jaw'
tube([(0, -7.00, 7.28), (0, -7.85, 7.18), (0, -8.85, 7.08), (0, -9.55, 7.06)],
     [(.90, .46), (.80, .34), (.62, .24), (.36, .15)], obsidian, 16)
for i, yy in enumerate([-7.55, -8.35, -9.15]):
    oval((0, yy, 6.82 - .02 * i), (.66 - .10 * i, .50, .24), belly, N=14)
for s in (-1, 1):
    for j, yy in enumerate([-9.36, -8.88, -8.40, -7.92]):
        xx = (.31 + .14 * j) * s
        base = V((xx, yy, 7.28 + .02 * j))
        spike(base, base + V((0, 0, .24)), base + V((0, .02, .50 if j < 2 else .38)),
              .075, teeth, teeth)
    # Keep the lower fang's base cap 2 cm above the first tooth's cap.  Both
    # were at z=7.28 and their flat caps overlapped (QA: 18 coplanar Teeth pairs).
    base = V((s * .36, -9.44, 7.30))
    spike(base, base + V((0, 0, .32)), base + V((0, .04, .68)), .10, teeth, teeth)

part = 'Jaw'
oval((0, -8.42, 7.16), (.34, .96, .11), tongue, (8, 0, 0), N=14)

# Breath emitter anchor.
joint('Breath', (0, -9.75, 7.70), 'Head')

# ---------------------------------------------------------------------------
# Tail
# ---------------------------------------------------------------------------
tail_path = [(0, 3.20, 5.35), (.05, 4.25, 4.95), (.15, 5.35, 4.48), (.30, 6.50, 3.96),
             (.45, 7.65, 3.38), (.55, 8.80, 2.85), (.60, 9.90, 2.38), (.55, 10.95, 1.95),
             (.42, 11.95, 1.60), (.22, 12.90, 1.32), (-.05, 13.75, 1.14), (-.30, 14.50, 1.05),
             (-.50, 15.15, 1.08)]
tail_r = [1.55, 1.35, 1.18, 1.00, .86, .72, .60, .48, .38, .28, .19, .10, .035]
TAIL_BONES = []
for i in range(len(tail_path) - 1):
    bone = 'Tail%d' % i
    joint(bone, tail_path[i], TAIL_BONES[-1] if TAIL_BONES else 'Body')
    TAIL_BONES.append(bone)
    p = V(tail_path[i])
    r = tail_r[i]
    hgt = max(.20, .95 * (1 - .06 * i))
    spike(p + V((0, 0, r * .65)), p + V((0, .30, r + hgt * .48)), p + V((0, .82, r + hgt)),
          .30 * (1 - .045 * i), ridge, edge)
tb = ['Body'] + [{TAIL_BONES[i - 1]: .5, TAIL_BONES[i]: .5} for i in range(1, len(TAIL_BONES))] + [TAIL_BONES[-1]]
part = 'Body'
tube(tail_path, tail_r, obsidian, 16, bones=tb)
part = TAIL_BONES[-1]
# Lift the central tail blade 6 cm off the tube centreline.  The old blade and
# the tapering tail tube crossed at a shallow angle and one triangle pair was
# exactly coplanar (QA: 1 Obsidian scales <-> Violet edge pair).  The lift
# breaks that coincidence and reads as a slightly raised dorsal blade.
main_lift = .06
hook((tail_path[-3][0], tail_path[-3][1], tail_path[-3][2] + main_lift),
     (tail_path[-2][0], tail_path[-2][1], tail_path[-2][2] + main_lift),
     (tail_path[-1][0], tail_path[-1][1], tail_path[-1][2] + main_lift),
     (tail_path[-1][0] - .10, tail_path[-1][1] + .55, tail_path[-1][2] + .05 + main_lift),
     .16, edge, tip)
for s in (-1, 1):
    # Offset each barb root toward its own side.  Both barbs used to share the
    # exact same first segment and radius, so their tube surfaces were
    # coincident (QA: 32 coplanar Violet edge triangle pairs).  A 6 cm lateral
    # offset removes the duplicate surface; the roots remain buried in the tail.
    dx = s * .06
    hook((tail_path[-3][0] + dx, tail_path[-3][1], tail_path[-3][2]),
         (tail_path[-2][0] + dx, tail_path[-2][1] + .10, tail_path[-2][2] + .1),
         (tail_path[-1][0] + s * .25, tail_path[-1][1] + .25, tail_path[-1][2] + .32),
         (tail_path[-1][0] + s * .5, tail_path[-1][1] + .72, tail_path[-1][2] + .48), .12, edge, tip)

# Lateral tail spikes along the first half.
part = 'Body'
for i in range(2, 8):
    bone = TAIL_BONES[i - 1]
    part = bone
    p = V(tail_path[i])
    r = tail_r[i]
    for s in (-1, 1):
        base = p + V((s * r * .75, 0, r * .20))
        spike(base, base + V((s * .20, .18, .18)), base + V((s * .40, .58, .46)), .17 * (1 - .05 * i), ridge, edge)

# ---------------------------------------------------------------------------
# Legs
# ---------------------------------------------------------------------------
BODY_PIVOT = V((0, 0, 5.30))
LEG_GEO = {}


def build_leg(s, front):
    label = ('Front' if front else 'Hind') + ('.L' if s > 0 else '.R')
    if front:
        A, B, C = (2.15, -2.20, 5.60), (2.25, -1.60, 2.70), (2.35, -2.50, 0.90)
    else:
        A, B, C = (2.00, 2.20, 5.40), (2.35, 1.50, 2.70), (2.45, 2.40, 0.90)
    a = V((A[0] * s, A[1], A[2]))
    b = V((B[0] * s, B[1], B[2]))
    c = V((C[0] * s, C[1], C[2]))
    LEG_GEO[label] = (a, b, c, front)

    joint('Upper' + label, a, 'Body')
    part = 'Upper' + label
    oval(a, (.98, 1.06, 1.18), obsidian, (10, 0, 0), N=18)
    tube([a, a.lerp(b, .5), b], [.88, .84, .62], obsidian, 16)
    for j in range(3):
        p = a + V((s * .66, .18, .38 - j * .62))
        keel(p + V((0, -.80, .02)), p + V((s * .30, -.10, .04)), p + V((s * .36, .96, .20)),
             .46, edge if j == 0 else ridge)

    joint('Lower' + label, b, 'Upper' + label)
    part = 'Lower' + label
    oval(b, (.60, .66, .68), ridge, N=14)
    tube([b, b.lerp(c, .5), c], [.60, .64, .44], obsidian, 14)
    spike(b + V((s * .14, 0, .05)), b + V((s * .40, .24, .46)), b + V((s * .58, .54, .94)), .26, ridge, edge)

    joint('Foot' + label, c, 'Lower' + label)
    part = 'Foot' + label
    fc = c + V((0, -.25, -.28))
    oval(fc, (.86, 1.06, .52), obsidian, N=16)
    oval(fc + V((0, .34, .16)), (.66, .66, .44), ridge, N=12)
    for j in (-1, 0, 1):
        p = fc + V((j * .50, -.72, .02))
        oval(p, (.33, .50, .31), ridge, N=10)
        spike(p + V((0, -.10, .06)), p + V((j * .04, -.34, -.04)), p + V((j * .08, -.66, -.54)),
              .19, edge, tip)
    spike(fc + V((0, .55, 0)), fc + V((0, .90, -.05)), fc + V((0, 1.25, -.35)), .22, edge, tip)


for s in (-1, 1):
    for front in (True, False):
        build_leg(s, front)

# ---------------------------------------------------------------------------
# Wings
# ---------------------------------------------------------------------------
for s, suffix in [(-1, '.R'), (1, '.L')]:
    joint('Wing' + suffix, (1.55 * s, -2.05, 7.10), 'Body')
    part = 'Wing' + suffix
    sh = V((1.55 * s, -2.05, 7.10))
    elbow = V((3.35 * s, -1.65, 8.35))
    wrist = V((4.85 * s, -.65, 8.55))
    oval(sh, (.60, .60, .66), ridge, N=12)
    oval(elbow, (.33, .33, .35), ridge, N=10)
    oval(wrist, (.26, .26, .28), ridge, N=10)
    tube([sh + V((s * .2, 0, .3)), elbow, wrist], [.44, .34, .27], wingbone, 12)
    spike(elbow, elbow + V((s * .20, .15, .45)), elbow + V((s * .25, .35, .85)), .22, ridge, edge)
    spike(wrist, wrist + V((s * .28, -.05, .45)), wrist + V((s * .36, .10, .78)), .18, ridge, edge)
    fingers = [
        [(6.20, 2.00, 9.40), (9.60, 3.20, 10.00)],
        [(6.80, 3.30, 8.20), (10.00, 5.20, 7.90)],
        [(6.20, 4.10, 6.90), (8.80, 6.10, 5.60)],
        [(4.80, 3.90, 6.00), (6.70, 5.60, 4.60)],
    ]
    paths = []
    for j, (mid, end) in enumerate(fingers):
        q = V((mid[0] * s, *mid[1:]))
        e = V((end[0] * s, *end[1:]))
        points = [wrist * (1 - u) ** 2 + q * (2 * u * (1 - u)) + e * (u * u) for u in np.linspace(0, 1, 10)]
        paths.append(points)
        tube(points, np.linspace(.17 if not j else .11, .018, 10), edge if j == 0 else ridge, 8)
        spike(points[-2], points[-1], points[-1] + V((s * -.05, .42, -.10)), .10, ridge, tip)
    for j in range(3):
        prev = None
        for k in range(1, 10):
            row = []
            for h in range(8):
                t = h / 7
                p = paths[j][k].lerp(paths[j + 1][k], t)
                p += V((s * .07, -.25 * (k / 9) ** 5, .33 * (k / 9) ** 5)) * sin(pi * t)
                row.append(vert(p))
                if prev and h:
                    face([prev[h - 1], prev[h], row[h], row[h - 1]], web)
            if not prev:
                apex = vert(wrist)
                for h in range(1, 8):
                    face([apex, row[h - 1], row[h]], web)
            prev = row

# ---------------------------------------------------------------------------
# Mesh, weights, armature
# ---------------------------------------------------------------------------
mesh = bpy.data.meshes.new("Black Dragon Mesh")
mesh.from_pydata([tuple(p) for p in verts], [], faces)
obj = bpy.data.objects.new("Black Dragon", mesh)
link(obj)
# Keep only material slots that the mesh actually uses.  The earlier lavender
# horn/claw palette was retired, leaving Moonstone and Spike tip as empty slots.
used_mats = sorted(set(ids))
mat_remap = {old: new for new, old in enumerate(used_mats)}
for old in used_mats:
    mesh.materials.append(mats[old])
for p, i, soft in zip(mesh.polygons, ids, smooth):
    p.material_index = mat_remap[i]
    p.use_smooth = soft
for name, indices in weights.items():
    group = obj.vertex_groups.new(name=name)
    for index, wt in indices:
        group.add([index], wt, 'REPLACE')
bm = bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.to_mesh(mesh)
bm.free()
mesh.update()
uv = mesh.uv_layers.new()
for p in mesh.polygons:
    idx = max(range(3), key=lambda j: abs(p.normal[j]))
    for i in p.loop_indices:
        point = mesh.vertices[mesh.loops[i].vertex_index].co
        uv.data[i].uv = (point[(idx + 1) % 3] * .22, point[(idx + 2) % 3] * .22)

arm = bpy.data.armatures.new("Black Dragon")
rig = bpy.data.objects.new("Black Dragon Rig", arm)
link(rig)
obj.parent = rig
obj.modifiers.new("Black Dragon", 'ARMATURE').object = rig
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
for name, (p, parent) in joints.items():
    b = arm.edit_bones.new(name)
    b.head = p
    b.tail = p + V((0, 0, .5))
    if parent:
        b.parent = arm.edit_bones[parent]
bpy.ops.object.mode_set(mode='OBJECT')
rig.animation_data_create()

# ---------------------------------------------------------------------------
# Poses
# ---------------------------------------------------------------------------
FRAME = 0
CLIP_NAME = ''
REACH = {}


def pose(name, pitch=0, yaw=0, bank=0, up=0, forward=0, frame=None):
    b = rig.pose.bones[name]
    b.rotation_mode = 'XYZ'
    b.rotation_euler = (radians(pitch), radians(yaw), radians(-bank))
    b.location = (0, up, forward)
    f = FRAME if frame is None else frame
    for field in ['rotation_euler', 'location']:
        b.keyframe_insert(field, frame=f)


def solve(dy, dz, side, l1, l2):
    dist = max(.001, hypot(dy, dz))
    cs = lambda v: math.acos(max(-1, min(1, v)))
    return (atan2(dy, -dz) + side * cs((dist ** 2 + l1 * l1 - l2 * l2) / (2 * dist * l1)),
            -side * cs((dist ** 2 - l1 * l1 - l2 * l2) / (2 * l1 * l2)))


def leg_pose(label, sweep, lift, bp, up, forward, foot_bias=0.0, frame=None):
    a, b, c, front = LEG_GEO[label]
    l1 = (a - b).length
    l2 = (b - c).length
    side = 1.0 if front else -1.0
    rest = solve(c.y - a.y, c.z - a.z, side, l1, l2)
    rel = a - BODY_PIVOT
    bp_r = radians(bp)
    ay = rel.y * cos(bp_r) - rel.z * sin(bp_r)
    az = rel.y * sin(bp_r) + rel.z * cos(bp_r)
    dy = (c.y + sweep) - (BODY_PIVOT.y + ay - forward)
    dz = (c.z + lift) - (BODY_PIVOT.z + az + up)
    if CLIP_NAME and hypot(dy, dz) > l1 + l2:
        REACH[CLIP_NAME] = max(REACH.get(CLIP_NAME, 0.0), hypot(dy, dz) - (l1 + l2))
    bent = solve(dy, dz, side, l1, l2)
    u = degrees(bent[0] - rest[0]) - bp
    v = degrees(bent[1] - rest[1])
    pose('Upper' + label, pitch=u, frame=frame)
    pose('Lower' + label, pitch=v, frame=frame)
    pose('Foot' + label, pitch=-(bp + u + v) + lift * 10 + foot_bias, frame=frame)


def tr(t, samples):
    if t <= samples[0][0]:
        return samples[0][1]
    for i in range(len(samples) - 1):
        ta, va = samples[i]
        tb, vb = samples[i + 1]
        if t <= tb + 1e-9:
            u = 1.0 if tb <= ta else (t - ta) / (tb - ta)
            u = u * u * (3 - 2 * u)
            return va + (vb - va) * u
    return samples[-1][1]


def neutral_legs(bp, up, forward, sweeps=None, lifts=None, biases=None, frame=None):
    for label in LEG_GEO:
        sw = sweeps.get(label, 0.0) if sweeps else 0.0
        lf = lifts.get(label, 0.0) if lifts else 0.0
        fb = biases.get(label, 0.0) if biases else 0.0
        leg_pose(label, sw, lf, bp, up, forward, fb, frame)


# ---------------------------------------------------------------------------
# Clips
# ---------------------------------------------------------------------------
def idle(t, w, frame):
    up = .10 * sin(w)
    fwd = .03 * sin(w + .8)
    bp = .9 * sin(w + .2)
    pose('Body', pitch=bp, up=up, forward=fwd)
    pose('Neck', pitch=.5 - 1.5 * sin(w + .6), yaw=3.0 * sin(w - .2))
    pose('Head', pitch=-.5 + 1.2 * sin(w + .9), yaw=4.0 * sin(w + .15), bank=.8 * sin(2 * w))
    pose('Jaw', pitch=3.0 + 1.6 * sin(2 * w + .4))
    pose('Breath')
    for j, bone in enumerate(TAIL_BONES):
        pose(bone, pitch=-.9 * sin(w - .3 * j), yaw=(1.8 + .22 * j) * sin(w - .45 * j))
    for s, suffix in [(-1, '.R'), (1, '.L')]:
        pose('Wing' + suffix, pitch=1.0 * sin(w + .3), yaw=-s * 2.2 * sin(w + .2),
             bank=s * (3.5 + 1.6 * sin(w + .7)))
    neutral_legs(bp, up, fwd, frame=frame)


def walk(t, w, frame):
    up = .10 * cos(2 * w)
    fwd = .12 * sin(2 * w)
    bp = 1.0 * sin(2 * w + .4)
    pose('Body', pitch=bp, up=up, forward=fwd)
    pose('Neck', pitch=-1.0 + 2.5 * sin(2 * w + .3), yaw=1.5 * sin(w))
    pose('Head', pitch=1.8 * sin(2 * w + .7), yaw=2.5 * sin(w + .2), bank=.8 * sin(2 * w))
    pose('Jaw', pitch=2.5 + 1.2 * sin(2 * w))
    pose('Breath')
    for j, bone in enumerate(TAIL_BONES):
        pose(bone, pitch=-1.1 * sin(2 * w - .25 * j), yaw=(2.8 + .18 * j) * sin(w - .42 * j))
    for s, suffix in [(-1, '.R'), (1, '.L')]:
        pose('Wing' + suffix, pitch=.6 * sin(2 * w), yaw=-s * 2.4 * sin(w),
             bank=s * (3.5 + 2.0 * sin(2 * w + .8)))
    phases = {'Front.L': 0.0, 'Hind.R': pi / 2, 'Front.R': pi, 'Hind.L': 3 * pi / 2}
    sweeps, lifts = {}, {}
    for label in LEG_GEO:
        ph = phases[label] + w
        sweeps[label] = 1.2 * sin(ph)
        lifts[label] = .82 * max(0.0, -cos(ph)) ** 2
    neutral_legs(bp, up, fwd, sweeps, lifts, frame=frame)


def fly(t, w, frame):
    hover = 2.80 + .30 * sin(w - .7)
    up = hover
    fwd = 0.0
    bp = -1.5 * sin(w - .6)
    pose('Body', pitch=bp, up=up, forward=fwd)
    pose('Neck', pitch=-8.0 + 1.5 * sin(w), yaw=1.0 * sin(w))
    pose('Head', pitch=-4.0 + 1.0 * sin(w + .3), yaw=1.5 * sin(w + .5))
    pose('Jaw', pitch=4.0 + 2.0 * sin(2 * w))
    pose('Breath')
    for j, bone in enumerate(TAIL_BONES):
        pose(bone, pitch=-1.5 * sin(w - .2 * j), yaw=(3.0 + .25 * j) * sin(w - .35 * j))
    for s, suffix in [(-1, '.R'), (1, '.L')]:
        pose('Wing' + suffix, pitch=3.0 * sin(w), yaw=-s * 10.0 * sin(w + .4),
             bank=-s * (24.0 + 30.0 * sin(w)))
    sweeps, lifts = {}, {}
    for label in LEG_GEO:
        if label.startswith('Front'):
            sweeps[label] = 1.45
            lifts[label] = hover + 2.15
        else:
            sweeps[label] = 1.35
            lifts[label] = hover + 2.45
    neutral_legs(bp, up, fwd, sweeps, lifts, biases={k: 10.0 - hover * 10 for k in LEG_GEO}, frame=frame)


def attack(t, w, frame):
    rear = tr(t, [(0, 0), (.16, 1), (.30, .85), (.42, 0), (1, 0)])
    lunge = tr(t, [(0, 0), (.26, 0), (.42, 1), (.55, .92), (.74, 0), (1, 0)])
    swipe = tr(t, [(0, 0), (.24, 0), (.36, 1), (.52, .7), (.70, 0), (1, 0)])
    up = .32 * rear - .15 * lunge
    fwd = 1.2 * lunge
    bp = -6 * rear + 7 * lunge
    pose('Body', pitch=bp, bank=-2.5 * swipe, up=up, forward=fwd)
    pose('Neck', pitch=-1.5 - 34 * rear + 22 * lunge, yaw=-2.0 * swipe)
    pose('Head', pitch=-22 * rear + 18 * lunge - 1.0, yaw=-3 * swipe, bank=4 * swipe)
    pose('Jaw', pitch=tr(t, [(0, 3), (.14, 28), (.28, 34), (.38, 12), (.46, 1), (.60, 3), (1, 3)]))
    pose('Breath')
    for j, bone in enumerate(TAIL_BONES):
        pose(bone, pitch=-2 * rear + 2 * lunge + 1.5 * lunge * sin(t * tau * 2 - .3 * j),
             yaw=(4 * rear + 3 * lunge) * sin(t * tau * 2 - .35 * j))
    for s, suffix in [(-1, '.R'), (1, '.L')]:
        pose('Wing' + suffix, pitch=2 * rear, yaw=-s * (-6 * rear + 10 * lunge),
             bank=-s * (10 * rear + 12 * lunge))
    sweeps = {'Front.R': -1.0 * swipe - .2 * rear, 'Front.L': -.2 * rear}
    lifts = {'Front.R': 1.8 * swipe + .7 * rear, 'Front.L': .7 * rear}
    neutral_legs(bp, up, fwd, sweeps, lifts, frame=frame)


def breath(t, w, frame):
    inh = tr(t, [(0, 0), (.08, .15), (.26, 1), (.38, 1), (.50, 0), (1, 0)])
    exh = tr(t, [(0, 0), (.30, 0), (.42, 1), (.74, 1), (.90, 0), (1, 0)])
    shake = sin(t * tau * 8) * exh
    up = .14 * inh - .12 * exh
    fwd = -.14 * inh + .32 * exh
    bp = -2.5 * inh + 4 * exh
    pose('Body', pitch=bp, up=up, forward=fwd)
    pose('Neck', pitch=-1.5 - 22 * inh + 20 * exh + 1.2 * shake, yaw=1.0 * shake)
    pose('Head', pitch=-16 * inh + 16 * exh + 1.8 * shake, yaw=1.5 * shake)
    pose('Jaw', pitch=4 + 12 * inh + 34 * exh)
    pose('Breath')
    for j, bone in enumerate(TAIL_BONES):
        pose(bone, pitch=-2 * inh + 2 * exh, yaw=(4 * inh + 3 * exh) * sin(t * tau * 2 - .3 * j))
    for s, suffix in [(-1, '.R'), (1, '.L')]:
        pose('Wing' + suffix, pitch=2 * inh + 2 * exh, yaw=-s * (6 * inh - 5 * exh),
             bank=-s * (9 * inh + 22 * exh))
    neutral_legs(bp, up, fwd, frame=frame)


def roar(t, w, frame):
    rise = tr(t, [(0, 0), (.16, .9), (.28, 1), (.72, 1), (.90, 0), (1, 0)])
    shake = sin(t * tau * 9) * tr(t, [(0, 0), (.14, 0), (.22, 1), (.72, 1), (.86, 0), (1, 0)])
    up = .10 * rise
    fwd = -.08 * rise
    bp = -3.5 * rise
    pose('Body', pitch=bp, up=up, forward=fwd)
    pose('Neck', pitch=-2 - 38 * rise + 1.2 * shake, yaw=1.0 * shake)
    pose('Head', pitch=-30 * rise + 2.0 * shake, yaw=1.5 * shake, bank=.8 * shake)
    pose('Jaw', pitch=4 + 40 * rise)
    pose('Breath')
    for j, bone in enumerate(TAIL_BONES):
        pose(bone, pitch=-3 * rise, yaw=3 * rise * sin(t * tau * 2 - .3 * j) + 1.0 * shake)
    for s, suffix in [(-1, '.R'), (1, '.L')]:
        pose('Wing' + suffix, pitch=3 * rise, yaw=-s * (-8 * rise),
             bank=-s * (30 * rise + 3 * shake))
    neutral_legs(bp, up, fwd, frame=frame)


def hit(t, w, frame):
    rec = tr(t, [(0, 0), (.14, 1), (.42, .62), (1, 0)])
    up = .06 * rec
    fwd = -.35 * rec
    bp = -2.5 * rec
    pose('Body', pitch=bp, bank=3.5 * rec, up=up, forward=fwd)
    pose('Neck', pitch=-9 * rec, yaw=-7 * rec)
    pose('Head', pitch=-12 * rec, yaw=-10 * rec, bank=4 * rec)
    pose('Jaw', pitch=4 + 12 * rec)
    pose('Breath')
    for j, bone in enumerate(TAIL_BONES):
        pose(bone, pitch=-2 * rec, yaw=4 * rec * sin(t * tau * 2 - .3 * j))
    for s, suffix in [(-1, '.R'), (1, '.L')]:
        pose('Wing' + suffix, pitch=2 * rec, yaw=-s * 5 * rec, bank=-s * 8 * rec)
    neutral_legs(bp, up, fwd, frame=frame)


def death(t, w, frame):
    stag = tr(t, [(0, 0), (.10, 1), (.22, .9), (.32, 0), (1, 0)])
    fall = tr(t, [(0, 0), (.22, 0), (.50, .75), (.68, 1), (1, 1)])
    up = .25 * stag - 2.35 * fall
    fwd = -.45 * stag + .30 * fall
    bp = -7 * stag + 15 * fall
    pose('Body', pitch=bp, bank=6 * fall, up=up, forward=fwd)
    pose('Neck', pitch=-30 * stag + 55 * fall, yaw=6 * fall)
    pose('Head', pitch=-20 * stag + 38 * fall, yaw=14 * fall, bank=10 * fall)
    pose('Jaw', pitch=4 + 30 * stag + 12 * fall)
    pose('Breath')
    for j, bone in enumerate(TAIL_BONES):
        pose(bone, pitch=2.5 * fall, yaw=2.0 * fall * sin(.5 * j))
    for s, suffix in [(-1, '.R'), (1, '.L')]:
        pose('Wing' + suffix, pitch=-2 * fall, yaw=-s * 12 * fall,
             bank=-s * (28 * stag - 38 * fall))
    sweeps = {'Front.L': -.8 * fall - .3 * stag, 'Front.R': -.8 * fall - .3 * stag,
              'Hind.L': .6 * fall, 'Hind.R': .6 * fall}
    lifts = {'Front.L': .6 * stag, 'Front.R': .6 * stag}
    neutral_legs(bp, up, fwd, sweeps, lifts, frame=frame)


CLIPS = [('Idle', 120, idle), ('Walk', 60, walk), ('Fly', 48, fly), ('Attack', 60, attack),
         ('Breath', 90, breath), ('Roar', 75, roar), ('Hit', 18, hit), ('Death', 120, death)]

# ---------------------------------------------------------------------------
# Actions
# ---------------------------------------------------------------------------
actions = {}
for name, length, fn in CLIPS:
    CLIP_NAME = name
    for pb in rig.pose.bones:
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    act = bpy.data.actions.new(name)
    rig.animation_data.action = act
    for frame in range(length + 1):
        FRAME = frame
        t = frame / float(length)
        fn(t, t * tau, frame)
    track = rig.animation_data.nla_tracks.new()
    track.name = name
    track.strips.new(name, 0, act)
    track.mute = name != 'Idle'
    act.use_fake_user = True
    actions[name] = act
    rig.animation_data.action = None
    print("@@CLIP %s frames=0..%d" % (name, length))

scene.frame_start = 0
scene.frame_end = 120
scene.frame_set(0)
rig.animation_data.action = None

# ---------------------------------------------------------------------------
# Export & report
# ---------------------------------------------------------------------------
bpy.ops.export_scene.gltf(filepath=str(out), export_format='GLB', use_active_scene=True,
                          export_animation_mode='NLA_TRACKS', export_anim_single_armature=False,
                          export_force_sampling=True, export_frame_range=False,
                          export_optimize_animation_size=True)

tris = sum(len(f) - 2 for f in faces)
lo = [min(v[i] for v in verts) for i in range(3)]
hi = [max(v[i] for v in verts) for i in range(3)]
report_data = {
    'mesh': mesh.name, 'armature': rig.name, 'vertices': len(verts), 'triangles': tris,
    'materials': len(used_mats), 'bones': len(joints), 'clips': {name: length for name, length, _ in CLIPS},
    'bbox_min': [round(v, 2) for v in lo], 'bbox_max': [round(v, 2) for v in hi],
    'height_m': round(hi[2] - lo[2], 2), 'length_y_m': round(hi[1] - lo[1], 2),
    'reach_overrun_m': {k: round(v, 3) for k, v in REACH.items()},
    'glb_bytes': out.stat().st_size,
}
bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
report.write_text(json.dumps(report_data, indent=2))
print("@@RESULT " + json.dumps(report_data))
