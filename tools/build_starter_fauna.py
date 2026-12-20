"""Blender 5.3 -b --factory-startup -P tools/build_starter_fauna.py -- mole|duck|bee|lamb|pig|deer|peacock|wolf|bear|mama_bear|bear_cub|papa_elephant|mama_elephant|elephant_calf

Starter-zone fauna. "mole" is the meadow mole: a small, friendly burrower with
oversized digging paws. "duck" is the meadow duck: a small, round duckling with
a flat orange bill and webbed feet. "bee" is the meadow bee: a round bumblebee
with pale wings and a visible stinger. "lamb" is the meadow lamb: a fluffy,
floppy-eared lamb with dark hooves. "pig" is the meadow piglet: a round pink
pig with a flat snout, cloven hooves and a curly tail. "deer" is the meadow
deer: a leggy young buck with short antlers, fawn spots, long ears and a white
tail. "peacock" is the meadow peacock: a proud blue-and-green bird with a
fanned, eye-spotted train, a small crest and a quick pecking attack. "wolf" is
the meadow wolf: a young, friendly slate-gray wolf with tall dark ears, a cream
muzzle and chest ruff, big paws and a bushy dark-tipped tail. "bear" is the
Meadow Bear: a chocolate-brown adult with round ears, a cream chin and broad
paws. "mama_bear" is the Meadow Mama Bear: the largest of the family, in a
warm cinnamon coat. "bear_cub" is the Meadow Bear Cub: a compact honey-brown
cub meant to be instanced for a litter. "papa_elephant" is the Meadow Papa
Elephant: the large African-bush bull with long ivory tusks, fan ears and a
four-segment trunk. "mama_elephant" is the Meadow Mama Elephant: a slightly
smaller cow with shorter tusks, smaller ears and a shorter trunk.
"elephant_calf" is the Meadow Baby Elephant: a compact calf with relatively
oversized ears, a short trunk and small milk tusks. The three elephants share
a 22-bone rig and three packed hide maps. All fourteen export Idle, Walk, Run,
Attack, Hit and Death under the names the existing PopulationActor pipeline
already looks for, so they can be dropped into the starter zone later without
a rig conversion.
"""
import bpy
import sys
from math import sin, cos, pi, radians, tau, sqrt
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fauna_rig as rig
from fauna_rig import joint, tube, V

PALETTES = {
    "mole": ("6b503b", "98775a", "c7a67d", "d1938b"),
    "duck": ("946232", "cfa94f", "df7f2d", "e7a08c"),
    "bee": ("4a2f1e", "e4ac36", "f4cf67", "eaa68f"),
    "lamb": ("4b3a2b", "c9a87a", "e6d6b8", "e6a79a"),
    "pig": ("3c2b26", "e6a0a2", "f4cec5", "d97b8a"),
    "deer": ("3b2a20", "b98558", "f0dfc4", "d89b8c"),
    "peacock": ("1a3a45", "1f5d86", "f1e8d3", "2f8f72"),
    "wolf": ("30373c", "636c71", "f1e3c7", "d79a8e"),
    "bear": ("34241a", "7d4e2c", "e6c292", "d89a8e"),
    "mama_bear": ("3b2417", "a5683b", "ebc99b", "e3a09b"),
    "bear_cub": ("4a3021", "b87f4a", "efd2aa", "e5aba3"),
    "papa_elephant": ("211f1b", "596778", "aa9176", "86666c"),
    "mama_elephant": ("26221e", "827685", "bd9679", "b57277"),
    "elephant_calf": ("302c26", "8999ac", "d2b996", "dd9594"),
}

# Trim the generic eight-clip fauna skeleton down to the six roles the game's
# current creature pipeline knows. Distances are frames at 30 fps.
CLIP_LENGTHS = {
    "Idle": 108,
    "Walk": 36,
    "Run": 24,
    "Attack": 30,
    "Hit": 15,
    "Death": 50,
}

# The elephants are heavy. Their clips use the same six role names but run
# slower than the smaller fauna: a longer four-beat walk, a rolling run and a
# deliberate collapse. At 30 fps these are 4.8 s, 1.6 s, 1.07 s, 1.33 s, 0.6 s
# and 2.4 s.
ELEPHANT_CLIP_LENGTHS = {
    "Idle": 144,
    "Walk": 48,
    "Run": 32,
    "Attack": 40,
    "Hit": 18,
    "Death": 72,
}

ELEPHANT_CLIP_KEYS = ("papa_elephant", "mama_elephant", "elephant_calf")

MOLE_BONES = [
    "Root", "Body", "Head", "Snout", "Jaw", "EarL", "EarR",
    "LegFL", "LegFR", "LegBL", "LegBR",
    "PawFL", "PawFR", "PawBL", "PawBR", "Tail1", "Tail2",
]

DUCK_BONES = [
    "Root", "Body", "Neck", "Head", "Bill", "Jaw", "WingL", "WingR",
    "LegL", "LegR", "FootL", "FootR", "Tail1", "Tail2",
]

BEE_BONES = [
    "Root", "Body", "Head", "AntennaL", "AntennaR", "Abdomen", "Stinger",
    "WingL", "WingR", "HindL", "HindR",
    "LegFL", "LegFR", "LegML", "LegMR", "LegBL", "LegBR",
]

LAMB_BONES = [
    "Root", "Body", "Neck", "Head", "EarL", "EarR", "Tail1", "Tail2",
    "LegFL", "LegFR", "LegBL", "LegBR",
    "HoofFL", "HoofFR", "HoofBL", "HoofBR",
]

PIG_BONES = [
    "Root", "Body", "Neck", "Head", "Snout", "EarL", "EarR", "Tail1", "Tail2",
    "LegFL", "LegFR", "LegBL", "LegBR",
    "HoofFL", "HoofFR", "HoofBL", "HoofBR",
]

DEER_BONES = [
    "Root", "Body", "Neck", "Head", "Snout", "EarL", "EarR", "Tail1", "Tail2",
    "LegFL", "LegFR", "LegBL", "LegBR",
    "HoofFL", "HoofFR", "HoofBL", "HoofBR",
]

PEACOCK_BONES = [
    "Root", "Body", "Neck", "Head", "Beak", "Crest",
    "WingL", "WingR", "TailBase", "TrainL", "TrainC", "TrainR",
    "LegL", "LegR", "FootL", "FootR",
]

WOLF_BONES = [
    "Root", "Body", "Neck", "Head", "Jaw", "EarL", "EarR",
    "Tail1", "Tail2",
    "LegFL", "LegFR", "LegBL", "LegBR",
    "PawFL", "PawFR", "PawBL", "PawBR",
]

BEAR_BONES = [
    "Root", "Body", "Neck", "Head", "Jaw", "EarL", "EarR",
    "Tail1", "Tail2",
    "LegFL", "LegFR", "LegBL", "LegBR",
    "PawFL", "PawFR", "PawBL", "PawBR",
]

ELEPHANT_BONES = [
    "Root", "Body", "Neck", "Head", "Jaw", "EarL", "EarR",
    "Trunk1", "Trunk2", "Trunk3", "Trunk4",
    "Tail1", "Tail2", "Tail3",
    "LegFL", "LegFR", "LegBL", "LegBR",
    "PawFL", "PawFR", "PawBL", "PawBR",
]


def srgb(hex_color):
    """Match fauna_rig.mat's simple display-to-linear conversion."""
    return [(k / 255.0) ** 2.2 for k in bytes.fromhex(hex_color)] + [1.0]


def tune_material(index, rough, color=None, metal=0.0):
    m = rig.mats[index]
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    p.inputs["Emission Strength"].default_value = 0.0
    if color is not None:
        c = srgb(color)
        m.diffuse_color = c
        p.inputs["Base Color"].default_value = c
        p.inputs["Emission Color"].default_value = c


def tune_mole_materials(ink, dark, stone, edge, ivory, light):
    # Soft, matte fur and skin. Eyes are the only glossy surfaces.
    tune_material(ink, 0.16, "120e13")
    tune_material(dark, 0.90, "463343")
    tune_material(stone, 0.86, "755160")
    tune_material(edge, 0.78, "c7a67d")
    tune_material(ivory, 0.58, "ead6b7")
    tune_material(light, 0.62, "d1938b")


def tune_duck_materials(ink, dark, stone, edge, ivory, light):
    # Golden down, chestnut flight feathers and a semi-matte orange bill/feet.
    tune_material(ink, 0.16, "1b1510")
    tune_material(dark, 0.86, "946232")
    tune_material(stone, 0.90, "cfa94f")
    tune_material(edge, 0.55, "df7f2d")
    tune_material(ivory, 0.80, "ecd8ae")
    tune_material(light, 0.55, "e7a08c")


def tune_bee_materials(ink, dark, stone, edge, ivory, light):
    # Golden fuzz, chestnut bands and pale opaque cartoon wing membranes.
    tune_material(ink, 0.16, "21150f")
    tune_material(dark, 0.72, "4b2f1d")
    tune_material(stone, 0.82, "e4ac36")
    tune_material(edge, 0.55, "f4cf67")
    tune_material(ivory, 0.38, "f1e5c8")
    tune_material(light, 0.65, "eaa68f")


def tune_lamb_materials(ink, dark, stone, edge, ivory, light):
    # Soft cream fleece, warm tan face and legs, dark hooves, rose skin.
    tune_material(ink, 0.16, "241b15")
    tune_material(dark, 0.66, "4b3a2b")
    tune_material(stone, 0.95, "e6d6b8")
    tune_material(edge, 0.80, "c9a87a")
    tune_material(ivory, 0.90, "f6edda")
    tune_material(light, 0.62, "e6a79a")


def tune_pig_materials(ink, dark, stone, edge, ivory, light):
    # Soft rosy hide, pale inner ears, dark cloven hooves, berry accents.
    tune_material(ink, 0.16, "261b17")
    tune_material(dark, 0.62, "3c2b26")
    tune_material(stone, 0.82, "e59a9c")
    tune_material(edge, 0.76, "e07b76")
    tune_material(ivory, 0.88, "fff0d8")
    tune_material(light, 0.58, "d97b8a")


def tune_deer_materials(ink, dark, stone, edge, ivory, light):
    # Warm fawn coat, cream throat/spots, dark hooves, bone antlers.
    tune_material(ink, 0.16, "1b1512")
    tune_material(dark, 0.64, "3b2a20")
    tune_material(stone, 0.84, "b98558")
    tune_material(edge, 0.80, "f2e2c6")
    tune_material(ivory, 0.68, "cbb087")
    tune_material(light, 0.58, "d89b8c")


def tune_peacock_materials(ink, dark, stone, edge, ivory, light):
    # Jewel-blue body, emerald train, metallic gold eyes and a pale butter-cream
    # face. Legs and the short beak stay in a quiet grey-teal horn.
    tune_material(ink, 0.16, "10191c")
    tune_material(dark, 0.68, "5c6a69")
    tune_material(stone, 0.54, "1c5681", metal=0.18)
    tune_material(edge, 0.80, "f1e8d3")
    tune_material(ivory, 0.56, "c8a24b", metal=0.20)
    tune_material(light, 0.52, "257f66", metal=0.18)


def tune_wolf_materials(ink, dark, stone, edge, ivory, light):
    # Slate-gray guard coat, charcoal saddle/socks, warm cream markings and
    # rose inner ears/tongue. The eyes and nose are the only wet surfaces.
    tune_material(ink, 0.25, "14171b")
    tune_material(dark, 0.76, "30373c")
    tune_material(stone, 0.88, "636c71")
    tune_material(edge, 0.84, "f1e3c7")
    tune_material(ivory, 0.44, "f5dfb3")
    tune_material(light, 0.62, "d79a8e")


def tune_bear_materials(ink, dark, stone, edge, ivory, light):
    # Soft brown fur, dark socks and paw pads, cream lower jaw and claws, with
    # a warm rose accent for the round inner ears.
    deep, mid, trim, fire = PALETTES[rig.key]
    tune_material(ink, 0.19, "1b1512")
    tune_material(dark, 0.78, deep)
    tune_material(stone, 0.91, mid)
    tune_material(edge, 0.86, trim)
    tune_material(ivory, 0.45, "f6e3b8")
    tune_material(light, 0.64, fire)


# ---------------------------------------------------------------------------
# Elephant hide textures
# ---------------------------------------------------------------------------
# The small fauna use flat Principled colours. The elephant family instead
# carries a real, tileable skin set: a sRGB albedo with warm grey plates and
# dark creases, plus an OpenGL tangent-space normal map baked from the same
# height field. The maps are generated analytically so they are deterministic,
# repeat cleanly at the model's box-projected UVs, and can stay packed in the
# GLB. A single image map is shared by the body, head, legs, ears, trunk and
# tail; tusks, nails, eyes and the inner ears keep their own quiet materials.


def _elephant_noise(n, cells, rng):
    """Periodic smoothed value noise in [0, 1], tileable on both UV axes."""
    u = (np.arange(n, dtype=np.float64) + 0.5) / n
    x, y = np.meshgrid(u, u)
    g = rng.normal(size=(cells, cells))
    fx, fy = x * cells, y * cells
    i, j = np.floor(fx).astype(np.int32), np.floor(fy).astype(np.int32)
    tx, ty = fx - i, fy - j
    tx = tx * tx * (3.0 - 2.0 * tx)
    ty = ty * ty * (3.0 - 2.0 * ty)
    i0, j0 = i % cells, j % cells
    i1, j1 = (i + 1) % cells, (j + 1) % cells
    a = g[j0, i0] * (1.0 - tx) + g[j0, i1] * tx
    b = g[j1, i0] * (1.0 - tx) + g[j1, i1] * tx
    v = a * (1.0 - ty) + b * ty
    v -= v.mean()
    v /= max(v.std(), 1e-8)
    return np.clip(v * 0.5 + 0.5, 0.0, 1.0)


def _elephant_worley(n, cells, rng, jitter=0.58):
    """Periodic Worley edge field. Small F2-F1 means a crease boundary."""
    u = (np.arange(n, dtype=np.float64) + 0.5) / n
    x, y = np.meshgrid(u, u)
    gx, gy = x * cells, y * cells
    cx, cy = np.floor(gx).astype(np.int32), np.floor(gy).astype(np.int32)
    jx = rng.uniform(-jitter, jitter, size=(cells, cells))
    jy = rng.uniform(-jitter, jitter, size=(cells, cells))
    f1 = np.full((n, n), 1.0e9, dtype=np.float64)
    f2 = np.full((n, n), 1.0e9, dtype=np.float64)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            ix, iy = cx + ox, cy + oy
            px = ix + 0.5 + jx[iy % cells, ix % cells]
            py = iy + 0.5 + jy[iy % cells, ix % cells]
            d = np.sqrt((gx - px) ** 2 + (gy - py) ** 2)
            f2 = np.minimum(f2, np.maximum(f1, d))
            f1 = np.minimum(f1, d)
    return f2 - f1


def _normalise_map(a, lo=2.0, hi=98.0):
    x0, x1 = np.percentile(a, [lo, hi])
    return np.clip((a - x0) / max(x1 - x0, 1.0e-9), 0.0, 1.0)


def _elephant_images():
    """Build the packed hide albedo and tangent-space normal images."""
    n = 1024
    deep, mid, trim, fire = PALETTES[rig.key]
    rng = np.random.default_rng(7310 + sum(ord(c) for c in rig.key))
    low = _elephant_noise(n, 5, rng)
    midf = _elephant_noise(n, 13, rng)
    fine = _elephant_noise(n, 43, rng)
    micro = _elephant_noise(n, 113, rng)
    coarse_edge = _normalise_map(_elephant_worley(n, 16, rng))
    fine_edge = _normalise_map(_elephant_worley(n, 46, rng))
    # The Worley field is zero at a plate boundary; invert and sharpen it so
    # the cracks are narrow, dark recesses rather than broad dithered bands.
    coarse_crease = (1.0 - coarse_edge) ** 3.1
    fine_crease = (1.0 - fine_edge) ** 2.8
    crease = np.clip(0.72 * coarse_crease + 0.28 * fine_crease, 0.0, 1.0)

    # Height: broad plates, two crack scales, and a fine pebbled grain.
    ridge = 1.0 - np.abs(2.0 * _elephant_noise(n, 31, rng) - 1.0)
    height = (0.34 * low + 0.20 * midf + 0.08 * fine + 0.04 * micro
              + 0.05 * ridge - 0.25 * coarse_crease - 0.16 * fine_crease)
    height = _normalise_map(height, 0.5, 99.5)

    # Albedo: a warm grey hide, darker and cooler in creases, with a little
    # dusty earth caught on the raised plates. Values are authored sRGB.
    base = np.array([int(mid[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])
    dark = np.array([int(deep[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])
    dust = np.array([0.55, 0.46, 0.34])
    mottle = 0.94 + 0.06 * low + 0.02 * midf
    col = base[None, None, :] * mottle[..., None]
    col = col * (1.0 - 0.06 * crease[..., None]) + dark * (0.06 * crease[..., None])
    col *= (1.0 - 0.03 * fine_crease[..., None])
    dustmask = np.clip((_elephant_noise(n, 3, rng) - 0.53) * 2.2, 0.0, 1.0)
    col = col * (1.0 - 0.04 * dustmask[..., None]) + dust * (0.04 * dustmask[..., None])
    # Sparse pale grit and dark pores.
    grit = ((_elephant_noise(n, 151, rng) > 0.90) * 0.012)
    pores = ((_elephant_noise(n, 173, rng) < 0.09) * 0.012)
    col = np.clip(col + grit[..., None] - pores[..., None], 0.0, 1.0)

    # A separate, darker and slightly rosier hide for the recessed inner ears.
    inner_base = np.array([int(fire[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])
    inner_col = inner_base[None, None, :] * (0.94 + 0.06 * low + 0.02 * midf)[..., None]
    inner_col = (inner_col * (1.0 - 0.18 * crease[..., None])
                 + dark * (0.18 * crease[..., None]))
    inner_col *= (1.0 - 0.06 * fine_crease[..., None])
    inner_col = np.clip(inner_col, 0.0, 1.0)

    # Tangent-space normal (OpenGL, +Y up). Central differences on the height.
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5
    strength = 3.8
    nx, ny, nz = -dx * strength, -dy * strength, np.ones_like(height)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    normal = np.stack([nx / ln, ny / ln, nz / ln], axis=-1) * 0.5 + 0.5

    def image(name, rgb, data=False):
        img = bpy.data.images.new(name, width=n, height=n, alpha=False)
        img.colorspace_settings.name = "Non-Color" if data else "sRGB"
        rgba = np.concatenate([rgb, np.ones((n, n, 1))], axis=2)
        img.pixels.foreach_set(np.ascontiguousarray(rgba, dtype=np.float32).ravel())
        img.pack()
        img.use_fake_user = True
        return img

    return (image(rig.key + " hide", col),
            image(rig.key + " hide normal", normal, data=True),
            image(rig.key + " inner ear", inner_col))


def tune_elephant_materials(ink, dark, stone, edge, ivory, light):
    # Elephant hide, ivory and horn. The hide material (Glaze) and the inner
    # ear (Soul) carry image maps; eyes, tusks, nails and the tail tuft are
    # flat-colour materials.
    deep, mid, trim, fire = PALETTES[rig.key]
    tune_material(ink, 0.16, "100f0e")
    tune_material(dark, 0.88, deep)
    tune_material(stone, 0.90, mid)
    tune_material(edge, 0.56, trim)
    tune_material(ivory, 0.32, "e8d4ab")
    tune_material(light, 0.80, fire)

    albedo, normal, inner_albedo = _elephant_images()
    m = rig.mats[stone]
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    t = nt.nodes.new("ShaderNodeTexImage")
    t.name = "ElephantHide"
    t.label = "Elephant hide albedo"
    t.image = albedo
    t.extension = "REPEAT"
    t.location = (-430, 280)
    nt.links.new(t.outputs["Color"], p.inputs["Base Color"])
    ntimg = nt.nodes.new("ShaderNodeTexImage")
    ntimg.name = "ElephantHideNormal"
    ntimg.label = "Elephant hide normal"
    ntimg.image = normal
    ntimg.extension = "REPEAT"
    ntimg.location = (-430, -40)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.name = "ElephantHideNormalMap"
    nm.space = "TANGENT"
    nm.inputs["Strength"].default_value = 0.82
    nm.location = (-150, -40)
    nt.links.new(ntimg.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], p.inputs["Normal"])

    # The inner-ear material shares the hide normal map so that its recess
    # still catches the same coarse-fine wrinkles without a second texture.
    lm = rig.mats[light]
    lnt = lm.node_tree
    lp = next(n for n in lnt.nodes if n.type == "BSDF_PRINCIPLED")
    lcol = lnt.nodes.new("ShaderNodeTexImage")
    lcol.name = "ElephantEarColor"
    lcol.label = "Elephant inner ear albedo"
    lcol.image = inner_albedo
    lcol.extension = "REPEAT"
    lcol.location = (-420, 250)
    lnt.links.new(lcol.outputs["Color"], lp.inputs["Base Color"])
    lin = lnt.nodes.new("ShaderNodeTexImage")
    lin.name = "ElephantEarNormal"
    lin.label = "Elephant ear normal"
    lin.image = normal
    lin.extension = "REPEAT"
    lin.location = (-420, -40)
    lnm = lnt.nodes.new("ShaderNodeNormalMap")
    lnm.name = "ElephantEarNormalMap"
    lnm.space = "TANGENT"
    lnm.inputs["Strength"].default_value = 0.55
    lnm.location = (-160, -40)
    lnt.links.new(lin.outputs["Color"], lnm.inputs["Color"])
    lnt.links.new(lnm.outputs["Normal"], lp.inputs["Normal"])


def blob_y(center, radii, material, bone, n=10, rings=8, soft=True):
    """Smooth ellipsoid/lozenge along Y; caps shrink to tiny end rings."""
    cx, cy, cz = center
    rx, ry, rz = radii
    pts, rads = [], []
    for i in range(rings):
        th = -pi / 2 + pi * i / (rings - 1)
        f = max(cos(th), 0.05)
        pts.append((cx, cy + ry * sin(th), cz))
        rads.append((max(rx * f, 0.0006), max(rz * f, 0.0006)))
    bones = bone if isinstance(bone, list) else [bone] * rings
    start = len(rig.faces)
    tube(pts, rads, material, N=n, bones=bones, soft=soft)
    return start, len(rig.faces)


def paint_zone(start, end, material, predicate):
    """Recolour a face range without adding another intersecting shell."""
    for i in range(start, end):
        idx = rig.faces[i]
        c = sum((rig.verts[k] for k in idx), V((0, 0, 0))) / len(idx)
        if predicate(c):
            rig.ids[i] = material


def triangulate_ngons():
    """Fan-triangulate tube caps so the shipped skin has no n-gons."""
    new_faces, new_ids, new_smooth = [], [], []
    for f, m, s in zip(rig.faces, rig.ids, rig.smooth):
        if len(f) > 4:
            for k in range(1, len(f) - 1):
                new_faces.append([f[0], f[k], f[k + 1]])
                new_ids.append(m)
                new_smooth.append(s)
        else:
            new_faces.append(f)
            new_ids.append(m)
            new_smooth.append(s)
    rig.faces[:] = new_faces
    rig.ids[:] = new_ids
    rig.smooth[:] = new_smooth


def limb(points, radii, bones, material, n=8):
    tube(points, radii, material, N=n, bones=bones, soft=True)


def tapered(points, radii, bone, material, n=5):
    tube(points, radii, material, N=n, bones=[bone] * len(points), soft=True)


def webbed_foot(x0, bone):
    """Closed, flat three-toed fan with shallow scalloped webbing."""
    outline = [
        (0.000, 0.026), (-0.038, 0.006), (-0.084, -0.064),
        (-0.070, -0.146), (-0.030, -0.118), (0.000, -0.168),
        (0.030, -0.118), (0.070, -0.146), (0.084, -0.064),
        (0.038, 0.006),
    ]
    top_z, bottom_z = 0.035, 0.006
    top = [rig.vert((x0 + dx, dy, top_z), bone) for dx, dy in outline]
    bottom = [rig.vert((x0 + dx, dy, bottom_z), bone) for dx, dy in outline]
    rig.face(top, rig.edge, soft=True)
    rig.face(list(reversed(bottom)), rig.edge, soft=True)
    for i in range(len(outline)):
        j = (i + 1) % len(outline)
        rig.face([top[j], top[i], bottom[i], bottom[j]], rig.edge, soft=True)


def wing_blade(root, outline, bone, side=1.0, rise=0.08, thickness=0.006):
    """Thin closed cartoon wing, ivory on top/bottom with a honey edge rim."""
    cx, cy, cz = root
    top, bottom = [], []
    for dx, dy in outline:
        x = side * (cx + dx)
        y = cy + dy
        z = cz + rise * abs(dx)
        top.append(rig.vert((x, y, z + thickness * 0.5), bone))
        bottom.append(rig.vert((x, y, z - thickness * 0.5), bone))
    rig.face(top, rig.ivory, soft=True)
    rig.face(list(reversed(bottom)), rig.ivory, soft=True)
    for i in range(len(outline)):
        j = (i + 1) % len(outline)
        rig.face([top[j], top[i], bottom[i], bottom[j]], rig.edge, soft=False)


def ear_blade(points, radii, bone, outer, inner, n=10, inner_scale=0.62,
              inner_offset=0.86):
    """Floppy closed ear with a thinner rose inner plate on its front face."""
    tube(points, radii, outer, N=n, axis=(0, 1, 0),
         bones=[bone] * len(points), soft=True)
    inner_points = [
        (x, y - thick * inner_offset, z)
        for (x, y, z), (thick, width) in zip(points, radii)
    ]
    inner_radii = [
        (max(thick * 0.34, 0.002), max(width * inner_scale, 0.006))
        for thick, width in radii
    ]
    tube(inner_points, inner_radii, inner, N=8, axis=(0, 1, 0),
         bones=[bone] * len(points), soft=True)


def fan_blade(root, tip, width, bone, material, n=8):
    """Closed leaf-shaped fan feather, broad across its own fan plane."""
    a, b = V(root), V(tip)
    ts = (0.0, 0.26, 0.56, 0.82, 1.0)
    pts = [tuple(a.lerp(b, t)) for t in ts]
    radii = [
        (0.004, max(width * 0.22, 0.004)),
        (0.005, max(width * 0.66, 0.008)),
        (0.006, max(width, 0.012)),
        (0.005, max(width * 0.78, 0.010)),
        (0.002, max(width * 0.08, 0.003)),
    ]
    tube(pts, radii, material, N=n, axis=(0, 1, 0),
         bones=[bone] * len(pts), soft=True)


def fan_eyespot(center, radii, bone, outer, middle, inner, thickness=0.006,
                n=16):
    """Flat, closed peacock target: gold rim, blue band, black pupil."""
    cx, cy, cz = center
    rx, rz = radii
    yf, yb = cy - thickness * 0.5, cy + thickness * 0.5
    rings_f, rings_b = [], []
    for f in (1.0, 0.67, 0.30):
        rf, rb = [], []
        for j in range(n):
            a = tau * j / n
            x, z = cx + rx * f * cos(a), cz + rz * f * sin(a)
            rf.append(rig.vert((x, yf, z), bone))
            rb.append(rig.vert((x, yb, z), bone))
        rings_f.append(rf)
        rings_b.append(rb)
    cf = rig.vert((cx, yf, cz), bone)
    cb = rig.vert((cx, yb, cz), bone)
    for j in range(n):
        k = (j + 1) % n
        # Gold outer band, blue middle band, dark center.
        rig.face([rings_f[0][j], rings_f[0][k],
                  rings_f[1][k], rings_f[1][j]], outer, soft=True)
        rig.face([rings_f[1][j], rings_f[1][k],
                  rings_f[2][k], rings_f[2][j]], middle, soft=True)
        rig.face([rings_f[2][j], rings_f[2][k], cf], inner, soft=True)
        # Thin gold rim and a closed gold back.
        rig.face([rings_f[0][k], rings_f[0][j],
                  rings_b[0][j], rings_b[0][k]], outer, soft=False)
        rig.face([rings_b[0][k], rings_b[1][k],
                  rings_b[1][j], rings_b[0][j]], outer, soft=True)
        rig.face([rings_b[1][k], rings_b[2][k],
                  rings_b[2][j], rings_b[1][j]], middle, soft=True)
        rig.face([rings_b[2][k], cb, rings_b[2][j]], inner, soft=True)


def perch_foot(x, bone, material, n=6):
    """Three forward toes and a short rear toe; a simple, flat ground foot."""
    for dx, tip_y, tip_z in ((-0.045, -0.145, 0.013),
                             (0.000, -0.165, 0.011),
                             (0.045, -0.145, 0.013)):
        start_dx = 0.022 if dx > 0 else (-0.022 if dx < 0 else 0.0)
        tube(
            [(x + start_dx, 0.008, 0.036),
             (x + dx * 0.58, -0.070, 0.025),
             (x + dx, tip_y, tip_z)],
            [(0.011, 0.010), (0.0085, 0.008), (0.0038, 0.0036)],
            material, N=n, bones=[bone] * 3, soft=True,
        )
    tube(
        [(x, 0.020, 0.032), (x + 0.004, 0.075, 0.021),
         (x + 0.008, 0.105, 0.013)],
        [(0.010, 0.010), (0.007, 0.007), (0.003, 0.003)],
        material, N=n, bones=[bone] * 3, soft=True,
    )


def wolf_paw(x, y, bone, material, top=0.058, dome=0.018):
    """Closed rounded paw with three forward toe lobes.

    Three stacked rims give the paw real volume instead of a flat slab. The
    underside is a fan at z=0, so the flat bottom can sit exactly on the floor
    while the leg enters the top dome.
    """
    outline = [
        (0.000, 0.050), (0.031, 0.043), (0.048, 0.021),
        (0.052, -0.009), (0.045, -0.039), (0.033, -0.068),
        (0.021, -0.052), (0.012, -0.068), (0.000, -0.082),
        (-0.012, -0.068), (-0.021, -0.052), (-0.033, -0.068),
        (-0.045, -0.039), (-0.052, -0.009), (-0.048, 0.021),
        (-0.031, 0.043),
    ]
    n = len(outline)
    scales = (0.84, 1.0, 0.86)
    heights = (0.0, top * 0.52, top)
    layers = []
    for sc, z in zip(scales, heights):
        layers.append([
            rig.vert((x + dx * sc, y + dy * sc, z), bone)
            for dx, dy in outline
        ])
    bottom_c = rig.vert((x, y - 0.012, 0.0), bone)
    top_c = rig.vert((x, y - 0.012, top + dome), bone)
    bottom, mid, upper = layers
    for i in range(n):
        j = (i + 1) % n
        rig.face([bottom[j], bottom[i], bottom_c], material, soft=True)
        rig.face([bottom[j], bottom[i], mid[i], mid[j]], material, soft=True)
        rig.face([mid[j], mid[i], upper[i], upper[j]], material, soft=True)
        rig.face([upper[i], upper[j], top_c], material, soft=True)


def bear_paw(x, y, bone, pad, claw, top=0.082, dome=0.018, size=1.12):
    """Broad flat-bottomed paw with four forward toes and small ivory claws.

    The four toe lobes are part of the closed outline, so the underside stays
    one clean fan at z=0. Claws start inside the toe tips and angle forward.
    """
    outline = [
        (0.000, 0.060), (0.034, 0.054), (0.062, 0.034),
        (0.080, 0.006), (0.084, -0.028), (0.078, -0.060),
        (0.068, -0.086), (0.064, -0.112), (0.052, -0.086),
        (0.034, -0.098), (0.022, -0.122), (0.008, -0.092),
        (0.000, -0.080), (-0.008, -0.092), (-0.022, -0.122),
        (-0.034, -0.098), (-0.052, -0.086), (-0.064, -0.112),
        (-0.068, -0.086), (-0.078, -0.060), (-0.084, -0.028),
        (-0.080, 0.006), (-0.062, 0.034), (-0.034, 0.054),
    ]
    outline = [(dx * size, dy * size) for dx, dy in outline]
    top *= size
    dome *= size
    n = len(outline)
    scales = (0.84, 1.0, 0.85)
    heights = (0.0, top * 0.52, top)
    layers = []
    for sc, z in zip(scales, heights):
        layers.append([
            rig.vert((x + dx * sc, y + dy * sc, z), bone)
            for dx, dy in outline
        ])
    bottom_c = rig.vert((x, y - 0.012 * size, 0.0), bone)
    top_c = rig.vert((x, y - 0.012 * size, top + dome), bone)
    bottom, mid, upper = layers
    for i in range(n):
        j = (i + 1) % n
        rig.face([bottom[j], bottom[i], bottom_c], pad, soft=True)
        rig.face([bottom[j], bottom[i], mid[i], mid[j]], pad, soft=True)
        rig.face([mid[j], mid[i], upper[i], upper[j]], pad, soft=True)
        rig.face([upper[i], upper[j], top_c], pad, soft=True)

    for dx, start_y, tip_y in ((-0.064, -0.108, -0.127),
                               (-0.022, -0.118, -0.137),
                               (0.022, -0.118, -0.137),
                               (0.064, -0.108, -0.127)):
        tube(
            [(x + dx * size, y + start_y * size, 0.046 * size),
             (x + dx * size, y + (start_y - 0.008) * size, 0.039 * size),
             (x + dx * size, y + tip_y * size, 0.028 * size)],
            [(0.010 * size, 0.009 * size),
             (0.0075 * size, 0.0065 * size),
             (0.0025 * size, 0.0025 * size)],
            claw, N=7, bones=[bone] * 3, soft=True,
        )


def elephant_foot(x, y, bone, nail, nails=4, size=1.0):
    """Horn nails on the front of a continuous leg-foot.

    The leg tube's bottom cap is recoloured to the dark pad material in the
    caller, so there is no separate sole island and no cuff at the ankle.
    """
    rx, ry = 0.285 * size, 0.280 * size
    xs = (-0.18, -0.06, 0.06, 0.18) if nails == 4 else (-0.12, 0.0, 0.12)
    for dx in xs:
        dx *= size
        surf = sqrt(max(0.0, 1.0 - (dx / rx) ** 2))
        ny = y - ry * surf * 0.98
        blob_y((x + dx, ny, 0.090 * size),
               (0.064 * size, 0.020 * size, 0.044 * size),
               nail, bone, n=12, rings=7)


def elephant_ear(side, root, ear_scale, bone, skin, inner, thickness=0.060):
    """Large African fan ear: cupped skin plate with a recessed inner field.

    The shape is a closed volume. The front rim and back are hide; the front
    inset is the warmer inner-ear material. The ears are swept back and cupped
    toward the skull so they read as thin flaps rather than solid paddles.
    """
    rx, ry, rz = root
    s = side
    outline = [
        (0.00, 0.44), (0.14, 0.60), (0.30, 0.74), (0.45, 0.84),
        (0.62, 0.88), (0.80, 0.83), (0.96, 0.70), (1.08, 0.52),
        (1.16, 0.30), (1.15, 0.06), (1.08, -0.16), (0.98, -0.36),
        (1.10, -0.52), (0.94, -0.58), (0.77, -0.62), (0.66, -0.80),
        (0.48, -0.84), (0.28, -0.74), (0.12, -0.56), (0.00, -0.42),
    ]

    # Catmull-Rom corner cutting keeps the fan edge organic instead of
    # reading as a faceted 20-gon at elephant scale.
    def smooth_closed(points, steps=3):
        out = []
        n = len(points)
        for i in range(n):
            p0, p1 = points[(i - 1) % n], points[i]
            p2, p3 = points[(i + 1) % n], points[(i + 2) % n]
            for k in range(steps):
                t = k / steps
                out.append((
                    0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t
                           + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t * t
                           + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t * t * t),
                    0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t
                           + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t * t
                           + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t * t * t),
                ))
        return out

    outline = smooth_closed(outline, steps=3)
    cx, cz = 0.55, -0.02

    # The ear is a vertical flap hinged on the side of the head and raked
    # back 24 degrees: broad enough from the side to read as an elephant ear,
    # shallow enough that its inner field still opens toward a three-quarter
    # front view. The plane is the compromise between those two readings.
    ang = radians(24.0)
    ca, sa = cos(ang), sin(ang)

    def ear_co(dx, dz, normal_off):
        bend = -0.050 * (dx * dx + 0.20 * dz * dz)
        off = normal_off + bend
        return (
            rx + s * (ca * dx * ear_scale + sa * off),
            ry + sa * dx * ear_scale - ca * off,
            rz + dz * ear_scale,
        )

    def ear_pt(dx, dz, normal_off):
        return rig.vert(ear_co(dx, dz, normal_off), bone)

    def outer_front(dx, dz):
        return ear_pt(dx, dz, thickness * 0.5)

    def outer_back(dx, dz):
        return ear_pt(dx, dz, -thickness * 0.5)

    def inner_front(dx, dz):
        ix = cx + (dx - cx) * 0.58
        iz = cz + (dz - cz) * 0.58
        return ear_pt(ix, iz, thickness * 0.5 - 0.028)

    front = [outer_front(dx, dz) for dx, dz in outline]
    back = [outer_back(dx, dz) for dx, dz in outline]
    inset = [inner_front(dx, dz) for dx, dz in outline]
    center_front = ear_pt(cx, cz, thickness * 0.5 - 0.042)
    center_back = ear_pt(cx, cz, -thickness * 0.5)
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        # Closed ear rim, recessed inner field and skin back.
        rig.face([front[i], front[j], inset[j], inset[i]], skin, soft=True)
        rig.face([inset[i], inset[j], center_front], inner, soft=True)
        rig.face([back[j], back[i], center_back], skin, soft=True)
        rig.face([front[j], front[i], back[i], back[j]], skin, soft=True)




def build_mole():
    # ---- skeleton: root at body centre, feet stay under root -------------
    joint("Root", (0, 0, 0.310))
    joint("Body", (0, 0, 0.310), "Root")
    joint("Head", (0, -0.200, 0.372), "Body")
    joint("Snout", (0, -0.505, 0.355), "Head")
    joint("Jaw", (0, -0.400, 0.305), "Head")
    joint("EarL", (0.158, -0.278, 0.495), "Head")
    joint("EarR", (-0.158, -0.278, 0.495), "Head")
    joint("LegFL", (0.145, -0.225, 0.265), "Root")
    joint("LegFR", (-0.145, -0.225, 0.265), "Root")
    joint("LegBL", (0.150, 0.250, 0.235), "Root")
    joint("LegBR", (-0.150, 0.250, 0.235), "Root")
    joint("PawFL", (0.246, -0.310, 0.080), "LegFL")
    joint("PawFR", (-0.246, -0.310, 0.080), "LegFR")
    joint("PawBL", (0.247, 0.320, 0.075), "LegBL")
    joint("PawBR", (-0.247, 0.320, 0.075), "LegBR")
    joint("Tail1", (0, 0.345, 0.310), "Body")
    joint("Tail2", (0, 0.450, 0.292), "Tail1")

    ink, dark, stone, edge, ivory, light = (
        rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light
    )

    # ---- body: a low, round potato ----------------------------------------
    blob_y((0, 0.020, 0.310), (0.235, 0.370, 0.185),
           dark, "Body", n=12, rings=9)

    # ---- head, muzzle and jaw --------------------------------------------
    blob_y((0, -0.340, 0.390), (0.228, 0.215, 0.183), dark, "Head", n=12, rings=9)

    # Lofted snout rings give the lip a blunt end that can meet the lower jaw.
    # A plain ellipsoid pinches to a point at the front and leaves a visible
    # mouth gap even when the jaw is closed.
    muzzle_points = [
        (0, -0.390, 0.352), (0, -0.445, 0.352), (0, -0.505, 0.348),
        (0, -0.560, 0.342), (0, -0.600, 0.336), (0, -0.625, 0.330),
        (0, -0.636, 0.326),
    ]
    muzzle_radii = [
        (0.085, 0.070), (0.140, 0.080), (0.152, 0.080),
        (0.140, 0.074), (0.115, 0.060), (0.075, 0.040),
        (0.028, 0.016),
    ]
    muzzle_start = len(rig.faces)
    tube(muzzle_points, muzzle_radii, stone, N=12,
         bones=["Head"] * len(muzzle_points), soft=True)
    muzzle_range = (muzzle_start, len(rig.faces))
    for s in (-1.0, 1.0):
        blob_y((s * 0.095, -0.485, 0.330), (0.068, 0.080, 0.060),
               stone, "Head", n=9, rings=7)

    # A lighter lower jaw tucks under the snout. Its top sits inside the upper
    # muzzle at rest; when the jaw opens, the dark mouth interior is exposed.
    jaw_points = [
        (0, -0.375, 0.300), (0, -0.440, 0.300), (0, -0.500, 0.303),
        (0, -0.555, 0.306), (0, -0.595, 0.310), (0, -0.615, 0.314),
        (0, -0.626, 0.316),
    ]
    jaw_radii = [
        (0.040, 0.030), (0.095, 0.038), (0.112, 0.041),
        (0.112, 0.041), (0.100, 0.038), (0.075, 0.028),
        (0.030, 0.016),
    ]
    jaw_start = len(rig.faces)
    tube(jaw_points, jaw_radii, edge, N=10,
         bones=["Jaw"] * len(jaw_points), soft=True)
    jaw_range = (jaw_start, len(rig.faces))
    blob_y((0, -0.530, 0.332), (0.052, 0.060, 0.016), light, "Jaw",
           n=8, rings=6)

    # Big soft pink nose and two hairline nostrils.
    blob_y((0, -0.655, 0.352), (0.050, 0.040, 0.038), light, "Snout",
           n=9, rings=7)
    for s in (-1.0, 1.0):
        blob_y((s * 0.014, -0.688, 0.342), (0.007, 0.006, 0.007),
               ink, "Snout", n=6, rings=5)

    # A burrow scout's brass goggles pushed up above the eyes.
    brass = rig.mat("Old brass","e59a38",.52,.32)
    glass = rig.mat("River glass","168c97",.38,.16)
    tube([(-.22,-.32,.46),(-.17,-.431,.52),(0,-.479,.54),
          (.17,-.431,.52),(.22,-.32,.46)], [.021]*5, edge,N=7,bones=["Head"]*5)
    for side in (-1,1):
        tube([(side*.086,-.415,.532),(side*.09,-.46,.558),
              (side*.091,-.475,.566)], [.078,.081,.075], brass,N=16,bones=["Head"]*3)
        blob_y((side*.091,-.478,.566),(.062,.021,.061),glass,"Head",n=16)
        blob_y((side*.091+.015,-.498,.589),(.019,.004,.009),ivory,"Head",n=7,rings=5)
        for i in range(3):
            tube([(side*.15,-.34,.38-i*.038),(side*.21,-.35,.372-i*.04),
                  (side*(.274-.012*i),-.307,.35-i*.055)],
                 [.06,.044,.002],stone,N=7,bones=["Head"]*3)
    # ---- big digging paws and short limbs ---------------------------------
    for s, side in ((1.0, "L"), (-1.0, "R")):
        # Front
        limb(
            [(s * 0.130, -0.220, 0.275), (s * 0.205, -0.285, 0.190),
             (s * 0.246, -0.310, 0.080)],
            [(0.075, 0.070), (0.058, 0.056), (0.046, 0.044)],
            [{"Body": 0.25, "LegF" + side: 0.75}, "LegF" + side, "LegF" + side],
            dark,
        )
        blob_y((s * 0.250, -0.345, 0.066), (0.128, 0.14, 0.076),
               light, "PawF" + side, n=10, rings=8)
        # Four curved shovel claws with broad knuckles
        for k in (-1.5, -.5, .5, 1.5):
            cx = s * (.250 + .057 * k)
            tube(
                [(cx,-.397,.092),(cx,-.464,.093),
                 (cx+s*.009*k,-.516,.066),(cx+s*.016*k,-.553+.012*abs(k),.012)],
                [.033,.029,.019,.002],
                ivory, N=7, bones=["PawF" + side] * 4, soft=True,
            )
        # Hind
        limb(
            [(s * 0.140, 0.250, 0.240), (s * 0.212, 0.298, 0.145),
             (s * 0.247, 0.320, 0.075)],
            [(0.068, 0.064), (0.052, 0.050), (0.040, 0.039)],
            [{"Body": 0.25, "LegB" + side: 0.75}, "LegB" + side, "LegB" + side],
            dark,
        )
        blob_y((s * 0.252, 0.340, 0.053), (0.079, 0.097, 0.053),
               light, "PawB" + side, n=9, rings=7)
        for k in (-1, 0, 1):
            cx = s * (0.252 + 0.034 * k)
            tube(
                [(cx, 0.252, 0.052), (cx, 0.232, 0.041),
                 (cx + s * 0.004 * k, 0.214, 0.024)],
                [(0.015, 0.011), (0.012, 0.009), (0.006, 0.004)],
                edge, N=5, bones=["PawB" + side] * 3, soft=True,
            )

    # ---- eyes, ears, cheek tufts ------------------------------------------
    for s in (-1.0, 1.0):
        blob_y((s * 0.152, -0.500, 0.440), (0.028, 0.026, 0.030),
               ink, "Head", n=10, rings=7)
        blob_y((s * 0.159, -0.523, 0.451), (0.0065, 0.0035, 0.0075),
               ivory, "Head", n=6, rings=5)

        # Ears: rounded little fur saucers with rose inner petals.
        blob_y((s * 0.160, -0.270, 0.540), (0.056, 0.025, 0.065),
               dark, "Ear" + ("L" if s > 0 else "R"), n=9, rings=7)
        blob_y((s * 0.162, -0.294, 0.543), (0.033, 0.011, 0.040),
               light, "Ear" + ("L" if s > 0 else "R"), n=8, rings=6)

        # Short, fine whiskers that read as a mole's sensitive snout.
        tapered(
            [(s * 0.115, -0.525, 0.368), (s * 0.165, -0.555, 0.386),
             (s * 0.200, -0.560, 0.372)],
            [0.0030, 0.0022, 0.0008], "Head", edge, n=5,
        )
        tapered(
            [(s * 0.115, -0.548, 0.342), (s * 0.175, -0.570, 0.334),
             (s * 0.215, -0.556, 0.314)],
            [0.0028, 0.0020, 0.0008], "Head", edge, n=5,
        )
        tapered(
            [(s * 0.110, -0.542, 0.318), (s * 0.158, -0.553, 0.288),
             (s * 0.185, -0.532, 0.266)],
            [0.0024, 0.0018, 0.0007], "Head", edge, n=5,
        )

    # ---- stubby tail: fur cuff then a hairless rose tail -------------------
    tail_points = [
        (0, 0.345, 0.310), (0, 0.405, 0.306), (0, 0.455, 0.292),
        (0, 0.495, 0.268), (0, 0.522, 0.242),
    ]
    tail_radii = [
        (0.069, 0.065), (0.058, 0.054), (0.047, 0.043),
        (0.034, 0.032), (0.018, 0.017),
    ]
    tail_bones = [
        {"Body": 0.35, "Tail1": 0.65}, "Tail1",
        {"Tail1": 0.4, "Tail2": 0.6}, "Tail2", "Tail2",
    ]
    tube(tail_points, tail_radii, [dark, light, light, light],
         N=8, bones=tail_bones, soft=True)

    # Hidden mouth bands become dark so an open bite reads as a cavity. In the
    # closed pose the lower jaw covers these faces.
    paint_zone(muzzle_range[0], muzzle_range[1], ink,
               lambda c: c.z < 0.305 and abs(c.x) < 0.115)
    paint_zone(jaw_range[0], jaw_range[1], ink,
               lambda c: c.z > 0.322)
    triangulate_ngons()


def build_duck():
    # ---- skeleton: two legs, short neck, hinged bill and wings ------------
    joint("Root", (0, 0.030, 0.250))
    joint("Body", (0, 0.030, 0.250), "Root")
    joint("Neck", (0, -0.090, 0.355), "Body")
    joint("Head", (0, -0.205, 0.425), "Neck")
    joint("Bill", (0, -0.345, 0.438), "Head")
    joint("Jaw", (0, -0.345, 0.403), "Head")
    joint("WingL", (0.155, 0.040, 0.300), "Body")
    joint("WingR", (-0.155, 0.040, 0.300), "Body")
    joint("LegL", (0.090, 0.060, 0.160), "Root")
    joint("LegR", (-0.090, 0.060, 0.160), "Root")
    joint("FootL", (0.100, 0.020, 0.045), "LegL")
    joint("FootR", (-0.100, 0.020, 0.045), "LegR")
    joint("Tail1", (0, 0.270, 0.310), "Body")
    joint("Tail2", (0, 0.355, 0.355), "Tail1")

    ink, dark, stone, edge, ivory, light = (
        rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light
    )

    # ---- round duckling body ----------------------------------------------
    body_start = len(rig.faces)
    blob_y((0, 0.045, 0.250), (0.190, 0.265, 0.180),
           stone, "Body", n=12, rings=9)
    body_range = (body_start, len(rig.faces))

    # ---- short neck, large head and soft cheeks ---------------------------
    neck_start = len(rig.faces)
    tube(
        [(0, -0.050, 0.350), (0, -0.105, 0.375),
         (0, -0.160, 0.400), (0, -0.202, 0.422)],
        [(0.108, 0.094), (0.103, 0.091), (0.097, 0.086), (0.090, 0.080)],
        stone, N=12,
        bones=[{"Body": 0.55, "Neck": 0.45}, {"Body": 0.20, "Neck": 0.80},
               {"Neck": 0.65, "Head": 0.35}, {"Neck": 0.35, "Head": 0.65}],
        soft=True,
    )
    neck_range = (neck_start, len(rig.faces))

    blob_y((0, -0.245, 0.455), (0.160, 0.150, 0.140),
           stone, "Head", n=12, rings=9)
    for s in (-1.0, 1.0):
        blob_y((s * 0.112, -0.285, 0.395), (0.058, 0.072, 0.052),
               ivory, "Head", n=9, rings=7)

    # ---- eyes, glints and swept-back head tuft ----------------------------
    for s in (-1.0, 1.0):
        blob_y((s * 0.120, -0.333, 0.495), (0.034, 0.030, 0.036),
               ink, "Head", n=10, rings=7)
        blob_y((s * 0.126, -0.363, 0.507), (0.0065, 0.0035, 0.0075),
               ivory, "Head", n=6, rings=5)
    tapered(
        [(0, -0.195, 0.575), (0, -0.155, 0.600), (0, -0.115, 0.612)],
        [(0.011, 0.018), (0.008, 0.014), (0.002, 0.002)],
        "Head", dark, n=6,
    )
    for s in (-1.0, 1.0):
        tapered(
            [(s * 0.032, -0.193, 0.568), (s * 0.045, -0.158, 0.590),
             (s * 0.053, -0.125, 0.600)],
            [(0.010, 0.016), (0.007, 0.012), (0.002, 0.002)],
            "Head", dark, n=6,
        )

    # ---- flat orange bill: upper bill, lower jaw, dark mouth, tongue ------
    tube(
        [(0, -0.345, 0.438), (0, -0.405, 0.446), (0, -0.470, 0.450),
         (0, -0.530, 0.446), (0, -0.585, 0.438), (0, -0.620, 0.430),
         (0, -0.640, 0.424)],
        [(0.058, 0.026), (0.086, 0.032), (0.100, 0.031), (0.100, 0.028),
         (0.086, 0.023), (0.060, 0.017), (0.018, 0.008)],
        edge, N=12, bones=["Bill"] * 7, soft=True,
    )

    tube(
        [(0, -0.335, 0.407), (0, -0.400, 0.407), (0, -0.465, 0.405),
         (0, -0.520, 0.402), (0, -0.565, 0.400), (0, -0.602, 0.405),
         (0, -0.630, 0.409)],
        [(0.048, 0.019), (0.078, 0.024), (0.092, 0.023), (0.092, 0.021),
         (0.080, 0.018), (0.060, 0.013), (0.018, 0.006)],
        edge, N=10, bones=["Jaw"] * 7, soft=True,
    )

    blob_y((0, -0.430, 0.411), (0.070, 0.090, 0.014), ink, "Head",
           n=8, rings=6)
    blob_y((0, -0.475, 0.407), (0.042, 0.065, 0.010), light, "Jaw",
           n=8, rings=6)
    for s in (-1.0, 1.0):
        blob_y((s * 0.032, -0.420, 0.480), (0.007, 0.006, 0.004),
               ink, "Bill", n=6, rings=5)

    # ---- folded wings with pale trailing, and a three-feather tail --------
    for s, side in ((1.0, "L"), (-1.0, "R")):
        blob_y((s * 0.178, 0.045, 0.285), (0.050, 0.200, 0.108),
               dark, "Wing" + side, n=10, rings=8)
        blob_y((s * 0.196, 0.200, 0.265), (0.028, 0.100, 0.052),
               ivory, "Wing" + side, n=8, rings=6)

    # Teal speculum framed by pale coverts and darker primary feathers.
    teal = rig.mat("Lagoon", "138b88", .18, .42)
    for sign, side in ((1,"L"),(-1,"R")):
        for i in range(5):
            z = .344-i*.032
            tube([(sign*.199,-.081,z),(sign*.234,.031,z+.008),
                  (sign*.223,.137,z+.003),(sign*.173,.286-i*.023,z-.038)],
                 [(.014,.019),(.017,.032),(.014,.03),.002],
                 [dark, ivory if i in (0,4) else teal, dark], N=8,
                 bones=["Wing"+side]*4,soft=True)
        for i in range(3):
            blob_y((sign*(.103+i*.018),-.351+i*.006,.405+.007*(i%2)),
                   (.008,.007,.008), dark,"Head",n=6,rings=5)
    for i in (-1,0,1):
        tube([(i*.035,-.24,.57),(i*.046,-.205,.61),
              (i*.062,-.14,.655-.024*abs(i))],
             [.031,.022,.001],stone,N=8,bones=["Head"]*3,soft=True)

    tail_bones = [
        {"Body": 0.30, "Tail1": 0.70}, "Tail1",
        {"Tail1": 0.40, "Tail2": 0.60}, "Tail2",
    ]
    tube(
        [(0, 0.260, 0.310), (0, 0.330, 0.350),
         (0, 0.390, 0.395), (0, 0.425, 0.430)],
        [(0.055, 0.036), (0.050, 0.034), (0.034, 0.025), (0.005, 0.005)],
        dark, N=8, bones=tail_bones, soft=True,
    )
    for s in (-1.0, 1.0):
        tube(
            [(s * 0.038, 0.270, 0.315), (s * 0.060, 0.340, 0.352),
             (s * 0.078, 0.390, 0.390), (s * 0.083, 0.415, 0.420)],
            [(0.032, 0.022), (0.029, 0.020), (0.020, 0.014), (0.004, 0.004)],
            ivory, N=7, bones=tail_bones, soft=True,
        )

    # ---- short orange legs and broad webbed feet --------------------------
    for s, side in ((1.0, "L"), (-1.0, "R")):
        limb(
            [(s * 0.085, 0.070, 0.175), (s * 0.092, 0.055, 0.110),
             (s * 0.100, 0.038, 0.025)],
            [(0.036, 0.033), (0.030, 0.027), (0.023, 0.021)],
            [{"Body": 0.25, "Leg" + side: 0.75}, "Leg" + side, "Leg" + side],
            edge, n=8,
        )
        webbed_foot(s * 0.100, "Foot" + side)

    # ---- colour blocking ---------------------------------------------------
    # Cream bib down the chest and pale throat.
    paint_zone(body_range[0], body_range[1], ivory,
               lambda c: c.y < -0.060 and c.z < 0.330)
    paint_zone(neck_range[0], neck_range[1], ivory,
               lambda c: c.y < -0.085 and c.z < 0.395)
    triangulate_ngons()


def build_bee():
    # ---- skeleton: thorax root, waist and stinger, four wings, six legs ----
    joint("Root", (0, 0, 0.225))
    joint("Body", (0, 0, 0.225), "Root")
    joint("Head", (0, -0.155, 0.235), "Body")
    joint("AntennaL", (0.042, -0.232, 0.332), "Head")
    joint("AntennaR", (-0.042, -0.232, 0.332), "Head")
    joint("Abdomen", (0, 0.145, 0.220), "Body")
    joint("Stinger", (0, 0.385, 0.212), "Abdomen")
    joint("WingL", (0.060, -0.010, 0.350), "Body")
    joint("WingR", (-0.060, -0.010, 0.350), "Body")
    joint("HindL", (0.060, 0.060, 0.335), "Body")
    joint("HindR", (-0.060, 0.060, 0.335), "Body")
    for s, side in ((1.0, "L"), (-1.0, "R")):
        joint("LegF" + side, (s * 0.070, -0.100, 0.165), "Body")
        joint("LegM" + side, (s * 0.080, 0.000, 0.160), "Body")
        joint("LegB" + side, (s * 0.070, 0.095, 0.160), "Body")

    ink, dark, stone, edge, ivory, light = (
        rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light
    )

    # ---- round bumblebee thorax, bright face and striped abdomen ----------
    thorax_start = len(rig.faces)
    blob_y((0, -0.005, 0.225), (0.145, 0.175, 0.145), stone, "Body",
           n=12, rings=9)
    thorax_range = (thorax_start, len(rig.faces))

    blob_y((0, -0.185, 0.255), (0.125, 0.115, 0.115), edge, "Head",
           n=12, rings=9)

    rings = 9
    abdomen_start = len(rig.faces)
    abdomen_bones = [
        {"Body": 0.55, "Abdomen": 0.45}, {"Body": 0.25, "Abdomen": 0.75},
    ] + ["Abdomen"] * (rings - 2)
    blob_y((0, 0.220, 0.215), (0.150, 0.190, 0.140), stone,
           abdomen_bones, n=12, rings=rings)
    abdomen_end = len(rig.faces)

    # ---- big glossy eyes, glints, rosy cheeks and a tiny smile ------------
    for s in (-1.0, 1.0):
        blob_y((s * 0.072, -0.280, 0.290), (0.036, 0.033, 0.039),
               ink, "Head", n=10, rings=7)
        blob_y((s * 0.076, -0.312, 0.301), (0.007, 0.004, 0.008),
               ivory, "Head", n=6, rings=5)
        blob_y((s * 0.095, -0.267, 0.230), (0.034, 0.030, 0.026),
               light, "Head", n=9, rings=7)
    tube(
        [(-0.023, -0.291, 0.219), (0, -0.296, 0.210), (0.023, -0.291, 0.219)],
        [0.0045, 0.005, 0.0045], ink, N=6,
        bones=["Head"] * 3, soft=True,
    )

    # ---- curved antennae with honey-coloured tips --------------------------
    for s, side in ((1.0, "L"), (-1.0, "R")):
        limb(
            [(s * 0.036, -0.225, 0.328), (s * 0.045, -0.272, 0.382),
             (s * 0.058, -0.314, 0.440)],
            [(0.012, 0.012), (0.010, 0.010), (0.004, 0.004)],
            [{"Head": 0.25, "Antenna" + side: 0.75},
             "Antenna" + side, "Antenna" + side],
            dark, n=7,
        )
        blob_y((s * 0.060, -0.318, 0.448), (0.014, 0.014, 0.014),
               edge, "Antenna" + side, n=8, rings=6)

    # ---- four pale cartoon wings with honey edges --------------------------
    fore = [
        (0.000, 0.000), (0.045, -0.040), (0.160, -0.078), (0.300, -0.070),
        (0.385, -0.010), (0.380, 0.060), (0.300, 0.105), (0.170, 0.110),
        (0.060, 0.070), (0.000, 0.035),
    ]
    hind = [
        (0.000, 0.000), (0.040, -0.028), (0.130, -0.055), (0.235, -0.035),
        (0.285, 0.025), (0.260, 0.075), (0.180, 0.100), (0.080, 0.075),
        (0.000, 0.040),
    ]
    for s, side in ((1.0, "L"), (-1.0, "R")):
        wing_blade((0.060, -0.010, 0.350), fore, "Wing" + side,
                   side=s, rise=0.080, thickness=0.006)
        wing_blade((0.060, 0.060, 0.335), hind, "Hind" + side,
                   side=s, rise=0.075, thickness=0.006)

    # ---- six short banded legs --------------------------------------------
    leg_specs = [
        ("F", [(0.070, -0.100, 0.165), (0.112, -0.145, 0.105),
               (0.151, -0.172, 0.045), (0.165, -0.185, 0.008)],
         [(0.018, 0.018), (0.022, 0.021), (0.014, 0.014), (0.006, 0.006)]),
        ("M", [(0.080, 0.000, 0.160), (0.133, 0.000, 0.102),
               (0.172, 0.015, 0.045), (0.190, 0.022, 0.008)],
         [(0.018, 0.018), (0.022, 0.021), (0.014, 0.014), (0.006, 0.006)]),
        ("B", [(0.070, 0.095, 0.160), (0.123, 0.145, 0.105),
               (0.163, 0.208, 0.045), (0.180, 0.228, 0.008)],
         [(0.018, 0.018), (0.022, 0.021), (0.014, 0.014), (0.006, 0.006)]),
    ]
    for s, side in ((1.0, "L"), (-1.0, "R")):
        for tag, points, radii in leg_specs:
            bone = "Leg" + tag + side
            limb(
                [(s * x, y, z) for x, y, z in points], radii,
                [{"Body": 0.30, bone: 0.70}, bone, bone, bone],
                [dark, edge, dark], n=8,
            )

    # ---- tapered stinger with a small honey base ---------------------------
    tube(
        [(0, 0.375, 0.212), (0, 0.450, 0.205), (0, 0.565, 0.175)],
        [(0.042, 0.042), (0.028, 0.028), (0.003, 0.003)],
        [edge, ink], N=8,
        bones=[{"Abdomen": 0.60, "Stinger": 0.40}, "Stinger", "Stinger"],
        soft=True,
    )

    # ---- chestnut bands across the abdomen and the back of the thorax ------
    for y0, y1 in ((0.075, 0.150), (0.250, 0.315)):
        paint_zone(abdomen_start, abdomen_end, dark,
                   lambda c, a=y0, b=y1: a < c.y < b)
    paint_zone(abdomen_start, abdomen_end, dark, lambda c: c.y > 0.365)
    paint_zone(thorax_start, thorax_range[1], dark, lambda c: c.y > 0.125)
    triangulate_ngons()


def build_lamb():
    # ---- skeleton: short quadruped, floppy ears, tail and four hooves ------
    joint("Root", (0, 0.04, 0.34))
    joint("Body", (0, 0.04, 0.34), "Root")
    joint("Neck", (0, -0.16, 0.48), "Body")
    joint("Head", (0, -0.30, 0.59), "Neck")
    joint("EarL", (0.14, -0.30, 0.68), "Head")
    joint("EarR", (-0.14, -0.30, 0.68), "Head")
    joint("Tail1", (0, 0.31, 0.42), "Body")
    joint("Tail2", (0, 0.35, 0.46), "Tail1")
    for s, side in ((1.0, "L"), (-1.0, "R")):
        joint("LegF" + side, (s * 0.095, -0.12, 0.25), "Root")
        joint("LegB" + side, (s * 0.105, 0.18, 0.25), "Root")
        joint("HoofF" + side, (s * 0.100, -0.12, 0.060), "LegF" + side)
        joint("HoofB" + side, (s * 0.110, 0.18, 0.060), "LegB" + side)

    ink, dark, stone, edge, ivory, light = (
        rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light
    )

    # ---- soft, cloud-like fleece body --------------------------------------
    blob_y((0, 0.04, 0.34), (0.21, 0.29, 0.20), stone, "Body",
           n=12, rings=9)
    wool_puffs = [
        ((0, -0.14, 0.46), (0.140, 0.130, 0.110), stone),
        ((0, 0.03, 0.50), (0.155, 0.150, 0.130), ivory),
        ((0, 0.19, 0.46), (0.140, 0.130, 0.110), stone),
        ((0, -0.23, 0.32), (0.145, 0.095, 0.120), ivory),
        ((0, 0.28, 0.38), (0.120, 0.120, 0.120), ivory),
        ((0.165, 0.03, 0.38), (0.100, 0.160, 0.130), stone),
        ((-0.165, 0.03, 0.38), (0.100, 0.160, 0.130), stone),
    ]
    for center, radii, material in wool_puffs:
        blob_y(center, radii, material, "Body", n=10, rings=8)

    # Stagger the fleece scallops so the back and flanks break into soft curls.
    for row in range(4):
        for i in range(9):
            a = (i-4)*.50 + .13*(row%2)
            width = .17 if row in (0,3) else .207
            blob_y((width*sin(a),-.154+.128*row,.368+.18*cos(a)),
                   (.084,.09,.078+.014*sin(i*3+row)), ivory if i%3 else stone,
                   "Body",n=8,rings=6)
    for i in range(-2,3):
        blob_y((.059*i,-.37+.018*abs(i),.735-.01*i*i),
               (.057,.066,.059),ivory,"Head",n=9,rings=6)
    # A red shepherd's ribbon and flared bell with a small clapper.
    red = rig.mat("Poppy", "b83226",0,.67)
    brass = rig.mat("Bell", "f9ac32",.53,.32)
    tube([(-.146,-.235,.47),(-.109,-.308,.45),(0,-.339,.425),
          (.109,-.308,.45),(.146,-.235,.47)], [.026]*5,red,N=8,bones=["Neck"]*5)
    tube([(0,-.349,.446),(0,-.357,.418),(0,-.364,.363),(0,-.365,.355)],
         [.018,.037,.055,.057],[brass,brass,dark],N=12,bones=["Neck"]*4)
    blob_y((0,-.365,.348),(.019,.019,.018),brass,"Neck",n=8,rings=5)

    # ---- short woolly neck, large face and a cap of fleece -----------------
    tube(
        [(0, -0.12, 0.43), (0, -0.18, 0.49),
         (0, -0.24, 0.54), (0, -0.285, 0.57)],
        [(0.110, 0.100), (0.105, 0.095), (0.095, 0.090), (0.080, 0.080)],
        stone, N=12,
        bones=[{"Body": 0.55, "Neck": 0.45}, {"Body": 0.20, "Neck": 0.80},
               {"Neck": 0.60, "Head": 0.40}, {"Neck": 0.30, "Head": 0.70}],
        soft=True,
    )
    blob_y((0, -0.32, 0.59), (0.145, 0.170, 0.150), edge, "Head",
           n=12, rings=9)
    blob_y((0, -0.26, 0.68), (0.155, 0.130, 0.100), stone, "Head",
           n=12, rings=9)
    blob_y((0, -0.20, 0.64), (0.120, 0.110, 0.100), ivory, "Head",
           n=10, rings=8)
    blob_y((0, -0.36, 0.735), (0.065, 0.055, 0.055), ivory, "Head",
           n=10, rings=8)

    # ---- pale muzzle, rose nose, smile and big glossy eyes ------------------
    blob_y((0, -0.475, 0.545), (0.080, 0.060, 0.056), ivory, "Head",
           n=10, rings=8)
    blob_y((0, -0.532, 0.550), (0.026, 0.023, 0.019), light, "Head",
           n=9, rings=7)
    for s in (-1.0, 1.0):
        blob_y((s * 0.010, -0.553, 0.556), (0.0055, 0.0045, 0.0045), ink,
               "Head", n=6, rings=5)
    tube(
        [(-0.026, -0.5215, 0.513), (-0.012, -0.5187, 0.506),
         (0, -0.5160, 0.503), (0.012, -0.5187, 0.506),
         (0.026, -0.5215, 0.513)],
        [0.0024, 0.0026, 0.0028, 0.0026, 0.0024], ink, N=6,
        bones=["Head"] * 5, soft=True,
    )
    for s in (-1.0, 1.0):
        blob_y((s * 0.105, -0.440, 0.640), (0.035, 0.033, 0.039), ink,
               "Head", n=10, rings=7)
        blob_y((s * 0.111, -0.472, 0.651), (0.007, 0.004, 0.008), ivory,
               "Head", n=6, rings=5)
        blob_y((s * 0.116, -0.405, 0.525), (0.030, 0.026, 0.024), light,
               "Head", n=9, rings=7)

    # ---- long floppy ears with rose inner petals ----------------------------
    for s, side in ((1.0, "L"), (-1.0, "R")):
        ear_blade(
            [(s * 0.135, -0.300, 0.690), (s * 0.195, -0.305, 0.660),
             (s * 0.245, -0.300, 0.580), (s * 0.265, -0.295, 0.490)],
            [(0.022, 0.045), (0.028, 0.060), (0.024, 0.055), (0.010, 0.020)],
            "Ear" + side, edge, light,
        )

    # ---- four short legs and dark cloven hooves -----------------------------
    leg_specs = [
        ("F", -0.12, 0.095, 0.100),
        ("B", 0.18, 0.105, 0.110),
    ]
    for s, side in ((1.0, "L"), (-1.0, "R")):
        for tag, y, root_x, hoof_x in leg_specs:
            limb(
                [(s * root_x, y, 0.310), (s * (root_x + 0.002), y, 0.200),
                 (s * (hoof_x - 0.001), y, 0.120), (s * hoof_x, y, 0.075)],
                [(0.060, 0.056), (0.054, 0.050),
                 (0.043, 0.040), (0.034, 0.032)],
                [{"Body": 0.25, "Leg" + tag + side: 0.75},
                 "Leg" + tag + side, "Leg" + tag + side, "Leg" + tag + side],
                edge, n=10,
            )
            blob_y((s * hoof_x, y, 0.040), (0.052, 0.062, 0.040), dark,
                   "Hoof" + tag + side, n=9, rings=7)

    # ---- upright woolly tail -------------------------------------------------
    blob_y((0, 0.370, 0.500), (0.070, 0.065, 0.065), ivory, "Tail2",
           n=10, rings=8)

    triangulate_ngons()


def build_pig():
    # ---- skeleton: chubby quadruped with a snout, ears and a curly tail ----
    joint("Root", (0, 0.04, 0.31))
    joint("Body", (0, 0.04, 0.31), "Root")
    joint("Neck", (0, -0.14, 0.42), "Body")
    joint("Head", (0, -0.27, 0.49), "Neck")
    joint("Snout", (0, -0.41, 0.45), "Head")
    joint("EarL", (0.115, -0.27, 0.580), "Head")
    joint("EarR", (-0.115, -0.27, 0.580), "Head")
    joint("Tail1", (0, 0.30, 0.41), "Body")
    joint("Tail2", (0, 0.37, 0.45), "Tail1")
    for s, side in ((1.0, "L"), (-1.0, "R")):
        joint("LegF" + side, (s * 0.10, -0.13, 0.22), "Root")
        joint("LegB" + side, (s * 0.11, 0.18, 0.22), "Root")
        joint("HoofF" + side, (s * 0.11, -0.13, 0.05), "LegF" + side)
        joint("HoofB" + side, (s * 0.12, 0.18, 0.05), "LegB" + side)

    ink, dark, stone, edge, ivory, light = (
        rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light
    )

    # ---- round, smooth hide -------------------------------------------------
    chestnut = rig.mat("Chestnut", "a54f38", 0, .83)
    cream = rig.mat("Buttermilk", "ffddb0", 0, .85)
    hide = blob_y((0, .045, .313), (.206, .318, .21), stone, "Body", n=32, rings=24)
    paint_zone(*hide, cream, lambda v: v.z < .22 or -.12 < v.y + .28*v.x < -.063)
    paint_zone(*hide, chestnut, lambda v: v.z > .26 and (
        (v.y-.14)**2 + (v.z-.46)**2 < .016 or
        (v.y-.265)**2 + (v.z-.32)**2 < .004 or
        (v.y+.02)**2 + (v.z-.35)**2 < .002))
    for side in (-1, 1):
        blob_y((side*.118,.184,.259),(.093,.119,.13),stone,"Body",n=12)
        blob_y((side*.108,-.403,.457),(.058,.046,.048),edge,"Head")
    # Three swept locks and a blaze above the nose.
    for i in (-1,0,1):
        tube([(i*.042,-.32,.62),(i*.045+.016,-.336,.668),
              (i*.05+.041,-.30,.706-.024*abs(i))],
             [.033,.021,.001],chestnut,N=7,bones=["Head"]*3,soft=True)

    # ---- short neck and chubby head -----------------------------------------
    limb(
        [(0, -0.10, 0.385), (0, -0.16, 0.420),
         (0, -0.22, 0.455), (0, -0.275, 0.475)],
        [(0.115, 0.105), (0.110, 0.100),
         (0.100, 0.095), (0.086, 0.086)],
        [{"Body": 0.55, "Neck": 0.45}, {"Body": 0.20, "Neck": 0.80},
         {"Neck": 0.65, "Head": 0.35}, {"Neck": 0.35, "Head": 0.65}],
        stone, n=12,
    )
    face = blob_y((0,-.30,.49),(.18,.17,.155),stone,"Head",n=28,rings=20)
    paint_zone(*face,chestnut,lambda v: v.x < -.038 and v.z > .49 and v.y < -.26)
    paint_zone(*face,cream,lambda v: abs(v.x)<.032 and v.z>.495 and v.y<-.31)

    # ---- flat snout disc, rose front and dark nostrils ----------------------
    blob_y((0, -0.46, 0.455), (0.106, 0.038, 0.090), stone, "Snout",
           n=14, rings=9)
    blob_y((0, -0.488, 0.455), (0.096, 0.030, 0.080), light, "Snout",
           n=12, rings=8)
    for s in (-1.0, 1.0):
        blob_y((s * 0.032, -0.520, 0.456), (0.011, 0.006, 0.019), ink,
               "Snout", n=8, rings=6)

    # ---- big glossy eyes and bright eye glints -------------------------------
    for s in (-1.0, 1.0):
        blob_y((s * 0.095, -0.433, 0.535), (0.031, 0.029, 0.036), ink,
               "Head", n=10, rings=7)
        blob_y((s * 0.101, -0.459, 0.545), (0.0055, 0.0038, 0.0065), ivory,
               "Head", n=6, rings=5)

    # ---- large, floppy triangular ears with rose inner petals ---------------
    for s, side in ((1.0, "L"), (-1.0, "R")):
        ear_blade(
            [(s * 0.115, -0.270, 0.580), (s * 0.175, -0.300, 0.625),
             (s * 0.231, -0.330, 0.622), (s * 0.254, -0.358, 0.545)],
            [(0.018, 0.035), (0.024, 0.052), (0.022, 0.042), (0.008, 0.018)],
            "Ear" + side, stone, edge,
        )

    # ---- four stubby legs and dark cloven hooves ----------------------------
    leg_specs = [
        ("F", -0.13, 0.10, 0.11),
        ("B", 0.18, 0.11, 0.12),
    ]
    for s, side in ((1.0, "L"), (-1.0, "R")):
        for tag, y, root_x, hoof_x in leg_specs:
            limb(
                [(s * root_x, y, 0.300), (s * root_x, y, 0.245),
                 (s * root_x, y, 0.205), (s * root_x, y, 0.165),
                 (s * root_x, y, 0.120), (s * hoof_x, y, 0.070)],
                [(0.030, 0.029), (0.050, 0.048), (0.060, 0.058),
                 (0.058, 0.056), (0.050, 0.048), (0.038, 0.036)],
                [{"Body": 0.35, "Leg" + tag + side: 0.65},
                 "Leg" + tag + side, "Leg" + tag + side,
                 "Leg" + tag + side, "Leg" + tag + side, "Leg" + tag + side],
                stone, n=12,
            )
            for dx in (-0.025, 0.025):
                blob_y((s * hoof_x + dx, y, 0.040), (0.022, 0.050, 0.040),
                       dark, "Hoof" + tag + side, n=8, rings=6)

    # ---- tall, curled pig tail ----------------------------------------------
    tail_points = [
        (0.000, 0.300, 0.400), (0.018, 0.350, 0.420),
        (0.026, 0.400, 0.450), (0.020, 0.430, 0.490),
        (0.000, 0.440, 0.530), (-0.020, 0.410, 0.560),
        (-0.026, 0.370, 0.550), (-0.016, 0.340, 0.520),
        (0.000, 0.350, 0.490),
    ]
    tail_radii = [
        (0.026, 0.024), (0.024, 0.022), (0.022, 0.020),
        (0.019, 0.018), (0.016, 0.015), (0.013, 0.012),
        (0.011, 0.010), (0.009, 0.008), (0.004, 0.003),
    ]
    tail_bones = [
        {"Body": 0.50, "Tail1": 0.50}, "Tail1",
        {"Tail1": 0.50, "Tail2": 0.50}, "Tail2", "Tail2",
        "Tail2", "Tail2", "Tail2", "Tail2",
    ]
    limb(tail_points, tail_radii, tail_bones, light, n=8)

    triangulate_ngons()


def build_deer():
    # ---- skeleton: leggy young buck with a raised white tail --------------
    joint("Root", (0, 0.04, 0.46))
    joint("Body", (0, 0.04, 0.46), "Root")
    joint("Neck", (0, -0.14, 0.56), "Body")
    joint("Head", (0, -0.31, 0.68), "Neck")
    joint("Snout", (0, -0.44, 0.67), "Head")
    joint("EarL", (0.085, -0.30, 0.79), "Head")
    joint("EarR", (-0.085, -0.30, 0.79), "Head")
    joint("Tail1", (0, 0.31, 0.56), "Body")
    joint("Tail2", (0, 0.37, 0.63), "Tail1")
    for s, side in ((1.0, "L"), (-1.0, "R")):
        joint("LegF" + side, (s * 0.10, -0.13, 0.38), "Root")
        joint("LegB" + side, (s * 0.11, 0.20, 0.38), "Root")
        joint("HoofF" + side, (s * 0.105, -0.13, 0.085), "LegF" + side)
        joint("HoofB" + side, (s * 0.115, 0.20, 0.085), "LegB" + side)

    ink, dark, stone, edge, ivory, light = (
        rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light
    )

    # ---- slim barrel body with small cream fawn spots ----------------------
    blob_y(
        (0, 0.04, 0.46), (0.19, 0.30, 0.175), stone, "Body",
        n=24, rings=19,
    )
    for s in (-1.0, 1.0):
        for cy, cz in ((-0.10, 0.53), (0.04, 0.54), (0.16, 0.52)):
            u = (cy - 0.04) / 0.30
            v = (cz - 0.46) / 0.175
            x_surface = 0.19 * max(0.0, 1.0 - u * u - v * v) ** 0.5
            blob_y(
                (s * (x_surface - 0.001), cy, cz),
                (0.006, 0.034, 0.026), edge, "Body", n=10, rings=6,
            )

    # ---- long neck and slender, long-muzzled head --------------------------
    limb(
        [(0, -0.08, 0.490), (0, -0.14, 0.550),
         (0, -0.20, 0.600), (0, -0.26, 0.640),
         (0, -0.31, 0.670)],
        [(0.120, 0.110), (0.110, 0.100), (0.095, 0.088),
         (0.085, 0.080), (0.075, 0.073)],
        [{"Body": 0.65, "Neck": 0.35}, {"Body": 0.25, "Neck": 0.75},
         {"Neck": 0.70, "Head": 0.30}, {"Neck": 0.60, "Head": 0.40},
         {"Neck": 0.35, "Head": 0.65}],
        stone, n=14,
    )
    blob_y((0, -0.34, 0.70), (0.115, 0.145, 0.120), stone, "Head",
           n=18, rings=13)

    # ---- cream muzzle, dark nose leather and nostril dots ------------------
    blob_y((0, -0.478, 0.675), (0.055, 0.078, 0.051), edge, "Snout",
           n=14, rings=9)
    blob_y((0, -0.560, 0.683), (0.031, 0.022, 0.024), dark, "Snout",
           n=12, rings=8)
    for s in (-1.0, 1.0):
        blob_y((s * 0.014, -0.579, 0.691), (0.007, 0.005, 0.011), ink,
               "Snout", n=8, rings=6)

    # ---- large glossy eyes and bright eye glints ---------------------------
    for s in (-1.0, 1.0):
        blob_y((s * 0.082, -0.428, 0.746), (0.022, 0.023, 0.026), ink,
               "Head", n=10, rings=7)
        blob_y((s * 0.088, -0.450, 0.756), (0.0055, 0.0038, 0.0065), ivory,
               "Head", n=6, rings=5)

    # ---- tall, upright ears with pink inner petals --------------------------
    for s, side in ((1.0, "L"), (-1.0, "R")):
        ear_blade(
            [(s * 0.085, -0.300, 0.790), (s * 0.130, -0.305, 0.840),
             (s * 0.170, -0.295, 0.875), (s * 0.200, -0.280, 0.900)],
            [(0.015, 0.030), (0.019, 0.048), (0.017, 0.045), (0.005, 0.013)],
            "Ear" + side, stone, light, inner_scale=0.40, inner_offset=1.10,
        )

    # Broad swept crown with ivory tips and fresh leaves caught in the tines.
    bark = rig.mat("Walnut","78412b",0,.77)
    moss = rig.mat("Spring","92ba41",0,.68)
    for sign in (-1,1):
        def branch(points, radii, colors):
            tube([(sign*x,y,z) for x,y,z in points],radii,colors,N=8,
                 bones=["Head"]*len(points),soft=True)
        branch([(.05,-.318,.782),(.074,-.298,.854),(.148,-.25,.913),
                (.222,-.214,1.016),(.214,-.18,1.114)],
               [.028,.024,.021,.014,.001],[bark,bark,ivory,ivory])
        branch([(.094,-.284,.87),(.096,-.355,.935),(.068,-.38,.995)],
               [.018,.012,.001],[bark,ivory])
        branch([(.15,-.25,.916),(.233,-.283,.957),(.286,-.286,1.018)],
               [.018,.013,.001],[bark,ivory])
        branch([(.205,-.222,.99),(.166,-.25,1.042),(.145,-.232,1.091)],
               [.014,.01,.001],ivory)
        for i in range(2):
            fan_blade((sign*.081,-.31,.861),(sign*(.173-.05*i),-.337,.853+.066*i),
                      .024,"Head",moss)
        branch([(.038,-.451,.769),(.068,-.434,.786),(.102,-.389,.773)],
               [.005,.014,.003],edge)
        for i in range(3):
            tube([(sign*.045,-.26+i*.04,.59-i*.046),(sign*.055,-.29+i*.038,.54-i*.046),
                    (sign*.044,-.277+i*.035,.46-i*.046)],[.043,.038,.002],edge,N=7,bones=["Neck"]*3,soft=True)

    # ---- four long, slender legs and dark cloven hooves ---------------------
    leg_specs = [
        ("F", -0.13, 0.100, 0.105),
        ("B", 0.20, 0.110, 0.115),
    ]
    for s, side in ((1.0, "L"), (-1.0, "R")):
        for tag, y, root_x, hoof_x in leg_specs:
            limb(
                [(s * root_x, y, 0.440), (s * root_x, y, 0.380),
                 (s * root_x, y, 0.310), (s * root_x, y, 0.240),
                 (s * root_x, y, 0.170), (s * hoof_x, y, 0.090),
                 (s * hoof_x, y, 0.055)],
                [(0.028, 0.027), (0.050, 0.048), (0.044, 0.042),
                 (0.036, 0.034), (0.030, 0.028), (0.026, 0.025),
                 (0.025, 0.024)],
                [{"Body": 0.35, "Leg" + tag + side: 0.65},
                 "Leg" + tag + side, "Leg" + tag + side,
                 "Leg" + tag + side, "Leg" + tag + side,
                 "Leg" + tag + side, "Leg" + tag + side],
                stone, n=12,
            )
            for dx in (-0.020, 0.020):
                blob_y((s * hoof_x + dx, y, 0.036),
                       (0.019, 0.042, 0.036), dark, "Hoof" + tag + side,
                       n=8, rings=6)

    # ---- short, fluffy white tail -------------------------------------------
    limb(
        [(0, 0.280, 0.500), (0, 0.305, 0.550),
         (0, 0.325, 0.590), (0, 0.340, 0.620),
         (0, 0.350, 0.645), (0, 0.360, 0.665),
         (0, 0.365, 0.678)],
        [(0.032, 0.038), (0.040, 0.046), (0.045, 0.050),
         (0.045, 0.050), (0.036, 0.042), (0.022, 0.026),
         (0.005, 0.006)],
        [{"Body": 0.40, "Tail1": 0.60}, "Tail1", "Tail1",
         {"Tail1": 0.50, "Tail2": 0.50}, "Tail2", "Tail2", "Tail2"],
        edge, n=14,
    )

    triangulate_ngons()


def build_peacock():
    # ---- skeleton: a proud biped with a fan, crest, wings and a pecking beak -
    joint("Root", (0, 0.03, 0.28))
    joint("Body", (0, 0.03, 0.28), "Root")
    joint("Neck", (0, -0.09, 0.34), "Body")
    joint("Head", (0, -0.22, 0.58), "Neck")
    joint("Beak", (0, -0.32, 0.60), "Head")
    joint("Crest", (0, -0.20, 0.70), "Head")
    joint("WingL", (0.15, 0.04, 0.31), "Body")
    joint("WingR", (-0.15, 0.04, 0.31), "Body")
    joint("TailBase", (0, 0.22, 0.32), "Body")
    joint("TrainL", (0, 0.22, 0.32), "TailBase")
    joint("TrainC", (0, 0.22, 0.32), "TailBase")
    joint("TrainR", (0, 0.22, 0.32), "TailBase")
    joint("LegL", (0.075, 0.06, 0.18), "Root")
    joint("LegR", (-0.075, 0.06, 0.18), "Root")
    joint("FootL", (0.080, 0.025, 0.04), "LegL")
    joint("FootR", (-0.080, 0.025, 0.04), "LegR")

    ink, dark, stone, edge, ivory, light = (
        rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light
    )

    # ---- plump blue barrel, green rump and folded green wings --------------
    blob_y((0, 0.03, 0.28), (0.160, 0.220, 0.150),
           stone, "Body", n=14, rings=11)
    blob_y((0, 0.195, 0.320), (0.105, 0.090, 0.080),
           light, "Body", n=10, rings=7)

    for s, side in ((1.0, "L"), (-1.0, "R")):
        blob_y((s * 0.154, 0.060, 0.310), (0.036, 0.180, 0.110),
               light, "Wing" + side, n=10, rings=8)
        # A single folded-wing bar; cream reads as the peacock's wing stripe.
        blob_y((s * 0.183, 0.040, 0.332), (0.009, 0.112, 0.017),
               edge, "Wing" + side, n=8, rings=6)

    # ---- long blue neck and round head -------------------------------------
    limb(
        [(0, -0.050, 0.320), (0, -0.075, 0.375),
         (0, -0.100, 0.435), (0, -0.145, 0.495),
         (0, -0.195, 0.550), (0, -0.235, 0.575)],
        [(0.085, 0.080), (0.078, 0.073), (0.072, 0.067),
         (0.066, 0.062), (0.060, 0.057), (0.062, 0.058)],
        [{"Body": 0.55, "Neck": 0.45}, {"Body": 0.20, "Neck": 0.80},
         {"Neck": 0.70, "Head": 0.30}, {"Neck": 0.60, "Head": 0.40},
         {"Neck": 0.35, "Head": 0.65}, {"Neck": 0.20, "Head": 0.80}],
        stone, n=12,
    )
    blob_y((0, -0.255, 0.620), (0.085, 0.098, 0.087),
           stone, "Head", n=14, rings=11)

    # ---- white eye patches, glossy eyes, nostrils and a short grey beak ----
    for s in (-1.0, 1.0):
        blob_y((s * 0.060, -0.299, 0.664), (0.034, 0.011, 0.031),
               edge, "Head", n=10, rings=6)
        blob_y((s * 0.052, -0.321, 0.615), (0.026, 0.009, 0.022),
               edge, "Head", n=10, rings=6)
        blob_y((s * 0.070, -0.300, 0.657), (0.022, 0.019, 0.024),
               ink, "Head", n=10, rings=7)
        blob_y((s * 0.075, -0.320, 0.668), (0.005, 0.003, 0.006),
               ivory, "Head", n=6, rings=5)

    tube(
        [(0, -0.335, 0.601), (0, -0.365, 0.596),
         (0, -0.395, 0.590), (0, -0.420, 0.584)],
        [(0.026, 0.021), (0.020, 0.017), (0.012, 0.010), (0.004, 0.003)],
        ivory, N=8, bones=["Beak"] * 4, soft=True,
    )

    # ---- five-stalk head crest with little green fan tips -------------------
    for i in range(-2, 3):
        x = i * 0.018
        limb(
            [(x, -0.205, 0.702), (x * 1.35, -0.170, 0.752),
             (x * 1.90, -0.140, 0.790), (x * 2.10, -0.130, 0.815)],
            [(0.0045, 0.0045), (0.0038, 0.0038), (0.0028, 0.0028),
             (0.0015, 0.0015)],
            ["Crest"] * 4, ivory, n=5,
        )
        fan_blade((x * 2.14, -0.132, 0.802),
                  (x * 2.66, -0.106, 0.864),
                  0.022, "Crest", light, n=10)

    # Two staggered trains with eye rings on both faces for the overhead camera.
    jade = rig.mat("Jade","1eb185",.22,.37)
    for row, count in enumerate([6,4]):
        for i in range(-count,count+1):
            bone = "TrainL" if i<0 else ("TrainR" if i>0 else "TrainC")
            a = radians(i*73/count)
            length = (.825 if not row else .56) - .12*abs(i)/count
            root = V((i*.009,.207,.307))
            tip = V((length*sin(a),.432-.14*row+.012*abs(i),.307+length*cos(a)))
            fan_blade(root,tip,.086,bone,light if (i+row)%2 else jade,n=10)
            for side in (-1,1):
                shift = V((0,side*.012,0))
                tube([root+shift,root.lerp(tip,.77)+shift],[.006,.002],
                     ivory,N=5,bones=[bone]*2)
            # Tilt the single double-sided eye disc to match the feather's rake.
            center = root.lerp(tip,.79)
            start = len(rig.verts)
            fan_eyespot(center,(.061,.068),bone,ivory,stone,ink,thickness=.026,n=12)
            slope = (tip.y-root.y)/length
            for v in rig.verts[start:]:
                v.y += slope*((v.x-center.x)*sin(a)+(v.z-center.z)*cos(a))

    # ---- two grey legs and splayed, three-toed feet -------------------------
    for s, side in ((1.0, "L"), (-1.0, "R")):
        limb(
            [(s * 0.075, 0.060, 0.185), (s * 0.080, 0.050, 0.130),
             (s * 0.085, 0.035, 0.070), (s * 0.085, 0.025, 0.040)],
            [(0.035, 0.033), (0.028, 0.026),
             (0.022, 0.020), (0.020, 0.018)],
            [{"Body": 0.25, "Leg" + side: 0.75},
             "Leg" + side, "Leg" + side, "Leg" + side],
            dark, n=8,
        )
        perch_foot(s * 0.085, "Foot" + side, dark)

    triangulate_ngons()


def build_wolf():
    # ---- skeleton: compact four-legged wolf with a jaw and four big paws ----
    joint("Root", (0, 0.04, 0.40))
    joint("Body", (0, 0.04, 0.40), "Root")
    joint("Neck", (0, -0.11, 0.46), "Body")
    joint("Head", (0, -0.285, 0.60), "Neck")
    joint("Jaw", (0, -0.385, 0.538), "Head")
    joint("EarL", (0.085, -0.275, 0.690), "Head")
    joint("EarR", (-0.085, -0.275, 0.690), "Head")
    joint("Tail1", (0, 0.27, 0.45), "Body")
    joint("Tail2", (0, 0.36, 0.50), "Tail1")
    for s, side in ((1.0, "L"), (-1.0, "R")):
        joint("LegF" + side, (s * 0.105, -0.130, 0.350), "Root")
        joint("LegB" + side, (s * 0.115, 0.200, 0.350), "Root")
        joint("PawF" + side, (s * 0.105, -0.155, 0.060), "LegF" + side)
        joint("PawB" + side, (s * 0.115, 0.225, 0.060), "LegB" + side)

    ink, dark, stone, edge, ivory, light = (
        rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light
    )

    # ---- broad gray barrel with a cream underside ---------------------------
    body_start, body_end = blob_y(
        (0, 0.04, 0.40), (0.17, 0.26, 0.16), stone, "Body",
        n=32, rings=25,
    )
    paint_zone(body_start, body_end, edge, lambda c: c.z < 0.315)

    # ---- short, thick neck --------------------------------------------------
    tube(
        [(0, -0.06, 0.445), (0, -0.11, 0.485),
         (0, -0.17, 0.525), (0, -0.23, 0.565),
         (0, -0.285, 0.590)],
        [(0.118, 0.105), (0.112, 0.100), (0.102, 0.094),
         (0.092, 0.087), (0.082, 0.082)],
        stone, N=14,
        bones=[{"Body": 0.65, "Neck": 0.35}, {"Body": 0.25, "Neck": 0.75},
               {"Neck": 0.65, "Head": 0.35}, {"Neck": 0.35, "Head": 0.65},
               {"Neck": 0.20, "Head": 0.80}],
        soft=True,
    )

    # ---- big, round head with a broad cream muzzle --------------------------
    blob_y((0, -0.285, 0.60), (0.14, 0.15, 0.135), stone, "Head",
           n=24, rings=17)
    muzzle_start = len(rig.faces)
    tube(
        [(0, -0.390, 0.585), (0, -0.430, 0.582),
         (0, -0.468, 0.579), (0, -0.505, 0.576),
         (0, -0.535, 0.573), (0, -0.555, 0.569)],
        [(0.065, 0.054), (0.076, 0.056), (0.070, 0.052),
         (0.055, 0.043), (0.032, 0.027), (0.014, 0.012)],
        stone, N=14, bones=["Head"] * 6, soft=True,
    )
    muzzle_range = (muzzle_start, len(rig.faces))

    # ---- lower jaw, dark mouth bands and a small rose tongue ----------------
    jaw_start = len(rig.faces)
    tube(
        [(0, -0.385, 0.541), (0, -0.422, 0.542),
         (0, -0.458, 0.544), (0, -0.492, 0.545),
         (0, -0.522, 0.546), (0, -0.540, 0.546)],
        [(0.040, 0.026), (0.054, 0.032), (0.057, 0.033),
         (0.047, 0.028), (0.030, 0.020), (0.012, 0.010)],
        edge, N=12, bones=["Jaw"] * 6, soft=True,
    )
    jaw_range = (jaw_start, len(rig.faces))
    paint_zone(muzzle_range[0], muzzle_range[1], ink,
               lambda c: c.z < 0.558 and abs(c.x) < 0.078 and c.y < -0.395)
    paint_zone(jaw_range[0], jaw_range[1], ink,
               lambda c: c.z > 0.548 and c.y < -0.405)

    # ---- glossy eyes, glints and a dark, soft nose --------------------------
    for s in (-1.0, 1.0):
        blob_y((s * 0.072, -0.410, 0.648), (0.028, 0.022, 0.031), ink,
               "Head", n=10, rings=7)
        blob_y((s * 0.078, -0.430, 0.660), (0.006, 0.0038, 0.007), ivory,
               "Head", n=6, rings=5)
    blob_y((0, -0.568, 0.580), (0.028, 0.023, 0.022), ink, "Head",
           n=12, rings=8)

    # Layered winter ruff, copper eyes, swept brows and exposed canines.
    amber = rig.mat("Amber","ec9d24",.15,.25)
    for sign in (-1,1):
        for i in range(4):
            z=.637-.044*i
            tube([(sign*.086,-.323,z),(sign*.146,-.31,z-.025),
                  (sign*(.222-.012*i),-.241,z-.084)],
                 [.053,.053,.001],stone if i==0 else edge,N=7,bones=["Head"]*3)
            tube([(sign*.067,-.183,z-.051),(sign*.124,-.153,z-.115),
                  (sign*(.20-.009*i),-.11,z-.205)],
                 [.081,.076,.002],dark if i<2 else stone,N=7,bones=["Neck"]*3)
        tube([(sign*.026,-.426,.657),(sign*.075,-.407,.687),(sign*.127,-.348,.689)],
             [.008,.022,.003],dark,N=8,bones=["Head"]*3)
        blob_y((sign*.072,-.428,.646),(.021,.009,.021),amber,"Head")
        blob_y((sign*.072,-.436,.647),(.012,.006,.016),ink,"Head")
        blob_y((sign*.078,-.442,.658),(.005,.003,.005),ivory,"Head",n=6,rings=5)
        tube([(sign*.048,-.49,.572),(sign*.051,-.494,.546),(sign*.046,-.485,.512)],
             [.014,.011,.001],ivory,N=7,bones=["Head"]*3)
    for i in range(-2,3):
        tube([(i*.032,-.28,.434),(i*.042,-.266,.36),(i*.043,-.232,.196+.055*abs(i))],
             [.042,.051,.001],edge,N=7,bones=["Body"]*3)

    # ---- tall, dark ears with rose inner petals -----------------------------
    for s, side in ((1.0, "L"), (-1.0, "R")):
        ear_blade(
            [(s * 0.078, -0.272, 0.692), (s * 0.093, -0.267, 0.734),
             (s * 0.108, -0.258, 0.770), (s * 0.120, -0.248, 0.798)],
            [(0.021, 0.044), (0.025, 0.050), (0.018, 0.030), (0.003, 0.009)],
            "Ear" + side, [stone, stone, dark, dark], light, n=10,
            inner_scale=0.18, inner_offset=1.02,
        )

    # ---- soft cream chest bib ---------------------------------------------
    blob_y((0, -0.170, 0.375), (0.105, 0.058, 0.090), edge, "Body",
           n=14, rings=9)


    # ---- four sturdy legs, charcoal socks and broad three-toed paws ---------
    leg_specs = [
        ("F", -0.130, 0.105, -0.155),
        ("B", 0.200, 0.115, 0.225),
    ]
    for s, side in ((1.0, "L"), (-1.0, "R")):
        for tag, hip_y, root_x, paw_y in leg_specs:
            if tag == "F":
                ys = [hip_y, hip_y + 0.008, hip_y + 0.004,
                      paw_y + 0.010, paw_y + 0.004, paw_y]
            else:
                ys = [hip_y, hip_y + 0.015, hip_y + 0.043,
                      hip_y + 0.045, hip_y + 0.024, paw_y]
            tube(
                [(s * root_x, y, z) for y, z in zip(
                    ys, (0.390, 0.335, 0.270, 0.190, 0.120, 0.075))],
                [(0.024, 0.024), (0.078, 0.076), (0.064, 0.062),
                 (0.050, 0.048), (0.042, 0.040), (0.035, 0.034)],
                [stone, stone, stone, stone, dark, dark], N=10,
                bones=[{"Body": 0.65, "Leg" + tag + side: 0.35},
                       {"Body": 0.35, "Leg" + tag + side: 0.65},
                       "Leg" + tag + side, "Leg" + tag + side,
                       "Leg" + tag + side, "Leg" + tag + side],
                soft=True,
            )
            wolf_paw(s * root_x, paw_y, "Paw" + tag + side, dark)

    # ---- big, bushy, upward-curving tail with a charcoal tip ----------------
    tail_points = [
        (0, 0.270, 0.445), (0, 0.325, 0.450), (0, 0.375, 0.462),
        (0, 0.420, 0.485), (0, 0.458, 0.520), (0, 0.490, 0.555),
        (0, 0.515, 0.585), (0, 0.530, 0.605),
    ]
    tail_radii = [
        (0.055, 0.055), (0.070, 0.070), (0.080, 0.080),
        (0.082, 0.080), (0.075, 0.073), (0.060, 0.058),
        (0.040, 0.039), (0.004, 0.004),
    ]
    tail_bones = [
        {"Body": 0.40, "Tail1": 0.60}, "Tail1", "Tail1",
        {"Tail1": 0.50, "Tail2": 0.50}, "Tail2", "Tail2",
        "Tail2", "Tail2",
    ]
    tube(tail_points, tail_radii,
         [stone, stone, stone, stone, dark, dark, dark, dark],
         N=14, bones=tail_bones, soft=True)

    # Soft felt-like shading suits this round pup; keep the paw silhouette and
    # mouth shapes but let the surface read as one continuous coat.
    rig.smooth[:] = [True] * len(rig.smooth)
    triangulate_ngons()


def build_bear():
    """Build the shared Meadow Bear body at adult scale, then scale the variant.

    The adult and Mama Bear use the same heavy barrel-and-round-ear silhouette;
    the cub is the same friendly shape at around half size. Mama is the largest
    and warmest of the three; the cub is the honey-brown juvenile.
    """
    variant = rig.key
    scale = {"bear": 1.0, "mama_bear": 1.10, "bear_cub": 0.46}.get(variant, 1.0)

    # ---- skeleton: low barrel body, short neck and four heavy legs ----------
    joint("Root", (0, 0.06, 0.72))
    joint("Body", (0, 0.06, 0.72), "Root")
    joint("Neck", (0, -0.29, 0.81), "Body")
    joint("Head", (0, -0.47, 1.00), "Neck")
    joint("Jaw", (0, -0.64, 0.88), "Head")
    joint("EarL", (0.235, -0.34, 1.14), "Head")
    joint("EarR", (-0.235, -0.34, 1.14), "Head")
    joint("Tail1", (0, 0.51, 0.74), "Body")
    joint("Tail2", (0, 0.61, 0.76), "Tail1")
    for s, side in ((1.0, "L"), (-1.0, "R")):
        joint("LegF" + side, (s * 0.21, -0.20, 0.57), "Root")
        joint("LegB" + side, (s * 0.23, 0.33, 0.57), "Root")
        joint("PawF" + side, (s * 0.21, -0.24, 0.095), "LegF" + side)
        joint("PawB" + side, (s * 0.23, 0.37, 0.095), "LegB" + side)

    ink, dark, stone, edge, ivory, light = (
        rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light
    )

    # ---- broad brown barrel --------------------------------------------------
    body_start, body_end = blob_y(
        (0, 0.06, 0.72), (0.35, 0.48, 0.34), stone, "Body",
        n=34, rings=27,
    )

    # ---- thick, short neck blending into the huge round head ----------------
    tube(
        [(0, -0.18, 0.820), (0, -0.25, 0.860),
         (0, -0.33, 0.900), (0, -0.42, 0.940),
         (0, -0.47, 0.960)],
        [(0.220, 0.190), (0.270, 0.230),
         (0.255, 0.220), (0.215, 0.190),
         (0.170, 0.150)],
        stone, N=16,
        bones=[{"Body": 0.65, "Neck": 0.35}, {"Body": 0.40, "Neck": 0.60},
               {"Neck": 0.85, "Head": 0.15}, {"Neck": 0.55, "Head": 0.45},
               {"Neck": 0.15, "Head": 0.85}],
        soft=True,
    )

    # ---- round head, brown muzzle and closed cream lower jaw ----------------
    blob_y((0, -0.47, 1.00), (0.30, 0.29, 0.27), stone, "Head",
           n=32, rings=23)
    muzzle_start = len(rig.faces)
    tube(
        [(0, -0.630, 0.955), (0, -0.680, 0.950),
         (0, -0.730, 0.945), (0, -0.780, 0.940),
         (0, -0.820, 0.936), (0, -0.850, 0.933)],
        [(0.125, 0.102), (0.145, 0.108), (0.136, 0.103),
         (0.112, 0.090), (0.084, 0.072), (0.047, 0.042)],
        stone, N=16, bones=["Head"] * 6, soft=True,
    )
    muzzle_range = (muzzle_start, len(rig.faces))
    jaw_start = len(rig.faces)
    tube(
        [(0, -0.620, 0.872), (0, -0.670, 0.870),
         (0, -0.720, 0.869), (0, -0.770, 0.870),
         (0, -0.810, 0.872), (0, -0.840, 0.874)],
        [(0.068, 0.034), (0.094, 0.043), (0.108, 0.043),
         (0.094, 0.038), (0.066, 0.029), (0.034, 0.018)],
        edge, N=14, bones=["Jaw"] * 6, soft=True,
    )
    jaw_range = (jaw_start, len(rig.faces))
    paint_zone(muzzle_range[0], muzzle_range[1], ink,
               lambda c: c.z < 0.905 and abs(c.x) < 0.135 and c.y < -0.640)
    paint_zone(jaw_range[0], jaw_range[1], ink,
               lambda c: c.z > 0.887 and c.y < -0.650)

    # ---- glossy eyes, glints and a big soft charcoal nose -------------------
    for s in (-1.0, 1.0):
        blob_y((s * 0.145, -0.695, 1.060), (0.045, 0.038, 0.050), ink,
               "Head", n=14, rings=9)
        blob_y((s * 0.155, -0.724, 1.073), (0.010, 0.0065, 0.011), ivory,
               "Head", n=8, rings=5)
    blob_y((0, -0.890, 0.945), (0.066, 0.050, 0.047), ink, "Head",
           n=16, rings=10)

    # ---- round bear ears with warm pink inside ------------------------------
    for s, side in ((1.0, "L"), (-1.0, "R")):
        blob_y((s * 0.235, -0.350, 1.210), (0.095, 0.045, 0.105), stone,
               "Ear" + side, n=20, rings=12)
        blob_y((s * 0.238, -0.378, 1.210), (0.060, 0.026, 0.068), light,
               "Ear" + side, n=16, rings=10)

    # ---- four stocky legs with dark socks and broad four-toed paws ----------
    leg_specs = [
        ("F", -0.20, 0.21, -0.24),
        ("B", 0.33, 0.23, 0.37),
    ]
    for s, side in ((1.0, "L"), (-1.0, "R")):
        for tag, hip_y, x, paw_y in leg_specs:
            if tag == "F":
                ys = [hip_y, hip_y, hip_y, hip_y, paw_y, paw_y, paw_y]
            else:
                ys = [hip_y, hip_y, hip_y + 0.005, hip_y + 0.015,
                      hip_y + 0.030, paw_y, paw_y]
            tube(
                [(s * x, y, z) for y, z in zip(
                    ys, (0.70, 0.64, 0.57, 0.45, 0.31, 0.17, 0.10))],
                [(0.045, 0.045), (0.115, 0.110), (0.145, 0.140),
                 (0.125, 0.120), (0.095, 0.090), (0.075, 0.073),
                 (0.065, 0.063)],
                [stone, stone, stone, stone, stone, dark, dark], N=14,
                bones=[{"Body": 0.65, "Leg" + tag + side: 0.35},
                       {"Body": 0.45, "Leg" + tag + side: 0.55},
                       {"Body": 0.30, "Leg" + tag + side: 0.70},
                       "Leg" + tag + side, "Leg" + tag + side,
                       "Leg" + tag + side, "Leg" + tag + side],
                soft=True,
            )
            bear_paw(s * x, paw_y, "Paw" + tag + side, dark, edge)

    # ---- short, round, dark-tipped bobtail ----------------------------------
    tail_points = [
        (0, 0.50, 0.74), (0, 0.55, 0.74),
        (0, 0.60, 0.74), (0, 0.64, 0.74),
    ]
    tail_radii = [
        (0.070, 0.070), (0.085, 0.085),
        (0.070, 0.070), (0.028, 0.028),
    ]
    tail_bones = [
        {"Body": 0.40, "Tail1": 0.60}, "Tail1",
        {"Tail1": 0.50, "Tail2": 0.50}, "Tail2",
    ]
    tube(tail_points, tail_radii, [stone, stone, stone, dark],
         N=16, bones=tail_bones, soft=True)

    rig.smooth[:] = [True] * len(rig.smooth)
    triangulate_ngons()

    if scale != 1.0:
        rig.verts[:] = [v * scale for v in rig.verts]
        rig.joints = {name: (p * scale, parent)
                      for name, (p, parent) in rig.joints.items()}


def build_elephant():
    """Build an African bush elephant family from one adult bull base.

    Papa is the unscaled base. Mama is the same animal at 0.86 with shorter
    tusks, slightly smaller ears and a shorter trunk. The calf is 0.35 scale
    with relatively larger ears, a short trunk and small milk tusks. All three
    share the complete 22-bone rig (including four trunk bones and three tail
    bones) and the packed elephant-hide textures.
    """
    variant = rig.key
    scale, tusk_scale, ear_scale, trunk_scale = {
        "papa_elephant": (1.00, 1.00, 1.00, 1.00),
        "mama_elephant": (0.86, 0.62, 0.93, 0.96),
        "elephant_calf": (0.35, 0.28, 1.25, 0.76),
    }[variant]

    # ---- skeleton -----------------------------------------------------------
    base_y, base_z = -2.55, 2.02
    trunk_def = [
        (-2.55, 2.02, 0.325, 0.290),
        (-2.58, 1.80, 0.320, 0.285),
        (-2.62, 1.58, 0.312, 0.278),
        (-2.68, 1.36, 0.302, 0.268),
        (-2.75, 1.14, 0.290, 0.255),
        (-2.84, 0.93, 0.275, 0.242),
        (-2.96, 0.74, 0.255, 0.224),
        (-3.11, 0.59, 0.235, 0.205),
        (-3.29, 0.49, 0.210, 0.185),
        (-3.49, 0.42, 0.165, 0.145),
    ]
    # Turn the tip up into a scoop. The calf carries a tighter curl.
    curl = .89 if variant=="elephant_calf" else (.37 if variant=="papa_elephant" else .62)
    trunk_def = [(y-.28*(i/9)**3, z+curl*(i/9)**6, rx, rz)
                 for i,(y,z,rx,rz) in enumerate(trunk_def)]
    def trunk_at(t):
        u = max(0.0, min(1.0, t)) * (len(trunk_def) - 1)
        i = min(int(u), len(trunk_def) - 2)
        f = u - i
        y0, z0, x0, r0 = trunk_def[i]
        y1, z1, x1, r1 = trunk_def[i + 1]
        y, z, rx, rz = (y0 + (y1 - y0) * f, z0 + (z1 - z0) * f,
                         x0 + (x1 - x0) * f, r0 + (r1 - r0) * f)
        return (0.0, base_y + (y - base_y) * trunk_scale,
                base_z + (z - base_z) * trunk_scale, rx, rz)

    # Nineteen rings give the trunk enough lengthwise resolution for real
    # annular wrinkles; the bone chain still uses only four pivots.
    trunk_samples = [trunk_at(i / 18.0) for i in range(19)]
    trunk_pts = [(x, y, z) for x, y, z, _, _ in trunk_samples]
    trunk_radii = [
        (rx * (1.0 + 0.060 * sin(tau * 8.0 * i / 18.0)),
         rz * (1.0 + 0.060 * sin(tau * 8.0 * i / 18.0)))
        for i, (_, _, _, rx, rz) in enumerate(trunk_samples)
    ]
    trunk_bones = [
        {"Head": 0.35, "Trunk1": 0.65}, {"Head": 0.15, "Trunk1": 0.85},
        {"Head": 0.05, "Trunk1": 0.95}, "Trunk1",
        {"Trunk1": 0.80, "Trunk2": 0.20}, {"Trunk1": 0.55, "Trunk2": 0.45},
        {"Trunk1": 0.30, "Trunk2": 0.70}, {"Trunk1": 0.12, "Trunk2": 0.88},
        "Trunk2", {"Trunk2": 0.80, "Trunk3": 0.20},
        {"Trunk2": 0.55, "Trunk3": 0.45}, {"Trunk2": 0.30, "Trunk3": 0.70},
        {"Trunk2": 0.12, "Trunk3": 0.88}, "Trunk3",
        {"Trunk3": 0.80, "Trunk4": 0.20}, {"Trunk3": 0.55, "Trunk4": 0.45},
        {"Trunk3": 0.30, "Trunk4": 0.70}, {"Trunk3": 0.10, "Trunk4": 0.90},
        "Trunk4",
    ]

    joint("Root", (0, 0.25, 2.08))
    joint("Body", (0, 0.25, 2.08), "Root")
    joint("Neck", (0, -1.32, 2.27), "Body")
    joint("Head", (0, -1.95, 2.35), "Neck")
    joint("Jaw", (0, -2.40, 1.92), "Head")
    joint("EarL", (0.62, -2.08, 2.52), "Head")
    joint("EarR", (-0.62, -2.08, 2.52), "Head")
    joint("Trunk1", trunk_pts[0], "Head")
    joint("Trunk2", trunk_pts[6], "Trunk1")
    joint("Trunk3", trunk_pts[10], "Trunk2")
    joint("Trunk4", trunk_pts[14], "Trunk3")
    joint("Tail1", (0, 1.86, 2.02), "Body")
    joint("Tail2", (0, 2.20, 1.74), "Tail1")
    joint("Tail3", (0, 2.44, 1.34), "Tail2")
    for s, side in ((1.0, "L"), (-1.0, "R")):
        joint("LegF" + side, (s * 0.58, -1.05, 1.80), "Root")
        joint("LegB" + side, (s * 0.55, 1.20, 1.75), "Root")
        joint("PawF" + side, (s * 0.58, -1.05, 0.24), "LegF" + side)
        joint("PawB" + side, (s * 0.55, 1.20, 0.24), "LegB" + side)

    ink, dark, stone, edge, ivory, light = (
        rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light
    )

    # ---- torso: a deep, high-shouldered barrel with a sloping back ----------
    body_spec = [
        (1.95, 1.72, 0.18, 0.20), (1.82, 1.80, 0.52, 0.50),
        (1.55, 1.86, 0.80, 0.62), (1.10, 1.93, 0.94, 0.72),
        (0.50, 2.01, 0.99, 0.78), (-0.10, 2.08, 1.00, 0.83),
        (-0.60, 2.12, 0.98, 0.86), (-1.05, 2.16, 0.92, 0.84),
        (-1.40, 2.20, 0.76, 0.70), (-1.64, 2.22, 0.40, 0.38),
    ]
    tube(
        [(0, y, z) for y, z, _, _ in body_spec],
        [(rx, rz) for _, _, rx, rz in body_spec],
        stone, N=36, bones=["Body"] * len(body_spec), soft=True,
    )

    # A short, thick elephant neck bridges the high shoulders and the head.
    # Elephants have almost no visible neck; this loft keeps that transition
    # soft instead of leaving a ball-on-barrel seam behind the ears.
    tube(
        [(0, -1.05, 2.20), (0, -1.30, 2.25), (0, -1.55, 2.30),
         (0, -1.78, 2.34), (0, -1.92, 2.36)],
        [(0.88, 0.78), (0.82, 0.76), (0.72, 0.70),
         (0.60, 0.64), (0.50, 0.58)],
        stone, N=28,
        bones=[{"Body": 0.65, "Neck": 0.35}, {"Body": 0.25, "Neck": 0.75},
               {"Neck": 0.75, "Head": 0.25}, {"Neck": 0.35, "Head": 0.65},
               {"Neck": 0.10, "Head": 0.90}],
        soft=True,
    )

    # ---- domed head, cheek masses, eyes and the short elephant mouth --------
    blob_y((0, -1.95, 2.36), (0.74, 0.82, 0.78), stone, "Head",
           n=40, rings=31)
    calf = variant=="elephant_calf"
    bull = variant=="papa_elephant"
    for s in (-1.0, 1.0):
        # Tusk socket and cheek mass, kept low and broad so the head reads as
        # an elephant rather than a round bear.
        blob_y((s * 0.38, -2.38, 2.02), (0.17, 0.20, 0.19), stone, "Head",
               n=20, rings=13)
        blob_y((s * 0.600, -2.400, 2.500), (.105,.091,.115) if calf else (.079,.073,.085), ink,
               "Head", n=16, rings=10)
        blob_y((s*.618,-2.481 if calf else -2.463,2.528), (.022,.014,.025), ivory,
               "Head", n=10, rings=6)
        # Upper eyelid skin fold over the small dark eye.
        tube(
            [(s*.47,-2.546,2.54 if bull else 2.61), (s*.59,-2.419,2.63),
             (s*.65,-2.30,2.59)],
            [(.037,.03),(.065,.048),(.022,.016)],
            stone, N=12, bones=["Head"] * 3, soft=True,
        )

    # Lower lip / chin under the trunk base. The trunk hides most of it in
    # profile, but it gives the mouth volume when the jaw opens.
    tube(
        [(0, -2.30, 1.94), (0, -2.48, 1.85), (0, -2.62, 1.79)],
        [(0.30, 0.12), (0.27, 0.11), (0.18, 0.075)],
        stone, N=22, bones=["Jaw"] * 3, soft=True,
    )
    blob_y((0, -2.56, 1.815), (0.17, 0.105, 0.032), ink, "Jaw",
           n=16, rings=9)

    # ---- large swept fan ears -------------------------------------------------
    for s, side in ((1.0, "L"), (-1.0, "R")):
        root = (s * 0.62, -2.08, 2.52)
        elephant_ear(s, root, ear_scale, "Ear" + side, stone, light,
                     thickness=0.060)

    # ---- multi-segment trunk, with two African trunk fingers ----------------
    tube(trunk_pts, trunk_radii, stone, N=24, bones=trunk_bones, soft=True)
    tip_y, tip_z = trunk_pts[-1][1], trunk_pts[-1][2]
    for s in (-1.0, 1.0):
        tube(
            [(s * 0.040, tip_y + 0.020, tip_z + 0.028),
             (s * 0.046, tip_y - 0.028, tip_z - 0.006),
             (s * 0.049, tip_y - 0.070, tip_z - 0.042)],
            [(0.050, 0.046), (0.034, 0.031), (0.010, 0.009)],
            stone, N=12, bones=["Trunk4"] * 3, soft=True,
        )
        blob_y((s * 0.024, tip_y - 0.004, tip_z + 0.002),
               (0.017, 0.012, 0.027), ink, "Trunk4", n=10, rings=6)

    # ---- long, curved ivory tusks --------------------------------------------
    tusk_def = [
        (0.34, -2.52, 2.03, 0.090), (0.38, -2.82, 2.00, 0.088),
        (0.41, -3.12, 1.96, 0.078), (0.43, -3.40, 1.97, 0.066),
        (0.435, -3.65, 2.04, 0.048), (0.425, -3.86, 2.16, 0.012),
    ]
    for s in (-1.0, 1.0):
        if calf:
            continue
        tusk_pts, tusk_radii = [], []
        for bx, by, bz, br in tusk_def:
            tusk_pts.append((
                s * (bx + (abs(by)-2.52)*(.23 if bull else .06)),
                base_y + (by - base_y) * tusk_scale,
                base_z + (bz - base_z) * tusk_scale + (.22 if bull else 0)*max(0,-by-3.32)**2*4,
            ))
            tusk_radii.append(br*(1.42 if bull else .84))
        # A short skin collar over the first few centimetres of tusk hides
        # the tube's cut root and makes the tusk read as emerging from a lip.
        socket_pts = [
            tusk_pts[0],
            (tusk_pts[0][0] + s * 0.012, tusk_pts[0][1] - 0.055,
             tusk_pts[0][2] - 0.008),
            (tusk_pts[0][0] + s * 0.024, tusk_pts[0][1] - 0.105,
             tusk_pts[0][2] - 0.015),
        ]
        tube(socket_pts, [(0.112, 0.108), (0.103, 0.099), (0.078, 0.075)],
             stone, N=16, bones=["Head"] * 3, soft=True)
        tube(tusk_pts, tusk_radii, ivory, N=16,
             bones=["Head"] * len(tusk_pts), soft=True)

    # Family markings follow the head and articulated trunk.
    gold = rig.mat("Ochre","ffb744",.12,.51)
    if calf:
        for i in (-1,0,1):
            tube([(i*.13,-2.13,3.04),(i*.155,-2.12,3.20),
                  (i*.19+.10,-1.96,3.39-.08*abs(i))],
                 [.117,.086,.005],dark,N=8,bones=["Head"]*3,soft=True)
        for side in (-1,1):
            for i in range(3):
                blob_y((side*(.45+i*.042),-2.612+i*.045,2.36-.04*(i%2)),
                       (.032,.025,.029),ivory,"Head",n=7,rings=5)
    elif bull:
        # Split sun crest, with tapered ochre strokes tracing the brow.
        for side in (-1,1):
            for i in range(2):
                tube([(0,-2.773+i*.036,2.36+.19*i),
                      (side*.212,-2.731+i*.065,2.45+.19*i),
                      (side*.442,-2.58+i*.10,2.59+.19*i)],
                     [.05,.046,.009],gold if i==0 else ivory,N=6,bones=["Head"]*3)
        blob_y((0,-2.683,2.731),(.094,.058,.134),gold,"Head",n=6,rings=5,soft=False)
    else:
        blossom = rig.mat("Wild hibiscus","ed587e",0,.61)
        leaf = rig.mat("Meadow sage","478d70",0,.67)
        for i in range(-3,4):
            x=i*.174
            y=-1.95-.82*sqrt(1-(x/.74)**2-(.414/.78)**2)
            z=2.774
            tube([(x,y,z),(x+.043,y+.09,z+.12),(x+.133,y+.21,z+.225)],
                 [.026,.089,.004],leaf,N=6,bones=["Head"]*3)
            for k in range(5):
                a=k*tau/5+i
                blob_y((x+.073*cos(a),y-.036,z+.073*sin(a)),(.06,.046,.06),
                       blossom if i%2 else ivory,"Head",n=7,rings=5)
            blob_y((x,y-.08,z),(.054,.045,.054),gold,"Head",n=7,rings=5)
    # ---- four columnar legs and broad nailed feet ----------------------------
    leg_specs = [
        ("F", -1.05, 0.58, 4), ("B", 1.20, 0.55, 3),
    ]
    for s, side in ((1.0, "L"), (-1.0, "R")):
        for tag, hip_y, x, nails in leg_specs:
            zs = (1.80, 1.64, 1.44, 1.24, 1.02, 0.80, 0.58, 0.40,
                  0.30, 0.22, 0.15, 0.09, 0.03, 0.0)
            # Rounded shoulder, offset knee, ankle folds and a wide weight-bearing pad.
            breadth = 1.30 if bull else (1.34 if calf else 1.17)
            profile = (.26,.34,.36,.33,.278,.303,.263,.236,.249,.29,.298,.288,.287,.271)
            radii = [(r*breadth,r*breadth*.98) for r in profile]
            bend = -.085 if tag=="F" else .13
            tube(
                [(s*x,hip_y+bend*sin(pi*z/1.8)**2,z) for z in zs], radii, stone, N=20,
                bones=[{"Body": 0.50, "Leg" + tag + side: 0.50},
                       {"Body": 0.20, "Leg" + tag + side: 0.80}]
                      + ["Leg" + tag + side] * 8
                      + [{"Leg" + tag + side: 0.70, "Paw" + tag + side: 0.30},
                         {"Leg" + tag + side: 0.30, "Paw" + tag + side: 0.70},
                         "Paw" + tag + side, "Paw" + tag + side],
                soft=True,
            )
            # The end cap is the last face tube() emits; make it the dark
            # sole instead of leaving a separate floating pad island.
            rig.ids[-1] = dark
            elephant_foot(s * x, hip_y, "Paw" + tag + side,
                          edge, nails=nails, size=breadth)

    # ---- long tail with a dark switch ---------------------------------------
    tail_pts = [
        (0, 1.82, 2.02), (0, 1.98, 1.96), (0, 2.14, 1.84),
        (0, 2.30, 1.63), (0, 2.43, 1.38), (0, 2.53, 1.10),
        (0, 2.60, 0.84), (0, 2.64, 0.63), (0, 2.66, 0.48),
    ]
    tail_radii = [(0.090, 0.090), (0.080, 0.080), (0.070, 0.070),
                  (0.060, 0.060), (0.050, 0.050), (0.040, 0.040),
                  (0.033, 0.033), (0.027, 0.027), (0.018, 0.018)]
    tail_bones = [
        "Tail1", "Tail1", {"Tail1": 0.45, "Tail2": 0.55}, "Tail2",
        {"Tail2": 0.45, "Tail3": 0.55}, "Tail3", "Tail3", "Tail3", "Tail3",
    ]
    tube(tail_pts, tail_radii, stone, N=14, bones=tail_bones, soft=True)
    tube(
        [(0, 2.645, 0.52), (0, 2.67, 0.44), (0, 2.69, 0.32)],
        [(0.048, 0.048), (0.056, 0.056), (0.014, 0.014)],
        dark, N=14, bones=["Tail3"] * 3, soft=True,
    )

    rig.smooth[:] = [True] * len(rig.smooth)
    triangulate_ngons()

    if scale != 1.0:
        rig.verts[:] = [v * scale for v in rig.verts]
        rig.joints = {name: (p * scale, parent)
                      for name, (p, parent) in rig.joints.items()}


def ground_model():
    """Put the lowest vertex exactly on z=0; shifts bones with the mesh."""
    mn = min(v.z for v in rig.verts)
    if abs(mn) > 1e-7:
        d = -mn
        rig.verts[:] = [V((v.x, v.y, v.z + d)) for v in rig.verts]
        rig.joints = {n: (p + V((0, 0, d)), parent)
                      for n, (p, parent) in rig.joints.items()}
    return mn


def clamp(x):
    return max(0.0, min(1.0, x))


def smoothstep(a, b, x):
    u = clamp((x - a) / (b - a))
    return u * u * (3.0 - 2.0 * u)


def animate(pose, w, wave, pace, fall, hurt, ready, hit, bob):
    clip = rig.clip

    # Key the complete skeleton in every clip. That keeps Godot's one-shot
    # clips from leaving stale bone poses when it switches back to idle.
    for b in MOLE_BONES:
        pose(b)

    if clip == "Idle":
        breath = sin(2.0 * w)
        sniff_env = 0.5 + 0.5 * sin(2.0 * w - 0.8)
        sniff = sniff_env * sin(6.0 * w)
        look = sin(w - 0.35)
        pose("Body", up=0.0065 * breath, x=0.35 * breath, y=0.55 * sin(w + 0.2))
        pose("Head", x=-0.9 * breath - 1.1 * sniff, y=0.8 * sin(w - 0.9),
             z=4.0 * look + 0.8 * sniff)
        pose("Snout", x=2.2 * sniff, y=1.2 * sniff_env * sin(5.0 * w + 0.4))
        pose("Jaw", x=0.6 * breath)
        pose("EarL", x=-3.0 * breath, y=-4.0 * sin(w - 0.95) - 2.0 * sniff)
        pose("EarR", x=-3.0 * breath, y=4.0 * sin(w - 0.95) + 2.0 * sniff)
        pose("Tail1", x=3.0 + 2.5 * sin(w - 0.5), z=7.0 * sin(w - 0.8))
        pose("Tail2", x=2.0 * sin(2.0 * w - 0.3), z=10.0 * sin(w - 1.25))

    elif clip in ("Walk", "Run"):
        fast = clip == "Run"
        amp = 27.0 if fast else 18.0
        lift = 0.032 if fast else 0.020
        # A rigid leg rotating back pushes the flat paw down into the floor;
        # this offset keeps that foot just above the ground plane.
        comp = 0.028 if fast else 0.020
        roll = 5.5 if fast else 4.0
        bob_body = (0.022 if fast else 0.012) * cos(2.0 * w)
        s = sin(w)
        pose("Body", up=bob_body + (0.010 if fast else 0.0),
             x=(4.5 if fast else 1.5) + 1.0 * cos(2.0 * w),
             y=roll * s)
        pose("Head", x=(-2.5 if fast else 1.0) + (2.8 if fast else 2.0) * cos(2.0 * w),
             z=-2.0 * s)
        pose("Snout", x=(2.5 if fast else 0.8) * cos(2.0 * w))
        pose("Jaw", x=(1.5 if fast else 0.6) * cos(2.0 * w))
        pose("EarL", x=-5.0 * s * (0.7 if not fast else 1.0),
             y=-3.5 * cos(2.0 * w) - 3.0 * s)
        pose("EarR", x=-5.0 * s * (0.7 if not fast else 1.0),
             y=3.5 * cos(2.0 * w) - 3.0 * s)
        fl, fr, bl, br = -amp * s, amp * s, amp * s, -amp * s
        pose("LegFL", x=fl, up=lift * max(0.0, s) + comp * max(0.0, -s))
        pose("LegBR", x=br, up=lift * max(0.0, s) + comp * max(0.0, -s))
        pose("LegFR", x=fr, up=lift * max(0.0, -s) + comp * max(0.0, s))
        pose("LegBL", x=bl, up=lift * max(0.0, -s) + comp * max(0.0, s))
        # Counter-rotate the paws so feet stay flat instead of hinging with
        # the single-bone leg swing.
        pose("PawFL", x=-fl)
        pose("PawFR", x=-fr)
        pose("PawBL", x=-bl)
        pose("PawBR", x=-br)
        pose("Tail1", x=4.0 + (4.0 if fast else 2.0) * cos(2.0 * w),
             z=12.0 * sin(w - 0.75) * (0.8 if fast else 1.0))
        pose("Tail2", x=3.0 * sin(2.0 * w),
             z=(16.0 if not fast else 11.0) * sin(w - 1.25))

    elif clip == "Attack":
        # A defensive nip: wind up, hold the mouth open, then a short
        # head-first snap and recoil. The open mouth is held explicitly and
        # snaps shut just before the head reaches its lunge peak.
        t = rig.t
        gape = smoothstep(0.02, 0.20, t) * (1.0 - smoothstep(0.48, 0.58, t))
        lunge = -0.040 * ready + 0.100 * hit
        root_x = 2.0 * ready - 2.5 * hit
        legf_x = -3.0 * ready + 2.0 * hit
        pose("Root", x=root_x, up=0.016 * hit, forward=lunge)
        pose("Body", x=-2.0 * ready + 5.0 * hit,
             up=0.018 * ready - 0.008 * hit)
        pose("Head", x=-13.0 * ready + 20.0 * hit, y=1.5 * ready - 1.5 * hit)
        pose("Snout", x=-4.0 * ready + 4.0 * hit)
        pose("Jaw", x=26.0 * gape)
        pose("EarL", x=-8.0 * ready - 4.0 * hit, y=-6.0 * ready - 2.0 * hit)
        pose("EarR", x=-8.0 * ready - 4.0 * hit, y=6.0 * ready + 2.0 * hit)
        pose("LegFL", x=legf_x, up=0.008 * ready * (1.0 - hit))
        pose("LegFR", x=legf_x, up=0.008 * ready * (1.0 - hit))
        pose("PawFL", x=-(root_x + legf_x))
        pose("PawFR", x=-(root_x + legf_x))
        pose("PawBL", x=-root_x)
        pose("PawBR", x=-root_x)
        pose("Tail1", x=10.0 * ready - 5.0 * hit,
             z=2.0 * ready - 1.0 * hit)
        pose("Tail2", x=6.0 * ready - 4.0 * hit)

    elif clip == "Hit":
        root_x = 2.0 * hurt
        legf_x = 4.0 * hurt
        pose("Root", x=root_x, up=0.003 * hurt, forward=-0.045 * hurt)
        pose("Body", x=-7.0 * hurt, up=0.004 * hurt)
        pose("Head", x=-14.0 * hurt, y=3.0 * hurt)
        pose("Snout", x=-4.0 * hurt)
        pose("Jaw", x=5.0 * hurt)
        pose("EarL", x=-11.0 * hurt, y=-6.0 * hurt)
        pose("EarR", x=-11.0 * hurt, y=6.0 * hurt)
        pose("LegFL", x=legf_x, up=0.010 * hurt)
        pose("LegFR", x=legf_x, up=0.010 * hurt)
        pose("PawFL", x=-(root_x + legf_x))
        pose("PawFR", x=-(root_x + legf_x))
        pose("PawBL", x=-root_x)
        pose("PawBR", x=-root_x)
        pose("Tail1", x=-7.0 * hurt)
        pose("Tail2", x=-5.0 * hurt)

    elif clip == "Death":
        # Stagger, topple onto the left flank, then settle. The end pose is
        # deliberately held; Death is a one-shot.
        flop = smoothstep(0.16, 0.60, rig.t)
        settle = smoothstep(0.60, 0.86, rig.t)
        jolt = sin(pi * smoothstep(0.0, 0.26, rig.t))
        bounce = sin(pi * smoothstep(0.60, 0.84, rig.t))
        twitch = sin(2.0 * pi * smoothstep(0.74, 0.92, rig.t)) * \
                 (1.0 - smoothstep(0.86, 1.0, rig.t))
        pose("Root",
             x=2.0 * jolt + 5.0 * flop,
             y=84.0 * flop - 4.0 * bounce,
             z=5.0 * flop,
             up=0.028 * jolt - 0.075 * settle + 0.160 * sin(pi * flop),
             forward=0.025 * jolt + 0.035 * flop)
        pose("Body", x=-4.0 * jolt + 9.0 * flop, y=-8.0 * flop,
             up=0.008 * jolt)
        pose("Head", x=-11.0 * jolt + 16.0 * flop, y=14.0 * flop,
             z=-20.0 * flop)
        pose("Snout", x=4.0 * jolt + 5.0 * flop)
        pose("Jaw", x=8.0 * flop)
        pose("EarL", x=-8.0 * jolt - 16.0 * flop, y=-10.0 * flop)
        pose("EarR", x=-8.0 * jolt - 16.0 * flop, y=10.0 * flop)
        pose("LegFL", x=-12.0 * jolt + 22.0 * flop + 4.0 * twitch,
             y=58.0 * flop, up=0.014 * jolt + 0.012 * flop)
        pose("LegFR", x=-12.0 * jolt + 18.0 * flop - 3.0 * twitch,
             y=8.0 * flop, up=0.014 * jolt + 0.010 * flop)
        pose("LegBL", x=9.0 * flop, y=50.0 * flop)
        pose("LegBR", x=9.0 * flop, y=5.0 * flop)
        pose("Tail1", x=-18.0 * flop + 14.0 * bounce, z=-8.0 * flop)
        pose("Tail2", x=-13.0 * flop, z=-6.0 * flop)


def animate_duck(pose, w, wave, pace, fall, hurt, ready, hit, bob):
    clip = rig.clip
    t = rig.t

    # Key the whole skeleton in every clip so one-shots never leave stale bones.
    for b in DUCK_BONES:
        pose(b)

    if clip == "Idle":
        breath = sin(2.0 * w)
        look = sin(w - 0.35)
        peck = sin(w - 0.25)
        pose("Body", up=0.0045 * breath, x=0.4 * breath,
             y=1.1 * sin(w + 0.2))
        pose("Neck", x=2.0 * peck + 0.6 * breath,
             y=0.5 * sin(w - 0.5), z=1.0 * look)
        pose("Head", x=-1.4 * peck - 0.3 * breath,
             y=0.9 * sin(w - 0.8), z=4.2 * look)
        pose("Bill", x=0.4 * breath)
        pose("Jaw", x=0.5 * breath)
        pose("WingL", y=-2.0 * breath, z=1.0 * sin(w - 0.4))
        pose("WingR", y=2.0 * breath, z=-1.0 * sin(w - 0.4))
        pose("Tail1", x=2.0 + 2.0 * sin(w - 0.5), z=5.0 * sin(w - 0.8))
        pose("Tail2", x=1.5 * sin(2.0 * w - 0.3),
             z=7.5 * sin(w - 1.25))

    elif clip in ("Walk", "Run"):
        fast = clip == "Run"
        amp = 22.0 if fast else 15.0
        lift = 0.026 if fast else 0.016
        comp = 0.022 if fast else 0.015
        roll = 6.5 if fast else 4.5
        bob_body = (0.015 if fast else 0.007) * cos(2.0 * w)
        s = sin(w)
        wing = (8.0 if fast else 3.0) + (2.5 if fast else 1.2) * cos(2.0 * w)
        pose("Body", up=bob_body + (0.006 if fast else 0.0),
             x=(3.5 if fast else 1.2) + 1.0 * cos(2.0 * w),
             y=roll * s)
        pose("Neck", x=(0.5 if fast else 0.4) + 1.8 * cos(2.0 * w),
             y=-0.4 * roll * s, z=-1.5 * s)
        pose("Head", x=(-1.5 if fast else 0.5) + 1.6 * cos(2.0 * w),
             y=-0.5 * roll * s, z=-2.0 * s)
        pose("Bill", x=(1.5 if fast else 0.6) * cos(2.0 * w))
        pose("Jaw", x=(1.0 if fast else 0.4) * cos(2.0 * w))
        pose("WingL", y=-wing, z=2.0 * s)
        pose("WingR", y=wing, z=-2.0 * s)
        ll, lr = -amp * s, amp * s
        pose("LegL", x=ll, up=lift * max(0.0, s) + comp * max(0.0, -s))
        pose("LegR", x=lr, up=lift * max(0.0, -s) + comp * max(0.0, s))
        # Keep the broad webbed feet flat through the alternating step.
        pose("FootL", x=-ll)
        pose("FootR", x=-lr)
        pose("Tail1", x=3.0 + (3.0 if fast else 1.5) * cos(2.0 * w),
             z=9.0 * sin(w - 0.75) * (0.8 if fast else 1.0))
        pose("Tail2", x=2.0 * sin(2.0 * w),
             z=(12.0 if not fast else 8.0) * sin(w - 1.25))

    elif clip == "Attack":
        # A startled duck: back off with the bill open and wings out, then a
        # short head-first nip. The bill snaps shut just before the hit peak.
        gape = smoothstep(0.02, 0.20, t) * (1.0 - smoothstep(0.48, 0.58, t))
        lunge = -0.030 * ready + 0.085 * hit
        root_x = 1.5 * ready - 2.0 * hit
        legx = -2.0 * ready + 1.5 * hit
        wing_flare = 18.0 * ready + 8.0 * hit
        pose("Root", x=root_x, up=0.012 * hit, forward=lunge)
        pose("Body", x=-2.0 * ready + 4.0 * hit,
             up=0.010 * ready - 0.006 * hit)
        pose("Neck", x=-10.0 * ready + 18.0 * hit, y=1.0 * ready - 1.0 * hit)
        pose("Head", x=-8.0 * ready + 12.0 * hit, y=1.5 * ready - 1.5 * hit)
        pose("Bill", x=-9.0 * gape - 2.0 * ready + 3.0 * hit)
        pose("Jaw", x=25.0 * gape + 2.0 * ready - 1.0 * hit)
        pose("WingL", y=-wing_flare, z=4.0 * ready)
        pose("WingR", y=wing_flare, z=-4.0 * ready)
        pose("LegL", x=legx, up=0.008 * ready * (1.0 - hit))
        pose("LegR", x=legx, up=0.008 * ready * (1.0 - hit))
        pose("FootL", x=-(root_x + legx))
        pose("FootR", x=-(root_x + legx))
        pose("Tail1", x=8.0 * ready - 4.0 * hit,
             z=2.0 * ready - 1.0 * hit)
        pose("Tail2", x=5.0 * ready - 3.0 * hit)

    elif clip == "Hit":
        root_x = 1.5 * hurt
        legx = 3.0 * hurt
        pose("Root", x=root_x, up=0.004 * hurt, forward=-0.035 * hurt)
        pose("Body", x=-5.0 * hurt, up=0.004 * hurt)
        pose("Neck", x=-7.0 * hurt, y=2.0 * hurt)
        pose("Head", x=-11.0 * hurt, y=3.0 * hurt)
        pose("Bill", x=-4.0 * hurt)
        pose("Jaw", x=5.0 * hurt)
        pose("WingL", y=-12.0 * hurt, z=3.0 * hurt)
        pose("WingR", y=12.0 * hurt, z=-3.0 * hurt)
        pose("LegL", x=legx, up=0.008 * hurt)
        pose("LegR", x=legx, up=0.008 * hurt)
        pose("FootL", x=-(root_x + legx))
        pose("FootR", x=-(root_x + legx))
        pose("Tail1", x=-6.0 * hurt, z=3.0 * hurt)
        pose("Tail2", x=-4.0 * hurt)

    elif clip == "Death":
        # A short stagger, a sideways flop with wings out, then a settle.
        flop = smoothstep(0.16, 0.60, t)
        settle = smoothstep(0.60, 0.86, t)
        jolt = sin(pi * smoothstep(0.0, 0.26, t))
        bounce = sin(pi * smoothstep(0.60, 0.84, t))
        twitch = sin(2.0 * pi * smoothstep(0.74, 0.92, t)) * \
                 (1.0 - smoothstep(0.86, 1.0, t))
        # The down-side wing is pinned under the body late in the fall; this
        # tuck keeps its tip from clipping through the ground.
        tuck = smoothstep(0.30, 0.70, t)
        pose("Root",
             x=2.0 * jolt + 4.0 * flop,
             y=82.0 * flop - 4.0 * bounce,
             z=4.0 * flop,
             up=0.025 * jolt - 0.0616 * settle + 0.150 * sin(pi * flop),
             forward=0.020 * jolt + 0.030 * flop)
        pose("Body", x=-3.0 * jolt + 7.0 * flop, y=-6.0 * flop,
             up=0.006 * jolt)
        pose("Neck", x=-6.0 * jolt + 8.0 * flop, y=8.0 * flop)
        pose("Head", x=-8.0 * jolt + 12.0 * flop, y=10.0 * flop,
             z=-15.0 * flop)
        pose("Bill", x=3.0 * flop)
        pose("Jaw", x=12.0 * flop + 3.0 * twitch)
        pose("WingL", x=-4.0 * jolt - 8.0 * flop,
             y=-26.0 * flop - 6.0 * bounce - 120.0 * tuck, z=6.0 * flop)
        pose("WingR", x=-4.0 * jolt - 8.0 * flop,
             y=26.0 * flop + 6.0 * bounce, z=-6.0 * flop)
        pose("LegL", x=4.0 * jolt - 8.0 * flop + 2.0 * twitch,
             y=48.0 * flop, up=0.015 * jolt + 0.020 * flop)
        pose("LegR", x=4.0 * jolt - 10.0 * flop - 2.0 * twitch,
             y=-28.0 * flop, up=0.015 * jolt + 0.025 * flop)
        pose("FootL", x=14.0 * flop, y=-18.0 * flop)
        pose("FootR", x=18.0 * flop, y=10.0 * flop)
        pose("Tail1", x=-14.0 * flop + 10.0 * bounce, z=-7.0 * flop)
        pose("Tail2", x=-10.0 * flop, z=-5.0 * flop)


def animate_bee(pose, w, wave, pace, fall, hurt, ready, hit, bob):
    clip = rig.clip
    t = rig.t

    # Key the whole skeleton in every clip so one-shots never leave stale bones.
    for b in BEE_BONES:
        pose(b)

    def flappers(fore, hind, fore_sweep=0.0, hind_sweep=0.0):
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Wing" + side, y=s * fore, z=s * fore_sweep)
            pose("Hind" + side, y=s * hind, z=s * hind_sweep)

    def dangle(base, swing, lift=0.0):
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("LegF" + side, x=base + swing * sin(w), up=lift)
            pose("LegM" + side, x=base + swing * sin(w - 0.35), up=lift)
            pose("LegB" + side, x=base + swing * sin(w - 0.70), up=lift)

    if clip == "Idle":
        look = sin(w - 0.4)
        buzz = sin(19.0 * w)
        buzz_h = sin(19.0 * w - 0.45)
        pose("Root", x=1.4 * sin(w - 0.3), y=2.2 * sin(w + 0.3),
             z=1.2 * sin(w - 0.7), up=0.120 + 0.016 * sin(w))
        pose("Body", x=1.6 * sin(w - 0.2), y=0.9 * sin(w + 0.5),
             up=0.005 * sin(2.0 * w))
        pose("Head", x=-1.4 * sin(w - 0.35), y=0.8 * sin(w - 0.9),
             z=4.5 * look)
        pose("Abdomen", x=2.5 * sin(w - 0.5), y=1.6 * sin(w + 0.2),
             z=3.0 * sin(w - 0.8))
        pose("Stinger", x=1.5 * sin(w - 0.2))
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Antenna" + side, x=4.0 * sin(w + s * 0.35),
                 y=s * 3.0 * sin(w - 0.4), z=s * 3.0 * sin(w - 0.9))
        flappers(6.0 + 24.0 * buzz, 5.0 + 21.0 * buzz_h,
                 2.0 * sin(w - 0.5), 2.0 * sin(w - 0.8))
        dangle(4.0, 2.5, lift=0.008)

    elif clip in ("Walk", "Run"):
        fast = clip == "Run"
        n = 7 if fast else 9
        buzz = sin(n * w)
        buzz_h = sin(n * w - 0.40)
        lean = 13.0 if fast else 7.0
        base_up = 0.142 if fast else 0.124
        pose("Root", x=lean + (2.0 if fast else 1.2) * sin(2.0 * w),
             y=(4.2 if fast else 3.0) * sin(w),
             z=(1.0 if fast else 0.6) * sin(w - 0.4),
             up=base_up + (0.014 if fast else 0.010) * sin(w))
        pose("Body",
             x=(2.0 if fast else 1.0) + 0.8 * cos(2.0 * w),
             y=0.8 * sin(w + 0.3),
             up=(0.006 if fast else 0.004) * cos(2.0 * w))
        pose("Head",
             x=-(lean * 0.42) + (0.8 if fast else 0.5) * cos(2.0 * w),
             y=-0.5 * sin(w + 0.3), z=-1.5 * sin(w - 0.5))
        pose("Abdomen",
             x=lean * 0.20 + (2.5 if fast else 1.5) * sin(2.0 * w - 0.4),
             y=0.8 * sin(w + 0.3), z=(4.0 if fast else 2.5) * sin(w - 0.8))
        pose("Stinger", x=(1.5 if fast else 1.0) * sin(2.0 * w - 0.5))
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Antenna" + side,
                 x=-(5.0 if fast else 3.0) + 2.0 * sin(w + s * 0.2),
                 y=s * (2.5 if fast else 1.8) * sin(w - 0.5))
        flappers((11.0 if fast else 7.0) + (25.0 if fast else 22.0) * buzz,
                 (9.0 if fast else 6.0) + (21.0 if fast else 19.0) * buzz_h,
                 (3.0 if fast else 2.0) * sin(w - 0.5),
                 (3.0 if fast else 2.0) * sin(w - 0.8))
        dangle(26.0 if fast else 17.0, 4.0 if fast else 3.0,
               lift=0.015 if fast else 0.010)

    elif clip == "Attack":
        # Rear up and lift the abdomen as a warning, then curl it under and
        # snap the stinger forward.  The abdomen takes most of the strike.
        buzz = sin(5.0 * w)
        buzz_h = sin(5.0 * w - 0.40)
        pose("Root", x=-10.0 * ready + 8.0 * hit,
             y=5.0 * ready - 3.0 * hit, z=2.0 * ready - 2.0 * hit,
             up=0.120 + 0.025 * ready + 0.100 * hit,
             forward=-0.025 * ready + 0.065 * hit)
        pose("Body", x=5.0 * ready - 6.0 * hit,
             up=0.006 * ready - 0.004 * hit)
        pose("Head", x=-7.0 * ready + 8.0 * hit,
             y=1.5 * ready - 1.5 * hit, z=2.0 * ready - 2.0 * hit)
        pose("Abdomen", x=18.0 * ready - 110.0 * hit,
             y=2.0 * ready - 2.0 * hit, z=4.0 * ready - 4.0 * hit)
        pose("Stinger", x=-8.0 * ready - 58.0 * hit)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Antenna" + side, x=-8.0 * ready + 7.0 * hit,
                 y=s * (3.0 * ready + 2.0 * hit))
            pose("LegF" + side, x=24.0 * ready + 16.0 * hit,
                 up=0.026 * ready + 0.015 * hit)
            pose("LegM" + side, x=24.0 * ready + 16.0 * hit,
                 up=0.026 * ready + 0.015 * hit)
            pose("LegB" + side, x=24.0 * ready + 16.0 * hit,
                 up=0.026 * ready + 0.015 * hit)
        flare = -14.0 * ready - 26.0 * hit
        flappers(7.0 + 22.0 * buzz + flare,
                 6.0 + 19.0 * buzz_h + 0.85 * flare,
                 3.0 * ready - 2.0 * hit, 2.0 * ready - 2.0 * hit)

    elif clip == "Hit":
        buzz = sin(4.0 * w)
        buzz_h = sin(4.0 * w - 0.40)
        pose("Root", x=-5.0 * hurt, y=4.0 * hurt, z=-3.0 * hurt,
             up=0.120 + 0.025 * hurt, forward=-0.030 * hurt)
        pose("Body", x=4.0 * hurt, y=1.5 * hurt, up=0.005 * hurt)
        pose("Head", x=-8.0 * hurt, y=2.0 * hurt, z=-4.0 * hurt)
        pose("Abdomen", x=-14.0 * hurt, y=2.0 * hurt, z=-3.0 * hurt)
        pose("Stinger", x=-9.0 * hurt)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Antenna" + side, x=9.0 * hurt, y=s * 4.0 * hurt)
            pose("LegF" + side, x=18.0 * hurt + 3.0 * sin(w), up=0.010 * hurt)
            pose("LegM" + side, x=16.0 * hurt + 3.0 * sin(w - 0.4),
                 up=0.010 * hurt)
            pose("LegB" + side, x=14.0 * hurt + 3.0 * sin(w - 0.8),
                 up=0.010 * hurt)
        flappers(7.0 + 22.0 * buzz + 16.0 * hurt,
                 6.0 + 19.0 * buzz_h + 14.0 * hurt,
                 3.0 * hurt, 2.0 * hurt)

    elif clip == "Death":
        # Wings stop, the bumblebee drops, rolls onto one side and settles.
        flop = smoothstep(0.10, 0.62, t)
        settle = smoothstep(0.62, 0.90, t)
        jolt = sin(pi * smoothstep(0.0, 0.25, t))
        bounce = sin(pi * smoothstep(0.62, 0.84, t))
        twitch = sin(2.0 * pi * smoothstep(0.72, 0.92, t)) * \
                 (1.0 - smoothstep(0.86, 1.0, t))
        live = 1.0 - smoothstep(0.10, 0.55, t)
        buzz = sin(4.0 * w) * live
        tuck = smoothstep(0.30, 0.75, t)
        pose("Root", x=2.0 * jolt + 4.0 * flop,
             y=78.0 * flop - 3.0 * bounce, z=4.0 * flop,
             up=0.120 * (1.0 - fall) + 0.020 * jolt + 0.035 * bounce - 0.079 * settle,
             forward=0.020 * jolt + 0.030 * flop)
        pose("Body", x=-3.0 * jolt + 6.0 * flop, y=-6.0 * flop,
             up=0.006 * jolt)
        pose("Head", x=-6.0 * jolt + 8.0 * flop, y=8.0 * flop,
             z=-12.0 * flop)
        pose("Abdomen", x=-4.0 * jolt - 8.0 * flop, y=4.0 * flop,
             z=-5.0 * flop)
        pose("Stinger", x=-4.0 * flop)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Antenna" + side, x=-8.0 * jolt + 16.0 * flop,
                 y=s * 10.0 * flop)
            pose("LegF" + side, x=4.0 * jolt + 10.0 * flop + 2.0 * twitch,
                 y=s * 52.0 * flop, up=0.010 * jolt + 0.018 * flop)
            pose("LegM" + side, x=4.0 * jolt + 12.0 * flop - 2.0 * twitch,
                 y=s * 56.0 * flop, up=0.010 * jolt + 0.020 * flop)
            pose("LegB" + side, x=4.0 * jolt + 8.0 * flop,
                 y=s * 50.0 * flop, up=0.010 * jolt + 0.022 * flop)
        fore = 6.0 + 20.0 * buzz - 8.0 * flop
        hind = 5.0 + 17.0 * buzz - 6.0 * flop
        # The downside pair is folded late so its tips clear the floor.
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Wing" + side, x=-4.0 * flop,
                 y=s * fore - (108.0 * tuck if s > 0 else 0.0),
                 z=s * 4.0 * flop)
            pose("Hind" + side, x=-4.0 * flop,
                 y=s * hind - (96.0 * tuck if s > 0 else 0.0),
                 z=s * 4.0 * flop)


def animate_lamb(pose, w, wave, pace, fall, hurt, ready, hit, bob):
    clip = rig.clip
    t = rig.t

    # Key the whole skeleton in every clip so one-shots never leave stale bones.
    for b in LAMB_BONES:
        pose(b)

    if clip == "Idle":
        breath = sin(2.0 * w)
        look = sin(w - 0.35)
        pose("Body", up=0.0040 * breath, x=0.35 * breath,
             y=0.9 * sin(w + 0.2))
        pose("Neck", x=1.2 * sin(w - 0.25) + 0.4 * breath,
             y=0.4 * sin(w - 0.5), z=0.8 * look)
        pose("Head", x=-1.8 * sin(w - 0.25) - 0.3 * breath,
             y=0.7 * sin(w - 0.8), z=3.6 * look)
        pose("EarL", x=2.5 * sin(w - 0.75), y=-2.0 * sin(w - 0.55),
             z=1.0 * sin(w - 0.4))
        pose("EarR", x=2.5 * sin(w - 0.95), y=2.0 * sin(w - 0.55),
             z=-1.0 * sin(w - 0.4))
        pose("Tail1", x=2.0 + 2.0 * sin(w - 0.5), z=6.0 * sin(w - 0.8))
        pose("Tail2", x=1.5 * sin(2.0 * w - 0.3), z=8.0 * sin(w - 1.25))

    elif clip in ("Walk", "Run"):
        fast = clip == "Run"
        s = sin(w)
        if fast:
            # A bouncy lamb bound: front pair and hind pair alternate.
            amp = 29.0
            lift = 0.036
            comp = 0.0
            roll = 4.2
            pose("Root", up=-0.19 * (1.0 - cos(radians(amp * s))))
            pose("Body", up=0.018 * cos(2.0 * w) + 0.010,
                 x=3.2 + 1.1 * cos(2.0 * w), y=roll * s)
            pose("Neck", x=2.0 + 2.2 * cos(2.0 * w),
                 y=-0.35 * roll * s, z=-1.5 * s)
            pose("Head", x=-1.0 + 2.0 * cos(2.0 * w),
                 y=-0.45 * roll * s, z=-2.2 * s)
            pose("EarL", x=-7.0 * s,
                 y=-4.0 * cos(2.0 * w) - 4.0 * s, z=-1.5 * s)
            pose("EarR", x=-7.0 * s,
                 y=4.0 * cos(2.0 * w) - 4.0 * s, z=1.5 * s)
            front = -amp * s
            hind = amp * s
            front_up = lift * max(0.0, s) + comp * max(0.0, -s)
            hind_up = lift * max(0.0, -s) + comp * max(0.0, s)
            for side in ("L", "R"):
                pose("LegF" + side, x=front, up=front_up)
                pose("LegB" + side, x=hind, up=hind_up)
                pose("HoofF" + side, x=-front)
                pose("HoofB" + side, x=-hind)
            pose("Tail1", x=5.0 + 4.0 * cos(2.0 * w),
                 z=12.0 * sin(w - 0.75))
            pose("Tail2", x=3.0 * sin(2.0 * w), z=15.0 * sin(w - 1.25))
        else:
            amp = 20.0
            lift = 0.026
            comp = 0.0
            roll = 3.2
            pose("Root", up=-0.19 * (1.0 - cos(radians(amp * s))))
            pose("Body", up=0.010 * cos(2.0 * w) + 0.004,
                 x=1.4 + 0.7 * cos(2.0 * w), y=roll * s)
            pose("Neck", x=-1.0 + 1.4 * cos(2.0 * w),
                 y=-0.25 * roll * s, z=-0.8 * s)
            pose("Head", x=1.0 + 1.5 * cos(2.0 * w),
                 y=-0.35 * roll * s, z=-1.2 * s)
            pose("EarL", x=-4.5 * s,
                 y=-2.5 * cos(2.0 * w) - 1.5 * s, z=-0.8 * s)
            pose("EarR", x=-4.5 * s,
                 y=2.5 * cos(2.0 * w) - 1.5 * s, z=0.8 * s)
            fl, fr, bl, br = -amp * s, amp * s, amp * s, -amp * s
            pose("LegFL", x=fl,
                 up=lift * max(0.0, s) + comp * max(0.0, -s))
            pose("LegBR", x=br,
                 up=lift * max(0.0, s) + comp * max(0.0, -s))
            pose("LegFR", x=fr,
                 up=lift * max(0.0, -s) + comp * max(0.0, s))
            pose("LegBL", x=bl,
                 up=lift * max(0.0, -s) + comp * max(0.0, s))
            pose("HoofFL", x=-fl)
            pose("HoofFR", x=-fr)
            pose("HoofBL", x=-bl)
            pose("HoofBR", x=-br)
            pose("Tail1", x=3.0 + 2.5 * cos(2.0 * w),
                 z=8.0 * sin(w - 0.75))
            pose("Tail2", x=2.0 * sin(2.0 * w),
                 z=11.0 * sin(w - 1.25))

    elif clip == "Attack":
        # A headstrong little headbutt: lower the head and rock back, then
        # spring forward while the horns meet the target.
        lunge = -0.040 * ready + 0.105 * hit
        root_x = 2.0 * ready - 2.5 * hit
        legx = -3.0 * ready + 2.0 * hit
        pose("Root", x=root_x, up=0.006 * max(ready, hit), forward=lunge)
        pose("Body", x=-6.0 * ready + 9.0 * hit,
             up=0.012 * ready - 0.006 * hit)
        pose("Neck", x=-10.0 * ready + 16.0 * hit,
             y=1.0 * ready - 1.0 * hit)
        pose("Head", x=-9.0 * ready + 14.0 * hit,
             y=1.5 * ready - 1.5 * hit, z=1.0 * ready - 1.0 * hit)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Ear" + side, x=-8.0 * ready - 4.0 * hit,
                 y=s * (6.0 * ready + 3.0 * hit))
        pose("LegFL", x=legx)
        pose("LegFR", x=legx)
        pose("LegBL", x=legx)
        pose("LegBR", x=legx)
        pose("HoofFL", x=-(root_x + legx))
        pose("HoofFR", x=-(root_x + legx))
        pose("HoofBL", x=-root_x)
        pose("HoofBR", x=-root_x)
        pose("Tail1", x=8.0 * ready - 4.0 * hit,
             z=3.0 * ready - 2.0 * hit)
        pose("Tail2", x=5.0 * ready - 3.0 * hit)

    elif clip == "Hit":
        root_x = 1.5 * hurt
        legx = 3.0 * hurt
        pose("Root", x=root_x, up=0.004 * hurt, forward=-0.035 * hurt)
        pose("Body", x=-6.0 * hurt, up=0.004 * hurt)
        pose("Neck", x=-6.0 * hurt, y=2.0 * hurt)
        pose("Head", x=-10.0 * hurt, y=3.0 * hurt, z=-2.0 * hurt)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Ear" + side, x=-10.0 * hurt, y=s * 8.0 * hurt)
        pose("LegFL", x=legx)
        pose("LegFR", x=legx)
        pose("LegBL", x=legx)
        pose("LegBR", x=legx)
        pose("HoofFL", x=-(root_x + legx))
        pose("HoofFR", x=-(root_x + legx))
        pose("HoofBL", x=-root_x)
        pose("HoofBR", x=-root_x)
        pose("Tail1", x=-6.0 * hurt, z=3.0 * hurt)
        pose("Tail2", x=-4.0 * hurt)

    elif clip == "Death":
        # Stagger, fold the legs and topple onto one side, then settle.
        flop = smoothstep(0.14, 0.62, t)
        settle = smoothstep(0.62, 0.90, t)
        jolt = sin(pi * smoothstep(0.0, 0.26, t))
        bounce = sin(pi * smoothstep(0.62, 0.84, t))
        twitch = sin(2.0 * pi * smoothstep(0.74, 0.92, t)) * \
                 (1.0 - smoothstep(0.86, 1.0, t))
        tuck = smoothstep(0.25, 0.70, t)
        pose("Root",
             x=2.0 * jolt + 4.0 * flop,
             y=78.0 * flop - 4.0 * bounce,
             z=4.0 * flop,
             up=0.025 * jolt - 0.090 * settle + 0.150 * sin(pi * flop),
             forward=0.020 * jolt + 0.030 * flop)
        pose("Body", x=-3.0 * jolt + 8.0 * flop, y=-6.0 * flop,
             up=0.006 * jolt)
        pose("Neck", x=-6.0 * jolt + 8.0 * flop, y=8.0 * flop)
        pose("Head", x=-8.0 * jolt + 12.0 * flop, y=10.0 * flop,
             z=-15.0 * flop)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            ear_y = 55.0 if side == "L" else -9.0
            pose("Ear" + side, x=-8.0 * jolt - 16.0 * flop,
                 y=ear_y * flop)
        pose("LegFL", x=-8.0 * flop + 3.0 * twitch,
             y=52.0 * flop - 8.0 * tuck, up=0.012 * jolt + 0.015 * flop)
        pose("LegFR", x=-6.0 * flop - 3.0 * twitch,
             y=8.0 * flop, up=0.012 * jolt + 0.015 * flop)
        pose("LegBL", x=9.0 * flop,
             y=48.0 * flop - 6.0 * tuck, up=0.010 * jolt + 0.018 * flop)
        pose("LegBR", x=9.0 * flop,
             y=6.0 * flop, up=0.010 * jolt + 0.018 * flop)
        pose("HoofFL", x=16.0 * flop, y=-18.0 * flop)
        pose("HoofFR", x=18.0 * flop, y=10.0 * flop)
        pose("HoofBL", x=16.0 * flop, y=-14.0 * flop)
        pose("HoofBR", x=18.0 * flop, y=8.0 * flop)
        pose("Tail1", x=-14.0 * flop + 10.0 * bounce, z=-7.0 * flop)
        pose("Tail2", x=-10.0 * flop, z=-5.0 * flop)


def animate_pig(pose, w, wave, pace, fall, hurt, ready, hit, bob):
    clip = rig.clip
    t = rig.t

    # Key the complete skeleton in every clip so one-shot clips never leave
    # stale bones behind when the game switches back to Idle.
    for b in PIG_BONES:
        pose(b)

    if clip == "Idle":
        # Breath, a nosy sniff with the snout, lazy ear flaps and a curling tail.
        breath = sin(2.0 * w)
        sniff_env = 0.5 + 0.5 * sin(2.0 * w - 0.8)
        sniff = sniff_env * sin(6.0 * w)
        look = sin(w - 0.35)
        pose("Body", up=0.0060 * breath, x=0.35 * breath,
             y=0.8 * sin(w + 0.2), z=0.5 * sin(w - 0.6))
        pose("Neck", x=1.0 * sin(w - 0.25) + 0.4 * breath,
             y=0.4 * sin(w - 0.5), z=0.8 * look)
        pose("Head", x=-1.4 * sin(w - 0.25) - 0.3 * breath - 1.0 * sniff,
             y=0.7 * sin(w - 0.8), z=4.0 * look + 0.8 * sniff)
        pose("Snout", x=2.0 * sniff, y=1.2 * sniff_env * sin(5.0 * w + 0.4))
        pose("EarL", x=2.5 * sin(w - 0.75) + 1.0 * breath,
             y=-3.0 * sin(w - 0.55) - 1.5 * sniff, z=1.0 * sin(w - 0.4))
        pose("EarR", x=2.5 * sin(w - 0.95) + 1.0 * breath,
             y=3.0 * sin(w - 0.55) + 1.5 * sniff, z=-1.0 * sin(w - 0.4))
        pose("Tail1", x=2.0 + 2.0 * sin(w - 0.5), z=6.0 * sin(w - 0.8))
        pose("Tail2", x=1.5 * sin(2.0 * w - 0.3), z=8.0 * sin(w - 1.25))

    elif clip in ("Walk", "Run"):
        fast = clip == "Run"
        s = sin(w)
        if fast:
            # Bouncy piglet bound: the front pair and hind pair alternate.
            amp = 27.0
            lift = 0.033
            comp = 0.0
            roll = 4.6
            pose("Root", up=-0.17 * (1.0 - cos(radians(amp * s))))
            pose("Body", up=0.016 * cos(2.0 * w) + 0.008,
                 x=3.0 + 1.1 * cos(2.0 * w), y=roll * s)
            pose("Neck", x=1.6 + 2.0 * cos(2.0 * w),
                 y=-0.30 * roll * s, z=-1.4 * s)
            pose("Head", x=-0.8 + 2.0 * cos(2.0 * w),
                 y=-0.40 * roll * s, z=-2.0 * s)
            pose("Snout", x=1.6 * cos(2.0 * w))
            pose("EarL", x=-7.0 * s,
                 y=-4.0 * cos(2.0 * w) - 4.0 * s, z=-1.5 * s)
            pose("EarR", x=-7.0 * s,
                 y=4.0 * cos(2.0 * w) - 4.0 * s, z=1.5 * s)
            front = -amp * s
            hind = amp * s
            front_up = lift * max(0.0, s) + comp * max(0.0, -s)
            hind_up = lift * max(0.0, -s) + comp * max(0.0, s)
            for side in ("L", "R"):
                pose("LegF" + side, x=front, up=front_up)
                pose("LegB" + side, x=hind, up=hind_up)
                pose("HoofF" + side, x=-front)
                pose("HoofB" + side, x=-hind)
            pose("Tail1", x=5.0 + 4.0 * cos(2.0 * w),
                 z=12.0 * sin(w - 0.75))
            pose("Tail2", x=3.0 * sin(2.0 * w), z=15.0 * sin(w - 1.25))
        else:
            # Diagonal trot: front-left and back-right land together.
            amp = 21.0
            lift = 0.025
            comp = 0.0
            roll = 3.4
            pose("Root", up=-0.17 * (1.0 - cos(radians(amp * s))))
            pose("Body", up=0.009 * cos(2.0 * w) + 0.003,
                 x=1.3 + 0.7 * cos(2.0 * w), y=roll * s)
            pose("Neck", x=-0.6 + 1.2 * cos(2.0 * w),
                 y=-0.25 * roll * s, z=-0.8 * s)
            pose("Head", x=0.8 + 1.3 * cos(2.0 * w),
                 y=-0.35 * roll * s, z=-1.2 * s)
            pose("Snout", x=1.0 * cos(2.0 * w))
            pose("EarL", x=-4.5 * s,
                 y=-2.5 * cos(2.0 * w) - 1.5 * s, z=-0.8 * s)
            pose("EarR", x=-4.5 * s,
                 y=2.5 * cos(2.0 * w) - 1.5 * s, z=0.8 * s)
            fl, fr, bl, br = -amp * s, amp * s, amp * s, -amp * s
            pose("LegFL", x=fl,
                 up=lift * max(0.0, s) + comp * max(0.0, -s))
            pose("LegBR", x=br,
                 up=lift * max(0.0, s) + comp * max(0.0, -s))
            pose("LegFR", x=fr,
                 up=lift * max(0.0, -s) + comp * max(0.0, s))
            pose("LegBL", x=bl,
                 up=lift * max(0.0, -s) + comp * max(0.0, s))
            pose("HoofFL", x=-fl)
            pose("HoofFR", x=-fr)
            pose("HoofBL", x=-bl)
            pose("HoofBR", x=-br)
            pose("Tail1", x=3.0 + 2.5 * cos(2.0 * w),
                 z=8.0 * sin(w - 0.75))
            pose("Tail2", x=2.0 * sin(2.0 * w),
                 z=11.0 * sin(w - 1.25))

    elif clip == "Attack":
        # A snorty wind-up followed by a springy snout boop at the target.
        lunge = -0.036 * ready + 0.105 * hit
        root_x = 2.0 * ready - 2.5 * hit
        legx = -3.0 * ready + 1.8 * hit
        pose("Root", x=root_x, up=0.012 * hit + 0.006 * ready,
             forward=lunge)
        pose("Body", x=-4.0 * ready + 7.0 * hit,
             up=0.014 * ready - 0.006 * hit, z=1.5 * ready * sin(4.0 * w))
        pose("Neck", x=-7.0 * ready + 13.0 * hit,
             y=1.0 * ready - 1.0 * hit)
        pose("Head", x=-7.0 * ready + 13.0 * hit,
             y=1.5 * ready - 1.5 * hit, z=1.0 * ready - 1.0 * hit)
        pose("Snout", x=-4.0 * ready + 5.0 * hit,
             y=2.2 * ready * sin(4.0 * w))
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Ear" + side, x=-9.0 * ready - 4.0 * hit,
                 y=s * (6.0 * ready + 2.0 * hit))
        pose("LegFL", x=legx)
        pose("LegFR", x=legx)
        pose("LegBL", x=legx)
        pose("LegBR", x=legx)
        pose("HoofFL", x=-(root_x + legx))
        pose("HoofFR", x=-(root_x + legx))
        pose("HoofBL", x=-(root_x + legx))
        pose("HoofBR", x=-(root_x + legx))
        pose("Tail1", x=10.0 * ready - 6.0 * hit,
             z=4.0 * ready - 3.0 * hit)
        pose("Tail2", x=6.0 * ready - 4.0 * hit)

    elif clip == "Hit":
        root_x = 1.5 * hurt
        legx = 3.0 * hurt
        pose("Root", x=root_x, up=0.004 * hurt, forward=-0.040 * hurt)
        pose("Body", x=-6.0 * hurt, up=0.004 * hurt)
        pose("Neck", x=-6.0 * hurt, y=2.0 * hurt)
        pose("Head", x=-10.0 * hurt, y=3.0 * hurt, z=-2.0 * hurt)
        pose("Snout", x=-5.0 * hurt)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Ear" + side, x=-10.0 * hurt, y=s * 8.0 * hurt)
        pose("LegFL", x=legx)
        pose("LegFR", x=legx)
        pose("LegBL", x=legx)
        pose("LegBR", x=legx)
        pose("HoofFL", x=-(root_x + legx))
        pose("HoofFR", x=-(root_x + legx))
        pose("HoofBL", x=-(root_x + legx))
        pose("HoofBR", x=-(root_x + legx))
        pose("Tail1", x=-6.0 * hurt, z=3.0 * hurt)
        pose("Tail2", x=-4.0 * hurt)

    elif clip == "Death":
        # Stagger, heel over and topple onto the left flank, then settle.
        flop = smoothstep(0.14, 0.62, t)
        settle = smoothstep(0.62, 0.90, t)
        jolt = sin(pi * smoothstep(0.0, 0.26, t))
        bounce = sin(pi * smoothstep(0.62, 0.84, t))
        twitch = sin(2.0 * pi * smoothstep(0.74, 0.92, t)) * \
                 (1.0 - smoothstep(0.86, 1.0, t))
        pose("Root",
             x=2.0 * jolt + 4.0 * flop,
             y=74.0 * flop - 4.0 * bounce,
             z=4.0 * flop,
             up=0.024 * jolt - 0.07125 * settle + 0.120 * sin(pi * flop),
             forward=0.020 * jolt + 0.030 * flop)
        pose("Body", x=-3.0 * jolt + 8.0 * flop, y=-6.0 * flop,
             up=0.006 * jolt)
        pose("Neck", x=-6.0 * jolt + 8.0 * flop, y=8.0 * flop)
        pose("Head", x=-8.0 * jolt + 12.0 * flop, y=10.0 * flop,
             z=-15.0 * flop)
        pose("Snout", x=4.0 * jolt + 5.0 * flop)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            ear_y = 55.0 if side == "L" else -9.0
            pose("Ear" + side, x=-8.0 * jolt - 16.0 * flop,
                 y=ear_y * flop)
        pose("LegFL", x=-8.0 * flop + 3.0 * twitch,
             y=52.0 * flop, up=0.012 * jolt + 0.015 * flop)
        pose("LegFR", x=-6.0 * flop - 3.0 * twitch,
             y=8.0 * flop, up=0.012 * jolt + 0.015 * flop)
        pose("LegBL", x=9.0 * flop,
             y=48.0 * flop, up=0.010 * jolt + 0.018 * flop)
        pose("LegBR", x=9.0 * flop,
             y=6.0 * flop, up=0.010 * jolt + 0.018 * flop)
        pose("HoofFL", x=16.0 * flop, y=-18.0 * flop)
        pose("HoofFR", x=18.0 * flop, y=10.0 * flop)
        pose("HoofBL", x=16.0 * flop, y=-14.0 * flop)
        pose("HoofBR", x=18.0 * flop, y=8.0 * flop)
        pose("Tail1", x=-14.0 * flop + 10.0 * bounce, z=-7.0 * flop)
        pose("Tail2", x=-10.0 * flop, z=-5.0 * flop)


def animate_deer(pose, w, wave, pace, fall, hurt, ready, hit, bob):
    clip = rig.clip
    t = rig.t
    leg_len = 0.295

    # Key the complete skeleton in every clip so one-shot clips never leave
    # stale bones behind when the game switches back to Idle.
    for b in DEER_BONES:
        pose(b)

    if clip == "Idle":
        # Breath, a curious look, snout sniff, ear swivels and a tail flag.
        breath = sin(2.0 * w)
        sniff_env = 0.5 + 0.5 * sin(2.0 * w - 0.8)
        sniff = sniff_env * sin(6.0 * w)
        look = sin(w - 0.35)
        pose("Body", up=0.0055 * breath, x=0.30 * breath,
             y=0.7 * sin(w + 0.2), z=0.4 * sin(w - 0.6))
        pose("Neck", x=1.0 * sin(w - 0.25) + 0.4 * breath,
             y=0.4 * sin(w - 0.5), z=0.8 * look)
        pose("Head", x=-1.4 * sin(w - 0.25) - 0.3 * breath - 1.0 * sniff,
             y=0.7 * sin(w - 0.8), z=4.0 * look + 0.8 * sniff)
        pose("Snout", x=2.0 * sniff,
             y=1.2 * sniff_env * sin(5.0 * w + 0.4))
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Ear" + side, x=2.5 * sin(w - 0.75) + 1.0 * breath,
                 y=-s * 3.0 * sin(w - 0.55) - s * 1.5 * sniff,
                 z=s * 1.0 * sin(w - 0.4))
        pose("Tail1", x=3.0 + 3.0 * sin(w - 0.5), z=7.0 * sin(w - 0.8))
        pose("Tail2", x=2.0 * sin(2.0 * w - 0.3), z=10.0 * sin(w - 1.25))

    elif clip in ("Walk", "Run"):
        fast = clip == "Run"
        s = sin(w)
        if fast:
            # Bouncy deer bound: front pair and hind pair alternate.
            amp = 29.0
            lift = 0.055
            roll = 4.2
            pose("Root", up=-leg_len * (1.0 - cos(radians(amp * s))))
            pose("Body", up=0.016 * cos(2.0 * w) + 0.008,
                 x=3.2 + 1.2 * cos(2.0 * w), y=roll * s)
            pose("Neck", x=1.6 + 2.0 * cos(2.0 * w),
                 y=-0.30 * roll * s, z=-1.4 * s)
            pose("Head", x=-0.8 + 2.2 * cos(2.0 * w),
                 y=-0.40 * roll * s, z=-2.0 * s)
            pose("Snout", x=1.6 * cos(2.0 * w))
            for side in ("L", "R"):
                side_sign = 1.0 if side == "L" else -1.0
                pose("Ear" + side, x=-7.0 * s,
                     y=side_sign * 4.0 * cos(2.0 * w) - side_sign * 4.0 * s,
                     z=-side_sign * 1.5 * s)
            front = -amp * s
            hind = amp * s
            front_up = lift * max(0.0, s)
            hind_up = lift * max(0.0, -s)
            for side in ("L", "R"):
                pose("LegF" + side, x=front, up=front_up)
                pose("LegB" + side, x=hind, up=hind_up)
                pose("HoofF" + side, x=-front)
                pose("HoofB" + side, x=-hind)
            pose("Tail1", x=6.0 + 4.0 * cos(2.0 * w),
                 z=12.0 * sin(w - 0.75))
            pose("Tail2", x=3.0 * sin(2.0 * w), z=15.0 * sin(w - 1.25))
        else:
            # Diagonal trot: front-left and back-right land together.
            amp = 22.0
            lift = 0.030
            roll = 3.2
            pose("Root", up=-leg_len * (1.0 - cos(radians(amp * s))))
            pose("Body", up=0.009 * cos(2.0 * w) + 0.003,
                 x=1.2 + 0.7 * cos(2.0 * w), y=roll * s)
            pose("Neck", x=-0.4 + 1.2 * cos(2.0 * w),
                 y=-0.25 * roll * s, z=-0.8 * s)
            pose("Head", x=0.9 + 1.3 * cos(2.0 * w),
                 y=-0.35 * roll * s, z=-1.2 * s)
            pose("Snout", x=1.0 * cos(2.0 * w))
            for side in ("L", "R"):
                side_sign = 1.0 if side == "L" else -1.0
                pose("Ear" + side, x=-4.5 * s,
                     y=side_sign * 2.5 * cos(2.0 * w) - side_sign * 1.5 * s,
                     z=-side_sign * 0.8 * s)
            fl, fr, bl, br = -amp * s, amp * s, amp * s, -amp * s
            pose("LegFL", x=fl, up=lift * max(0.0, s))
            pose("LegBR", x=br, up=lift * max(0.0, s))
            pose("LegFR", x=fr, up=lift * max(0.0, -s))
            pose("LegBL", x=bl, up=lift * max(0.0, -s))
            pose("HoofFL", x=-fl)
            pose("HoofFR", x=-fr)
            pose("HoofBL", x=-bl)
            pose("HoofBR", x=-br)
            pose("Tail1", x=4.0 + 2.5 * cos(2.0 * w),
                 z=8.0 * sin(w - 0.75))
            pose("Tail2", x=2.0 * sin(2.0 * w),
                 z=11.0 * sin(w - 1.25))

    elif clip == "Attack":
        # A snorty wind-up, then a springy antler-first headbutt.
        lunge = -0.035 * ready + 0.120 * hit
        root_x = 2.0 * ready - 3.0 * hit
        legx = -4.0 * ready + 2.5 * hit
        pose("Root", x=root_x, up=0.015 * hit + 0.008 * ready,
             forward=lunge)
        pose("Body", x=-4.0 * ready + 7.0 * hit,
             up=0.014 * ready - 0.006 * hit, z=1.5 * ready * sin(4.0 * w))
        pose("Neck", x=-10.0 * ready + 18.0 * hit,
             y=1.0 * ready - 1.0 * hit)
        pose("Head", x=-10.0 * ready + 18.0 * hit,
             y=1.5 * ready - 1.5 * hit, z=1.0 * ready - 1.0 * hit)
        pose("Snout", x=-4.0 * ready + 5.0 * hit,
             y=2.2 * ready * sin(4.0 * w))
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Ear" + side, x=-9.0 * ready - 4.0 * hit,
                 y=s * (6.0 * ready + 2.0 * hit))
        pose("LegFL", x=legx)
        pose("LegFR", x=legx)
        pose("LegBL", x=legx)
        pose("LegBR", x=legx)
        pose("HoofFL", x=-(root_x + legx))
        pose("HoofFR", x=-(root_x + legx))
        pose("HoofBL", x=-(root_x + legx))
        pose("HoofBR", x=-(root_x + legx))
        pose("Tail1", x=10.0 * ready - 6.0 * hit,
             z=4.0 * ready - 3.0 * hit)
        pose("Tail2", x=6.0 * ready - 4.0 * hit)

    elif clip == "Hit":
        root_x = 1.5 * hurt
        legx = 3.0 * hurt
        pose("Root", x=root_x, up=0.004 * hurt, forward=-0.040 * hurt)
        pose("Body", x=-6.0 * hurt, up=0.004 * hurt)
        pose("Neck", x=-6.0 * hurt, y=2.0 * hurt)
        pose("Head", x=-10.0 * hurt, y=3.0 * hurt, z=-2.0 * hurt)
        pose("Snout", x=-5.0 * hurt)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Ear" + side, x=-10.0 * hurt, y=s * 8.0 * hurt)
        pose("LegFL", x=legx)
        pose("LegFR", x=legx)
        pose("LegBL", x=legx)
        pose("LegBR", x=legx)
        pose("HoofFL", x=-(root_x + legx))
        pose("HoofFR", x=-(root_x + legx))
        pose("HoofBL", x=-(root_x + legx))
        pose("HoofBR", x=-(root_x + legx))
        pose("Tail1", x=-6.0 * hurt, z=3.0 * hurt)
        pose("Tail2", x=-4.0 * hurt)

    elif clip == "Death":
        # Stagger, wheel over and topple onto the left flank, then settle.
        flop = smoothstep(0.08, 0.42, t)
        settle = smoothstep(0.06, 0.42, t)
        legfold = smoothstep(0.03, 0.26, t)
        leglift = 0.010 * smoothstep(0.02, 0.16, t) * \
                  (1.0 - smoothstep(0.35, 0.60, t))
        jolt = sin(pi * smoothstep(0.0, 0.18, t))
        bounce = sin(pi * smoothstep(0.64, 0.86, t))
        twitch = sin(2.0 * pi * smoothstep(0.76, 0.94, t)) * \
                 (1.0 - smoothstep(0.88, 1.0, t))
        pose("Root",
             x=2.0 * jolt + 4.0 * flop,
             y=76.0 * flop - 4.0 * bounce,
             z=4.0 * flop,
             up=0.020 * jolt - 0.2674 * settle,
             forward=0.020 * jolt + 0.030 * flop)
        pose("Body", x=-3.0 * jolt + 8.0 * flop, y=-6.0 * flop,
             up=0.006 * jolt)
        pose("Neck", x=-6.0 * jolt + 10.0 * flop, y=8.0 * flop)
        pose("Head", x=-8.0 * jolt + 12.0 * flop, y=10.0 * flop,
             z=-16.0 * flop)
        pose("Snout", x=4.0 * jolt + 5.0 * flop)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            ear_y = 130.0 if side == "L" else -9.0
            pose("Ear" + side, x=-8.0 * jolt - 16.0 * flop,
                 y=ear_y * flop)
        pose("LegFL", x=-10.0 * legfold + 3.0 * twitch,
             y=66.0 * legfold, up=0.030 * legfold + leglift)
        pose("LegFR", x=-8.0 * legfold - 3.0 * twitch,
             y=9.0 * legfold, up=0.025 * legfold + leglift)
        pose("LegBL", x=10.0 * legfold,
             y=60.0 * legfold, up=0.030 * legfold + leglift)
        pose("LegBR", x=10.0 * legfold,
             y=7.0 * legfold, up=0.025 * legfold + leglift)
        pose("HoofFL", x=16.0 * legfold, y=-18.0 * legfold)
        pose("HoofFR", x=18.0 * legfold, y=10.0 * legfold)
        pose("HoofBL", x=16.0 * legfold, y=-14.0 * legfold)
        pose("HoofBR", x=18.0 * legfold, y=8.0 * legfold)
        pose("Tail1", x=-14.0 * flop + 10.0 * bounce, z=-7.0 * flop)
        pose("Tail2", x=-10.0 * flop, z=-5.0 * flop)


def animate_peacock(pose, w, wave, pace, fall, hurt, ready, hit, bob):
    clip = rig.clip
    t = rig.t

    # Key the whole skeleton in every clip so one-shots never leave stale bones.
    for b in PEACOCK_BONES:
        pose(b)

    if clip == "Idle":
        breath = sin(2.0 * w)
        look = sin(w - 0.35)
        peck = sin(w - 0.25)
        flutter = sin(w - 0.40)
        pose("Body", up=0.0045 * breath, x=0.35 * breath,
             y=0.9 * sin(w + 0.2))
        pose("Neck", x=1.5 * sin(w - 0.25) + 0.4 * breath,
             y=0.4 * sin(w - 0.5), z=1.2 * look)
        pose("Head", x=-1.2 * sin(w - 0.25) - 0.3 * breath - 1.0 * peck,
             y=0.6 * sin(w - 0.8), z=3.2 * look)
        pose("Beak", x=0.6 * breath)
        pose("Crest", x=2.5 * sin(w - 0.7) + 1.3 * breath,
             y=1.4 * sin(w - 0.5), z=1.0 * sin(w - 0.4))
        pose("WingL", y=-2.0 * breath, z=1.0 * sin(w - 0.4))
        pose("WingR", y=2.0 * breath, z=-1.0 * sin(w - 0.4))
        pose("TailBase", x=1.6 * sin(w - 0.3), y=1.2 * sin(w - 0.6),
             z=1.0 * sin(w - 0.4))
        # The train breathes open and shut by a couple of degrees, and its
        # outer panels keep a tiny independent flutter.
        pose("TrainL", z=1.8 * flutter + 0.6 * sin(w - 0.8),
             x=0.6 * sin(w - 0.3))
        pose("TrainC", z=1.0 * sin(w - 0.5), x=0.5 * sin(w - 0.4))
        pose("TrainR", z=-1.8 * flutter - 0.6 * sin(w - 0.8),
             x=0.6 * sin(w - 0.3))

    elif clip in ("Walk", "Run"):
        fast = clip == "Run"
        amp = 29.0 if fast else 18.0
        lift = 0.038 if fast else 0.018
        fold = 27.0 if fast else 17.0
        roll = 5.5 if fast else 3.8
        bob_body = (0.014 if fast else 0.007) * cos(2.0 * w)
        s = sin(w)
        wing = (13.0 if fast else 4.0) + (2.5 if fast else 1.3) * cos(2.0 * w)
        pose("Root")
        pose("Body", up=bob_body + (0.006 if fast else 0.0),
             x=(5.0 if fast else 1.4) + 1.0 * cos(2.0 * w),
             y=roll * s)
        pose("Neck", x=(-2.0 if fast else 1.0) + 1.8 * cos(2.0 * w),
             y=-0.4 * roll * s, z=-1.4 * s)
        pose("Head", x=(3.0 if fast else -0.6) + 2.0 * cos(2.0 * w),
             y=-0.5 * roll * s, z=-2.2 * s)
        pose("Beak", x=(-2.0 if fast else 0.6) + 1.0 * cos(2.0 * w))
        pose("Crest", x=(-4.0 if fast else -2.0) * s,
             y=(4.0 if fast else 2.0) * sin(w - 0.55),
             z=2.0 * sin(w - 0.8))
        pose("WingL", y=-wing, z=2.0 * s)
        pose("WingR", y=wing, z=-2.0 * s)
        # The fan is carried half closed as the bird trots, with a little
        # bounce and asymmetric flutter from the two outer panels.
        pose("TailBase", x=(2.5 if fast else 1.1) +
                          (2.0 if fast else 1.0) * cos(2.0 * w),
             y=(2.0 if fast else 1.0) * sin(w - 0.5),
             z=(3.2 if fast else 2.0) * sin(w - 0.75))
        pose("TrainL", z=-fold + 1.5 * sin(w - 0.6),
             x=0.9 * sin(w - 0.3))
        pose("TrainC", z=2.0 * sin(w - 0.45), x=0.7 * sin(w - 0.4))
        pose("TrainR", z=fold - 1.5 * sin(w - 0.6),
             x=0.9 * sin(w - 0.3))
        ll, lr = -amp * s, amp * s
        # The foot heads sit forward of the hip, so a pure root bounce cannot
        # keep both feet on the floor. Correct each leg from its own lever arm,
        # then add the swing lift. This keeps the planted foot stable.
        yoff, zoff = -0.035, -0.140
        dzl = yoff * sin(radians(ll)) + zoff * (cos(radians(ll)) - 1.0)
        dzr = yoff * sin(radians(lr)) + zoff * (cos(radians(lr)) - 1.0)
        pose("LegL", x=ll, up=-dzl + lift * max(0.0, s))
        pose("LegR", x=lr, up=-dzr + lift * max(0.0, -s))
        pose("FootL", x=-ll)
        pose("FootR", x=-lr)

    elif clip == "Attack":
        # A proud display-peck: fold the body down, flare the train wider,
        # then jab the head forward and hold the pose just long enough to read.
        lunge = -0.025 * ready + 0.095 * hit
        root_x = 1.2 * ready - 1.8 * hit
        legx = -2.0 * ready + 2.0 * hit
        flare = 7.0 * ready + 5.0 * hit
        wing_flare = 18.0 * ready + 8.0 * hit
        pose("Root", x=root_x, up=0.008 * hit, forward=lunge)
        pose("Body", x=-2.0 * ready + 5.0 * hit,
             up=0.008 * ready - 0.004 * hit)
        pose("Neck", x=-11.0 * ready + 20.0 * hit,
             y=1.0 * ready - 1.0 * hit, z=1.0 * ready)
        pose("Head", x=-9.0 * ready + 14.0 * hit,
             y=1.5 * ready - 1.5 * hit, z=-2.0 * ready)
        pose("Beak", x=-5.0 * ready + 8.0 * hit)
        pose("Crest", x=-6.0 * ready + 8.0 * hit,
             y=2.0 * ready - 1.0 * hit, z=1.5 * ready)
        pose("WingL", y=-wing_flare, z=4.0 * ready)
        pose("WingR", y=wing_flare, z=-4.0 * ready)
        pose("TailBase", x=-3.0 * ready - 2.0 * hit,
             y=2.0 * ready - 2.0 * hit, z=1.0 * ready - 1.0 * hit)
        pose("TrainL", z=flare, x=1.0 * ready - 1.0 * hit)
        pose("TrainC", z=0.5 * ready, x=0.4 * hit)
        pose("TrainR", z=-flare, x=1.0 * ready - 1.0 * hit)
        pose("LegL", x=legx)
        pose("LegR", x=legx)
        pose("FootL", x=-(root_x + legx))
        pose("FootR", x=-(root_x + legx))

    elif clip == "Hit":
        root_x = 1.5 * hurt
        legx = 3.0 * hurt
        shiver = sin(4.0 * pi * t)
        pose("Root", x=root_x, up=0.004 * hurt, forward=-0.035 * hurt)
        pose("Body", x=-5.0 * hurt, up=0.003 * hurt)
        pose("Neck", x=-7.0 * hurt, y=2.0 * hurt)
        pose("Head", x=-11.0 * hurt, y=3.0 * hurt, z=-2.0 * hurt)
        pose("Beak", x=-4.0 * hurt)
        pose("Crest", x=-8.0 * hurt + 3.0 * hurt * shiver,
             y=4.0 * hurt)
        pose("WingL", y=-12.0 * hurt, z=3.0 * hurt)
        pose("WingR", y=12.0 * hurt, z=-3.0 * hurt)
        pose("TailBase", x=-3.0 * hurt, y=2.0 * hurt * shiver,
             z=1.5 * hurt)
        pose("TrainL", z=(4.0 * hurt + 2.0 * hurt * shiver),
             x=1.0 * hurt)
        pose("TrainC", z=1.2 * hurt * shiver, x=0.6 * hurt)
        pose("TrainR", z=-(4.0 * hurt + 2.0 * hurt * shiver),
             x=1.0 * hurt)
        pose("LegL", x=legx)
        pose("LegR", x=legx)
        pose("FootL", x=-(root_x + legx))
        pose("FootR", x=-(root_x + legx))

    elif clip == "Death":
        # Stagger, close the train, then topple onto the left flank and settle.
        # Closing the fan before the roll keeps its long feathers from sweeping
        # through the floor; the final fold gives the bird a collapsed, lifeless
        # silhouette instead of a perfect display fan.
        flop = smoothstep(0.14, 0.62, t)
        settle = smoothstep(0.58, 0.88, t)
        fold = smoothstep(0.04, 0.42, t)
        legfold = smoothstep(0.04, 0.32, t)
        leglift = 0.012 * smoothstep(0.02, 0.18, t) * \
                  (1.0 - smoothstep(0.36, 0.62, t))
        jolt = sin(pi * smoothstep(0.0, 0.24, t))
        bounce = sin(pi * smoothstep(0.62, 0.86, t))
        twitch = sin(2.0 * pi * smoothstep(0.74, 0.94, t)) * \
                 (1.0 - smoothstep(0.88, 1.0, t))
        tuck = smoothstep(0.30, 0.72, t)
        fold_ang = 50.0 * fold
        pose("Root",
             x=2.0 * jolt + 4.0 * flop,
             y=80.0 * flop - 4.0 * bounce,
             z=4.0 * flop,
             up=0.020 * jolt - 0.1083 * settle + 0.070 * sin(pi * flop),
             forward=0.020 * jolt + 0.030 * flop)
        pose("Body", x=-4.0 * jolt + 8.0 * flop, y=-8.0 * flop,
             up=0.007 * jolt)
        pose("Neck", x=-6.0 * jolt + 8.0 * flop, y=8.0 * flop)
        pose("Head", x=-9.0 * jolt + 14.0 * flop, y=10.0 * flop,
             z=-18.0 * flop)
        pose("Beak", x=3.0 * jolt + 4.0 * flop)
        pose("Crest", x=-8.0 * jolt - 14.0 * flop, y=10.0 * flop,
             z=-8.0 * flop)
        pose("WingL", x=-4.0 * jolt - 8.0 * flop,
             y=-26.0 * flop - 6.0 * bounce - 134.0 * tuck, z=6.0 * flop)
        pose("WingR", x=-4.0 * jolt - 8.0 * flop,
             y=26.0 * flop + 6.0 * bounce, z=-6.0 * flop)
        pose("TailBase", x=-5.0 * flop + 3.0 * bounce,
             y=-3.0 * flop, z=-3.0 * flop)
        pose("TrainL", z=-fold_ang, x=1.0 * flop)
        pose("TrainC", z=-2.0 * fold, x=0.8 * flop)
        pose("TrainR", z=fold_ang, x=1.0 * flop)
        pose("LegL", x=-8.0 * legfold + 3.0 * twitch,
             y=62.0 * legfold, up=0.018 * legfold + leglift)
        pose("LegR", x=-10.0 * legfold - 3.0 * twitch,
             y=-18.0 * legfold, up=0.015 * legfold + leglift)
        pose("FootL", x=14.0 * legfold, y=-18.0 * legfold)
        pose("FootR", x=18.0 * legfold, y=10.0 * legfold)



def animate_wolf(pose, w, wave, pace, fall, hurt, ready, hit, bob):
    clip = rig.clip
    t = rig.t

    # Key the complete skeleton in every clip.
    for b in WOLF_BONES:
        pose(b)

    def foot_comp(tag, side, angle):
        """Local leg lift that keeps a counter-rotated paw on the floor."""
        hip = rig.joints["Leg" + tag + side][0]
        paw = rig.joints["Paw" + tag + side][0]
        yoff = paw.y - hip.y
        zoff = paw.z - hip.z
        dz = yoff * sin(radians(angle)) + zoff * (cos(radians(angle)) - 1.0)
        return -dz

    if clip == "Idle":
        # Gentle breathing, a curious look, ear swivels and a happy tail swish.
        breath = sin(2.0 * w)
        look = sin(w - 0.35)
        pose("Body", up=0.0060 * breath, x=0.35 * breath,
             y=0.7 * sin(w + 0.2), z=0.4 * sin(w - 0.6))
        pose("Neck", x=0.9 * sin(w - 0.25) + 0.4 * breath,
             y=0.4 * sin(w - 0.5), z=0.8 * look)
        pose("Head", x=-1.4 * sin(w - 0.25) - 0.3 * breath,
             y=0.7 * sin(w - 0.8), z=4.0 * look)
        pose("Jaw", x=0.8 * breath)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Ear" + side, x=2.5 * sin(w - 0.75) + 1.0 * breath,
                 y=-s * 3.0 * sin(w - 0.55), z=s * 1.0 * sin(w - 0.4))
        pose("Tail1", x=5.0 + 4.0 * sin(w - 0.5),
             z=10.0 * sin(w - 0.8))
        pose("Tail2", x=2.0 * sin(2.0 * w - 0.3),
             z=13.0 * sin(w - 1.25))

    elif clip in ("Walk", "Run"):
        fast = clip == "Run"
        s = sin(w)
        if fast:
            # Bouncy bound: front pair and hind pair alternate.
            amp = 29.0
            lift = 0.055
            roll = 4.2
            pose("Body", up=0.016 * cos(2.0 * w) + 0.010,
                 x=3.2 + 1.2 * cos(2.0 * w), y=roll * s)
            pose("Neck", x=1.6 + 2.0 * cos(2.0 * w),
                 y=-0.30 * roll * s, z=-1.4 * s)
            pose("Head", x=-0.8 + 1.8 * cos(2.0 * w),
                 y=-0.40 * roll * s, z=-2.0 * s)
            pose("Jaw", x=0.8 + 0.6 * cos(2.0 * w))
            for side in ("L", "R"):
                side_sign = 1.0 if side == "L" else -1.0
                pose("Ear" + side, x=-7.0 * s,
                     y=side_sign * 4.0 * cos(2.0 * w) - side_sign * 4.0 * s,
                     z=-side_sign * 1.5 * s)
            front = -amp * s
            hind = amp * s
            front_up = foot_comp("F", "L", front) + lift * max(0.0, s)
            hind_up = foot_comp("B", "L", hind) + lift * max(0.0, -s)
            for side in ("L", "R"):
                pose("LegF" + side, x=front, up=front_up)
                pose("LegB" + side, x=hind, up=hind_up)
                pose("PawF" + side, x=-front)
                pose("PawB" + side, x=-hind)
            pose("Tail1", x=8.0 + 4.0 * cos(2.0 * w),
                 z=14.0 * sin(w - 0.75))
            pose("Tail2", x=4.0 * sin(2.0 * w), z=18.0 * sin(w - 1.25))
        else:
            # Diagonal trot: front-left and back-right land together.
            amp = 22.0
            lift = 0.030
            roll = 3.2
            pose("Body", up=0.009 * cos(2.0 * w) + 0.003,
                 x=1.2 + 0.7 * cos(2.0 * w), y=roll * s)
            pose("Neck", x=-0.4 + 1.2 * cos(2.0 * w),
                 y=-0.25 * roll * s, z=-0.8 * s)
            pose("Head", x=0.9 + 1.3 * cos(2.0 * w),
                 y=-0.35 * roll * s, z=-1.2 * s)
            pose("Jaw", x=0.4 + 0.3 * cos(2.0 * w))
            for side in ("L", "R"):
                side_sign = 1.0 if side == "L" else -1.0
                pose("Ear" + side, x=-4.5 * s,
                     y=side_sign * 2.5 * cos(2.0 * w) - side_sign * 1.5 * s,
                     z=-side_sign * 0.8 * s)
            fl, fr, bl, br = -amp * s, amp * s, amp * s, -amp * s
            pose("LegFL", x=fl, up=foot_comp("F", "L", fl) + lift * max(0.0, s))
            pose("LegBR", x=br, up=foot_comp("B", "R", br) + lift * max(0.0, s))
            pose("LegFR", x=fr, up=foot_comp("F", "R", fr) + lift * max(0.0, -s))
            pose("LegBL", x=bl, up=foot_comp("B", "L", bl) + lift * max(0.0, -s))
            pose("PawFL", x=-fl)
            pose("PawFR", x=-fr)
            pose("PawBL", x=-bl)
            pose("PawBR", x=-br)
            pose("Tail1", x=4.0 + 2.5 * cos(2.0 * w),
                 z=9.0 * sin(w - 0.75))
            pose("Tail2", x=2.0 * sin(2.0 * w), z=12.0 * sin(w - 1.25))

    elif clip == "Attack":
        # A playful pounce: crouch, drop the jaw, lunge and snap shut just
        # before the head reaches the forward peak.
        gape = smoothstep(0.02, 0.20, t) * (1.0 - smoothstep(0.48, 0.58, t))
        lunge = -0.035 * ready + 0.105 * hit
        root_up = 0.006 * ready + 0.018 * hit
        pose("Root", up=root_up, forward=lunge)
        pose("Body", x=-4.0 * ready + 8.0 * hit,
             up=0.015 * ready - 0.005 * hit)
        pose("Neck", x=-10.0 * ready + 18.0 * hit,
             y=1.0 * ready - 1.0 * hit)
        pose("Head", x=-8.0 * ready + 16.0 * hit,
             y=1.0 * ready - 1.0 * hit, z=1.0 * ready - 1.0 * hit)
        pose("Jaw", x=27.0 * gape + 2.0 * ready - 1.0 * hit)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Ear" + side, x=-8.0 * ready - 4.0 * hit,
                 y=s * (5.0 * ready + 2.0 * hit))
        front = -5.0 * ready + 4.0 * hit
        back = 2.0 * ready - 2.0 * hit
        pose("LegFL", x=front, up=0.018 * ready + 0.018 * hit)
        pose("LegFR", x=front, up=0.018 * ready + 0.018 * hit)
        pose("LegBL", x=back, up=0.0)
        pose("LegBR", x=back, up=0.0)
        pose("PawFL", x=-front)
        pose("PawFR", x=-front)
        pose("PawBL", x=-back)
        pose("PawBR", x=-back)
        pose("Tail1", x=10.0 * ready - 5.0 * hit,
             z=4.0 * ready - 2.0 * hit)
        pose("Tail2", x=6.0 * ready - 4.0 * hit)

    elif clip == "Hit":
        root_x = 0.0
        legx = 2.0 * hurt
        pose("Root", x=root_x, up=0.006 * hurt, forward=-0.040 * hurt)
        pose("Body", x=-6.0 * hurt, up=0.004 * hurt)
        pose("Neck", x=-6.0 * hurt, y=2.0 * hurt)
        pose("Head", x=-10.0 * hurt, y=3.0 * hurt, z=-2.0 * hurt)
        pose("Jaw", x=5.0 * hurt)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Ear" + side, x=-10.0 * hurt, y=s * 7.0 * hurt)
        pose("LegFL", x=legx, up=0.004 * hurt)
        pose("LegFR", x=legx, up=0.004 * hurt)
        pose("LegBL", x=legx, up=0.004 * hurt)
        pose("LegBR", x=legx, up=0.004 * hurt)
        pose("PawFL", x=-(root_x + legx))
        pose("PawFR", x=-(root_x + legx))
        pose("PawBL", x=-(root_x + legx))
        pose("PawBR", x=-(root_x + legx))
        pose("Tail1", x=-6.0 * hurt, z=3.0 * hurt)
        pose("Tail2", x=-4.0 * hurt)

    elif clip == "Death":
        # Stagger, roll onto the left flank, tuck the legs and settle.
        flop = smoothstep(0.10, 0.56, t)
        settle = smoothstep(0.56, 0.86, t)
        legfold = smoothstep(0.04, 0.30, t)
        leglift = 0.012 * smoothstep(0.02, 0.16, t) * \
                  (1.0 - smoothstep(0.35, 0.62, t))
        jolt = sin(pi * smoothstep(0.0, 0.18, t))
        bounce = sin(pi * smoothstep(0.64, 0.86, t))
        twitch = sin(2.0 * pi * smoothstep(0.76, 0.94, t)) * \
                 (1.0 - smoothstep(0.88, 1.0, t))
        pose("Root",
             x=2.0 * jolt + 4.0 * flop,
             y=78.0 * flop - 4.0 * bounce,
             z=4.0 * flop,
             up=0.020 * jolt - 0.2125 * settle + 0.075 * sin(pi * flop),
             forward=0.020 * jolt + 0.030 * flop)
        pose("Body", x=-3.0 * jolt + 8.0 * flop, y=-6.0 * flop,
             up=0.006 * jolt)
        pose("Neck", x=-6.0 * jolt + 10.0 * flop, y=8.0 * flop)
        pose("Head", x=-8.0 * jolt + 12.0 * flop, y=10.0 * flop,
             z=-16.0 * flop)
        pose("Jaw", x=4.0 * jolt + 8.0 * flop)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            ear_y = 110.0 if side == "L" else -9.0
            pose("Ear" + side, x=-8.0 * jolt - 16.0 * flop,
                 y=ear_y * flop)
        pose("LegFL", x=-10.0 * legfold + 3.0 * twitch,
             y=64.0 * legfold, up=0.028 * legfold + leglift)
        pose("LegFR", x=-8.0 * legfold - 3.0 * twitch,
             y=9.0 * legfold, up=0.022 * legfold + leglift)
        pose("LegBL", x=10.0 * legfold,
             y=58.0 * legfold, up=0.028 * legfold + leglift)
        pose("LegBR", x=10.0 * legfold,
             y=7.0 * legfold, up=0.022 * legfold + leglift)
        pose("PawFL", x=16.0 * legfold, y=-18.0 * legfold)
        pose("PawFR", x=18.0 * legfold, y=10.0 * legfold)
        pose("PawBL", x=16.0 * legfold, y=-14.0 * legfold)
        pose("PawBR", x=18.0 * legfold, y=8.0 * legfold)
        pose("Tail1", x=-18.0 * flop + 14.0 * bounce, z=-8.0 * flop)
        pose("Tail2", x=-13.0 * flop, z=-6.0 * flop)


def animate_bear(pose, w, wave, pace, fall, hurt, ready, hit, bob):
    clip = rig.clip
    t = rig.t
    scale = rig.joints["Root"][0].z / 0.72
    lively = 1.18 if rig.key == "bear_cub" else 1.0

    # Key the complete skeleton in every clip.
    for b in BEAR_BONES:
        pose(b)

    def foot_comp(tag, side, angle):
        """Local leg lift that keeps a counter-rotated paw on the floor."""
        hip = rig.joints["Leg" + tag + side][0]
        paw = rig.joints["Paw" + tag + side][0]
        yoff = paw.y - hip.y
        zoff = paw.z - hip.z
        dz = yoff * sin(radians(angle)) + zoff * (cos(radians(angle)) - 1.0)
        return -dz

    if clip == "Idle":
        # Slow breathing, a curious head sway, sniffing, ear flicks and a
        # short happy tail wag.
        breath = sin(2.0 * w)
        look = sin(w - 0.35)
        pose("Body", up=0.0075 * scale * breath, x=0.35 * breath,
             y=0.7 * sin(w + 0.2), z=0.35 * sin(w - 0.6))
        pose("Neck", x=0.9 * sin(w - 0.25) + 0.5 * breath,
             y=0.4 * sin(w - 0.5), z=0.9 * look)
        pose("Head", x=-1.2 * sin(w - 0.25) - 0.3 * breath +
             1.4 * sin(2.0 * w + 0.8),
             y=0.6 * sin(w - 0.8), z=3.6 * look * lively)
        pose("Jaw", x=0.8 * breath + 0.5 * sin(2.0 * w + 0.7))
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Ear" + side, x=2.2 * sin(w - 0.75) + 0.8 * breath,
                 y=-s * 2.6 * sin(w - 0.55), z=s * 0.8 * sin(w - 0.4))
        pose("Tail1", x=4.0 + 3.0 * sin(w - 0.5),
             z=8.0 * sin(w - 0.8))
        pose("Tail2", x=1.5 * sin(2.0 * w - 0.3),
             z=10.0 * sin(w - 1.25))

    elif clip in ("Walk", "Run"):
        fast = clip == "Run"
        s = sin(w)
        if fast:
            # Heavy bounding gallop: front pair and hind pair alternate.
            amp = 26.0 * lively
            lift = 0.050 * scale
            roll = 5.0
            pose("Body", up=(0.017 * cos(2.0 * w) + 0.012) * scale,
                 x=3.8 + 1.4 * cos(2.0 * w), y=roll * s)
            pose("Neck", x=1.8 + 2.2 * cos(2.0 * w),
                 y=-0.30 * roll * s, z=-1.4 * s)
            pose("Head", x=-0.8 + 1.8 * cos(2.0 * w),
                 y=-0.40 * roll * s, z=-2.0 * s)
            pose("Jaw", x=0.8 + 0.6 * cos(2.0 * w))
            for side in ("L", "R"):
                side_sign = 1.0 if side == "L" else -1.0
                pose("Ear" + side, x=-7.0 * s,
                     y=side_sign * 4.0 * cos(2.0 * w) - side_sign * 4.0 * s,
                     z=-side_sign * 1.5 * s)
            front = -amp * s
            hind = amp * s
            front_up = foot_comp("F", "L", front) + lift * max(0.0, s)
            hind_up = foot_comp("B", "L", hind) + lift * max(0.0, -s)
            for side in ("L", "R"):
                pose("LegF" + side, x=front, up=front_up)
                pose("LegB" + side, x=hind, up=hind_up)
                pose("PawF" + side, x=-front)
                pose("PawB" + side, x=-hind)
            pose("Tail1", x=7.0 + 4.0 * cos(2.0 * w),
                 z=12.0 * sin(w - 0.75))
            pose("Tail2", x=4.0 * sin(2.0 * w), z=15.0 * sin(w - 1.25))
        else:
            # Heavy diagonal trot: front-left and back-right land together.
            amp = 20.0 * lively
            lift = 0.032 * scale
            roll = 3.8
            pose("Body", up=(0.010 * cos(2.0 * w) + 0.004) * scale,
                 x=1.4 + 0.8 * cos(2.0 * w), y=roll * s)
            pose("Neck", x=-0.4 + 1.2 * cos(2.0 * w),
                 y=-0.25 * roll * s, z=-0.8 * s)
            pose("Head", x=0.8 + 1.3 * cos(2.0 * w),
                 y=-0.35 * roll * s, z=-1.2 * s)
            pose("Jaw", x=0.4 + 0.3 * cos(2.0 * w))
            for side in ("L", "R"):
                side_sign = 1.0 if side == "L" else -1.0
                pose("Ear" + side, x=-4.5 * s,
                     y=side_sign * 2.5 * cos(2.0 * w) - side_sign * 1.5 * s,
                     z=-side_sign * 0.8 * s)
            fl, fr, bl, br = -amp * s, amp * s, amp * s, -amp * s
            pose("LegFL", x=fl, up=foot_comp("F", "L", fl) + lift * max(0.0, s))
            pose("LegBR", x=br, up=foot_comp("B", "R", br) + lift * max(0.0, s))
            pose("LegFR", x=fr, up=foot_comp("F", "R", fr) + lift * max(0.0, -s))
            pose("LegBL", x=bl, up=foot_comp("B", "L", bl) + lift * max(0.0, -s))
            pose("PawFL", x=-fl)
            pose("PawFR", x=-fr)
            pose("PawBL", x=-bl)
            pose("PawBR", x=-br)
            pose("Tail1", x=3.0 + 2.0 * cos(2.0 * w),
                 z=7.0 * sin(w - 0.75))
            pose("Tail2", x=1.5 * sin(2.0 * w), z=9.0 * sin(w - 1.25))

    elif clip == "Attack":
        # Rearing paw-slam with a soft roar: both front paws come up, the
        # head tips back, then the bear drops forward and swats down.
        gape = smoothstep(0.02, 0.20, t) * (1.0 - smoothstep(0.48, 0.58, t))
        lunge = (-0.030 * ready + 0.080 * hit) * scale
        root_up = (0.020 * ready + 0.014 * hit) * scale
        pose("Root", up=root_up, forward=lunge)
        pose("Body", x=-6.0 * ready + 10.0 * hit,
             y=2.0 * ready - 2.0 * hit, z=3.0 * ready - 2.0 * hit,
             up=(0.015 * ready - 0.004 * hit) * scale)
        pose("Neck", x=-12.0 * ready + 16.0 * hit,
             y=1.5 * ready - 1.5 * hit, z=2.0 * ready - 2.0 * hit)
        pose("Head", x=-10.0 * ready + 14.0 * hit,
             y=2.0 * ready - 2.0 * hit, z=3.0 * ready - 3.0 * hit)
        pose("Jaw", x=26.0 * gape + 2.0 * ready - 1.0 * hit)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Ear" + side, x=-8.0 * ready - 4.0 * hit,
                 y=s * (5.0 * ready + 2.0 * hit))
        front = -32.0 * ready + 16.0 * hit
        back = 7.0 * ready - 3.0 * hit
        front_up = (0.018 * ready + 0.012 * hit) * scale
        pose("LegFL", x=front, up=front_up)
        pose("LegFR", x=front, up=front_up)
        pose("LegBL", x=back, up=0.002 * ready * scale)
        pose("LegBR", x=back, up=0.002 * ready * scale)
        pose("PawFL", x=-front)
        pose("PawFR", x=-front)
        pose("PawBL", x=-back)
        pose("PawBR", x=-back)
        pose("Tail1", x=10.0 * ready - 5.0 * hit,
             z=4.0 * ready - 2.0 * hit)
        pose("Tail2", x=6.0 * ready - 4.0 * hit)

    elif clip == "Hit":
        # A heavy, quick flinch from the front.
        legx = 2.0 * hurt
        pose("Root", up=0.006 * scale * hurt, forward=-0.040 * scale * hurt)
        pose("Body", x=-6.0 * hurt, up=0.004 * scale * hurt)
        pose("Neck", x=-6.0 * hurt, y=2.0 * hurt)
        pose("Head", x=-10.0 * hurt, y=3.0 * hurt, z=-2.0 * hurt)
        pose("Jaw", x=5.0 * hurt)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Ear" + side, x=-10.0 * hurt, y=s * 7.0 * hurt)
        pose("LegFL", x=legx, up=0.004 * scale * hurt)
        pose("LegFR", x=legx, up=0.004 * scale * hurt)
        pose("LegBL", x=legx, up=0.004 * scale * hurt)
        pose("LegBR", x=legx, up=0.004 * scale * hurt)
        pose("PawFL", x=-legx)
        pose("PawFR", x=-legx)
        pose("PawBL", x=-legx)
        pose("PawBR", x=-legx)
        pose("Tail1", x=-6.0 * hurt, z=3.0 * hurt)
        pose("Tail2", x=-4.0 * hurt)

    elif clip == "Death":
        # Stagger, roll heavily onto the left flank, tuck the legs and settle.
        flop = smoothstep(0.10, 0.56, t)
        settle = smoothstep(0.56, 0.86, t)
        legfold = smoothstep(0.04, 0.30, t)
        leglift = 0.012 * scale * smoothstep(0.02, 0.16, t) * \
                  (1.0 - smoothstep(0.35, 0.62, t))
        jolt = sin(pi * smoothstep(0.0, 0.18, t))
        bounce = sin(pi * smoothstep(0.64, 0.86, t))
        twitch = sin(2.0 * pi * smoothstep(0.76, 0.94, t)) * \
                 (1.0 - smoothstep(0.88, 1.0, t))
        pose("Root",
             x=2.0 * jolt + 4.0 * flop,
             y=78.0 * flop - 4.0 * bounce,
             z=4.0 * flop,
             up=(0.020 * jolt - 0.278 * settle +
                 0.075 * sin(pi * flop)) * scale,
             forward=(0.020 * jolt + 0.030 * flop) * scale)
        pose("Body", x=-3.0 * jolt + 8.0 * flop, y=-6.0 * flop,
             up=0.006 * jolt * scale)
        pose("Neck", x=-6.0 * jolt + 10.0 * flop, y=8.0 * flop)
        pose("Head", x=-8.0 * jolt + 12.0 * flop, y=10.0 * flop,
             z=-16.0 * flop)
        pose("Jaw", x=4.0 * jolt + 8.0 * flop)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            ear_y = 110.0 if side == "L" else -9.0
            pose("Ear" + side, x=-8.0 * jolt - 16.0 * flop,
                 y=ear_y * flop)
        pose("LegFL", x=-10.0 * legfold + 3.0 * twitch,
             y=64.0 * legfold,
             up=0.028 * scale * legfold + leglift)
        pose("LegFR", x=-8.0 * legfold - 3.0 * twitch,
             y=9.0 * legfold,
             up=0.022 * scale * legfold + leglift)
        pose("LegBL", x=10.0 * legfold,
             y=58.0 * legfold,
             up=0.028 * scale * legfold + leglift)
        pose("LegBR", x=10.0 * legfold,
             y=7.0 * legfold,
             up=0.022 * scale * legfold + leglift)
        pose("PawFL", x=16.0 * legfold, y=-18.0 * legfold)
        pose("PawFR", x=18.0 * legfold, y=10.0 * legfold)
        pose("PawBL", x=16.0 * legfold, y=-14.0 * legfold)
        pose("PawBR", x=18.0 * legfold, y=8.0 * legfold)
        pose("Tail1", x=-18.0 * flop + 14.0 * bounce, z=-8.0 * flop)
        pose("Tail2", x=-13.0 * flop, z=-6.0 * flop)


def animate_elephant(pose, w, wave, pace, fall, hurt, ready, hit, bob):
    clip = rig.clip
    t = rig.t
    scale = rig.joints["Root"][0].z / 2.08
    lively = 1.12 if rig.key == "elephant_calf" else 1.0

    for b in ELEPHANT_BONES:
        pose(b)

    def foot_comp(tag, side, angle):
        hip = rig.joints["Leg" + tag + side][0]
        paw = rig.joints["Paw" + tag + side][0]
        yoff = paw.y - hip.y
        zoff = paw.z - hip.z
        dz = yoff * sin(radians(angle)) + zoff * (cos(radians(angle)) - 1.0)
        return -dz

    def trunk_sway(a, phase, lift=0.0, side=0.0):
        pose("Trunk1", x=a * sin(phase) + lift, z=side * sin(phase - 0.5))
        pose("Trunk2", x=a * 1.35 * sin(phase - 0.35) + lift,
             z=side * 1.20 * sin(phase - 0.8))
        pose("Trunk3", x=a * 1.65 * sin(phase - 0.65) + lift,
             z=side * 1.35 * sin(phase - 1.1))
        pose("Trunk4", x=a * 1.90 * sin(phase - 0.95) + lift,
             z=side * 1.50 * sin(phase - 1.4))

    if clip == "Idle":
        # A slow, heavy breathing loop. The ears and tail drift; the trunk
        # hangs and curls at its tip. The herd stays planted.
        breath = sin(2.0 * w)
        look = sin(w - 0.30)
        pose("Body", up=0.0060 * scale * breath, x=0.35 * breath,
             y=0.55 * sin(w + 0.20), z=0.35 * sin(w - 0.60))
        pose("Neck", x=0.8 * sin(w - 0.25) + 0.4 * breath,
             y=0.35 * sin(w - 0.45), z=0.9 * look)
        pose("Head", x=-0.8 * sin(w - 0.25) - 0.25 * breath
             + 0.9 * sin(2.0 * w + 0.8),
             y=0.5 * sin(w - 0.70), z=2.4 * look * lively)
        pose("Jaw", x=0.6 * breath + 0.35 * sin(2.0 * w + 0.7))
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Ear" + side,
                 x=2.2 * sin(w - 0.75) + 0.8 * breath,
                 y=-s * 3.8 * sin(w - 0.55),
                 z=s * 1.0 * sin(w - 0.40))
        trunk_sway(2.2, w - 0.35, 0.0, 2.0)
        pose("Tail1", x=3.0 + 2.0 * sin(w - 0.5), z=5.0 * sin(w - 0.8))
        pose("Tail2", x=1.5 * sin(2.0 * w - 0.3), z=7.0 * sin(w - 1.25))
        pose("Tail3", x=1.0 * sin(2.0 * w - 0.4), z=8.0 * sin(w - 1.65))

    elif clip in ("Walk", "Run"):
        fast = clip == "Run"
        # Elephants walk with a four-beat lateral sequence, not a diagonal
        # trot. Left hind, left fore, right hind, right fore land in order;
        # a foot is never more than one beat out of phase with its neighbour.
        # The run keeps the same sequence, with a larger stride, a heavier
        # body bounce and more ear/trunk follow-through.
        amp = 25.0 if fast else 16.0
        lift = (0.105 if fast else 0.055) * scale
        phases = {"BL": 0.00, "FL": 0.25, "BR": 0.50, "FR": 0.75}
        for tag, side in (("F", "L"), ("F", "R"), ("B", "L"), ("B", "R")):
            phase = phases[tag[-1] + side]
            a = w - tau * phase
            s = sin(a)
            angle = -amp * s
            pose("Leg" + tag + side, x=angle,
                 up=foot_comp(tag, side, angle) + lift * max(0.0, s))
            pose("Paw" + tag + side, x=-angle)
        pose("Body", up=(0.013 if fast else 0.008) * scale * cos(2.0 * w),
             x=(3.0 if fast else 1.2) + 0.8 * cos(2.0 * w),
             y=(4.5 if fast else 2.8) * sin(w),
             z=1.2 * sin(w - 0.4))
        pose("Neck", x=(1.2 if fast else 0.4)
             + (2.2 if fast else 1.2) * cos(2.0 * w),
             y=-0.28 * (4.5 if fast else 2.8) * sin(w),
             z=-1.0 * sin(w - 0.3))
        pose("Head", x=(0.8 if fast else 0.2)
             + (1.8 if fast else 1.0) * cos(2.0 * w),
             y=-0.18 * (4.5 if fast else 2.8) * sin(w),
             z=-1.2 * sin(w - 0.4))
        pose("Jaw", x=0.4 + 0.4 * cos(2.0 * w))
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Ear" + side,
                 x=-(5.0 if fast else 2.8) * sin(w - 0.55),
                 y=-s * (3.0 if fast else 2.2) * cos(2.0 * w),
                 z=s * (1.4 if fast else 0.8) * sin(w - 0.35))
        trunk_sway(4.2 if fast else 2.6, w - 0.55,
                   (-10.0 + 4.0 * sin(2.0 * w - 0.40)) if fast
                   else (-1.5 + 1.5 * sin(2.0 * w - 0.40)),
                   3.0 if fast else 1.8)
        pose("Tail1", x=(6.0 if fast else 3.0) + 2.4 * cos(2.0 * w),
             z=(9.0 if fast else 6.0) * sin(w - 0.75))
        pose("Tail2", x=1.8 * sin(2.0 * w), z=10.0 * sin(w - 1.15))
        pose("Tail3", x=1.2 * sin(2.0 * w - 0.4), z=11.0 * sin(w - 1.45))

    elif clip == "Attack":
        # A tusked charge. Papa/Mama brace, lift the trunk, flare the ears,
        # then drop the head and throw it forward while the trunk curls
        # protectively under the head; the whole animal then recoils.
        raise_env = smoothstep(0.02, 0.24, t) * (1.0 - smoothstep(0.34, 0.50, t))
        strike = smoothstep(0.38, 0.58, t) * (1.0 - smoothstep(0.82, 0.98, t))
        lunge = (-0.035 * raise_env + 0.105 * strike) * scale
        pose("Root", forward=lunge, up=0.010 * raise_env * scale)
        pose("Body", x=-4.0 * raise_env + 7.0 * strike,
             y=1.5 * raise_env - 2.0 * strike,
             z=2.5 * raise_env - 2.5 * strike,
             up=(0.012 * raise_env - 0.006 * strike) * scale)
        pose("Neck", x=-10.0 * raise_env + 16.0 * strike,
             y=1.5 * raise_env - 1.5 * strike,
             z=2.0 * raise_env - 2.0 * strike)
        pose("Head", x=-10.0 * raise_env + 18.0 * strike,
             y=2.0 * raise_env - 2.0 * strike,
             z=3.0 * raise_env - 3.0 * strike)
        pose("Jaw", x=14.0 * raise_env + 2.0 * strike)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Ear" + side, x=-10.0 * raise_env - 5.0 * strike,
                 y=-s * (8.0 * raise_env + 3.0 * strike))
        # Negative x lifts the hanging trunk forward and up. In the charge it
        # continues over the head while the head itself drops.
        pose("Trunk1", x=-38.0 * raise_env - 34.0 * strike,
             z=3.0 * raise_env - 2.0 * strike)
        pose("Trunk2", x=-42.0 * raise_env - 38.0 * strike,
             z=4.0 * raise_env - 2.0 * strike)
        pose("Trunk3", x=-36.0 * raise_env - 42.0 * strike,
             z=4.0 * raise_env - 3.0 * strike)
        pose("Trunk4", x=-30.0 * raise_env - 46.0 * strike,
             z=4.0 * raise_env - 3.0 * strike)
        front = -14.0 * raise_env + 8.0 * strike
        back = 6.0 * raise_env - 3.0 * strike
        front_up = (0.012 * raise_env + 0.008 * strike) * scale
        pose("LegFL", x=front, up=front_up)
        pose("LegFR", x=front, up=front_up)
        pose("LegBL", x=back, up=0.003 * raise_env * scale)
        pose("LegBR", x=back, up=0.003 * raise_env * scale)
        pose("PawFL", x=-front)
        pose("PawFR", x=-front)
        pose("PawBL", x=-back)
        pose("PawBR", x=-back)
        pose("Tail1", x=9.0 * raise_env - 5.0 * strike,
             z=4.0 * raise_env - 1.0 * strike)
        pose("Tail2", x=6.0 * raise_env - 4.0 * strike,
             z=3.0 * raise_env - 1.0 * strike)
        pose("Tail3", x=4.0 * raise_env - 3.0 * strike,
             z=2.0 * raise_env - 1.0 * strike)

    elif clip == "Hit":
        # A direct hit from the front: the head and trunk recoil, the ears
        # flare, and the animal braces with a short backward step.
        legx = 3.0 * hurt
        pose("Root", up=0.006 * scale * hurt, forward=-0.055 * scale * hurt)
        pose("Body", x=-6.0 * hurt, y=1.5 * hurt, up=0.004 * scale * hurt)
        pose("Neck", x=-7.0 * hurt, y=2.0 * hurt)
        pose("Head", x=-10.0 * hurt, y=3.0 * hurt, z=-2.0 * hurt)
        pose("Jaw", x=5.0 * hurt)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            pose("Ear" + side, x=-11.0 * hurt, y=-s * 8.0 * hurt)
        pose("Trunk1", x=-6.0 * hurt, z=-2.0 * hurt)
        pose("Trunk2", x=-8.0 * hurt, z=-3.0 * hurt)
        pose("Trunk3", x=-10.0 * hurt, z=-4.0 * hurt)
        pose("Trunk4", x=-10.0 * hurt, z=-4.0 * hurt)
        pose("LegFL", x=legx, up=0.004 * scale * hurt)
        pose("LegFR", x=legx, up=0.004 * scale * hurt)
        pose("LegBL", x=legx, up=0.004 * scale * hurt)
        pose("LegBR", x=legx, up=0.004 * scale * hurt)
        pose("PawFL", x=-legx)
        pose("PawFR", x=-legx)
        pose("PawBL", x=-legx)
        pose("PawBR", x=-legx)
        pose("Tail1", x=-6.0 * hurt, z=3.0 * hurt)
        pose("Tail2", x=-4.0 * hurt, z=2.0 * hurt)
        pose("Tail3", x=-3.0 * hurt, z=2.0 * hurt)

    elif clip == "Death":
        # A long, heavy stagger and collapse onto the left flank. The trunk
        # and tail follow the fall; the legs fold and stop moving last.
        flop = smoothstep(0.14, 0.56, t)
        settle = smoothstep(0.56, 0.88, t)
        legfold = smoothstep(0.08, 0.38, t)
        leglift = 0.014 * scale * smoothstep(0.04, 0.18, t) * \
                  (1.0 - smoothstep(0.38, 0.68, t))
        jolt = sin(pi * smoothstep(0.0, 0.18, t))
        bounce = sin(pi * smoothstep(0.64, 0.88, t))
        twitch = sin(2.0 * pi * smoothstep(0.76, 0.94, t)) * \
                 (1.0 - smoothstep(0.88, 1.0, t))
        # Ear size varies by variant, so a scaled root drop alone leaves the
        # folded ear a few millimetres above or below the ground. Trim the
        # settle height per variant so the final hold rests exactly on the
        # floor (the trunk/body clearance is unchanged).
        death_trim = {
            "papa_elephant": 0.0,
            "mama_elephant": -0.0164,
            "elephant_calf": 0.0058,
        }[rig.key]
        pose("Root",
             x=2.0 * jolt + 4.0 * flop,
             y=80.0 * flop - 4.0 * bounce,
             z=4.0 * flop,
             up=(0.060 * jolt - 0.981 * settle +
                 0.060 * sin(pi * flop)) * scale + death_trim * settle,
             forward=(0.018 * jolt + 0.030 * flop) * scale)
        pose("Body", x=-3.0 * jolt + 8.0 * flop, y=-6.0 * flop,
             up=0.006 * jolt * scale)
        pose("Neck", x=-6.0 * jolt + 10.0 * flop, y=8.0 * flop)
        pose("Head", x=-8.0 * jolt + 12.0 * flop, y=10.0 * flop,
             z=-16.0 * flop)
        pose("Jaw", x=4.0 * jolt + 8.0 * flop)
        for s, side in ((1.0, "L"), (-1.0, "R")):
            ear_y = 145.0 if side == "L" else -9.0
            pose("Ear" + side, x=-8.0 * jolt - 16.0 * flop,
                 y=ear_y * flop)
        # The trunk lifts off the ground during the roll, then lies out.
        pose("Trunk1", x=-26.0 * flop, z=-12.0 * flop,
             up=0.02 * bounce * scale)
        pose("Trunk2", x=-22.0 * flop, z=-13.0 * flop)
        pose("Trunk3", x=-18.0 * flop, z=-14.0 * flop)
        pose("Trunk4", x=-14.0 * flop, z=-15.0 * flop)
        pose("LegFL", x=-10.0 * legfold + 3.0 * twitch,
             y=64.0 * legfold,
             up=0.028 * scale * legfold + leglift)
        pose("LegFR", x=-8.0 * legfold - 3.0 * twitch,
             y=9.0 * legfold,
             up=0.022 * scale * legfold + leglift)
        pose("LegBL", x=10.0 * legfold,
             y=58.0 * legfold,
             up=0.028 * scale * legfold + leglift)
        pose("LegBR", x=10.0 * legfold,
             y=7.0 * legfold,
             up=0.022 * scale * legfold + leglift)
        pose("PawFL", x=16.0 * legfold, y=-18.0 * legfold)
        pose("PawFR", x=18.0 * legfold, y=10.0 * legfold)
        pose("PawBL", x=16.0 * legfold, y=-14.0 * legfold)
        pose("PawBR", x=18.0 * legfold, y=8.0 * legfold)
        pose("Tail1", x=-18.0 * flop + 14.0 * bounce, z=-8.0 * flop)
        pose("Tail2", x=-13.0 * flop, z=-6.0 * flop)
        pose("Tail3", x=-9.0 * flop, z=-5.0 * flop)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    key = args[-1] if args and args[-1] in PALETTES else "mole"
    if key not in PALETTES:
        raise SystemExit("starter fauna key not found: %s" % key)
    rig.setup(key, PALETTES[key], "starter_fauna", fill=0)
    clip_lengths = CLIP_LENGTHS
    if key == "bee":
        tune_bee_materials(rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light)
        build_bee()
        build_animate = animate_bee
    elif key == "lamb":
        tune_lamb_materials(rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light)
        build_lamb()
        build_animate = animate_lamb
    elif key == "pig":
        tune_pig_materials(rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light)
        build_pig()
        build_animate = animate_pig
    elif key == "deer":
        tune_deer_materials(rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light)
        build_deer()
        build_animate = animate_deer
    elif key == "peacock":
        tune_peacock_materials(rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light)
        build_peacock()
        build_animate = animate_peacock
    elif key == "wolf":
        tune_wolf_materials(rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light)
        build_wolf()
        build_animate = animate_wolf
    elif key in ("bear", "mama_bear", "bear_cub"):
        tune_bear_materials(rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light)
        build_bear()
        build_animate = animate_bear
    elif key in ELEPHANT_CLIP_KEYS:
        tune_elephant_materials(rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light)
        build_elephant()
        build_animate = animate_elephant
        clip_lengths = ELEPHANT_CLIP_LENGTHS
    elif key == "duck":
        tune_duck_materials(rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light)
        build_duck()
        build_animate = animate_duck
    else:
        tune_mole_materials(rig.ink, rig.dark, rig.stone, rig.edge, rig.ivory, rig.light)
        build_mole()
        build_animate = animate
    lowest = ground_model()
    height = max(v.z for v in rig.verts)
    length = max(v.y for v in rig.verts) - min(v.y for v in rig.verts)
    info = rig.export(build_animate, clip_lengths=clip_lengths,
                      export_tangents=key in ELEPHANT_CLIP_KEYS)
    print("STARTER_FAUNA key=%s tris=%d bones=%d glb=%d height=%.3f length=%.3f loop_idle=%d loop_walk=%d loop_run=%d ground_shift=%.5f" % (
        key, info["triangles"], info["bones"], info["size"], height, length,
        clip_lengths["Idle"], clip_lengths["Walk"], clip_lengths["Run"], -lowest))


if __name__ == "__main__":
    main()
