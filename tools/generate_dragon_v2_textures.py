"""Generate PBR texture sets for the Black Dragon v2.

    python3 tools/generate_dragon_v2_textures.py --size 2048

Outputs albedo/normal/roughness (+height) maps into art/black_dragon/v2/textures.
The scale and wing sets are designed to tile; texture-space orientation is +V up
(OpenGL green-up normal maps).
"""
import argparse, math
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

ap = argparse.ArgumentParser()
ap.add_argument('--size', type=int, default=2048)
ap.add_argument('--out', default=None)
args = ap.parse_args()
N = args.size
ROOT = Path(__file__).resolve().parents[1]
OUT = Path(args.out) if args.out else ROOT / 'art/black_dragon/v2/textures'
OUT.mkdir(parents=True, exist_ok=True)

# ------------------------------------------------------------------ utils
def periodic_noise(x, y, res, seed):
    rng = np.random.default_rng(seed)
    g = rng.standard_normal((res, res)).astype(np.float32)
    fx, fy = x * res, y * res
    i = np.floor(fx).astype(np.int32); j = np.floor(fy).astype(np.int32)
    a = (fx - i).astype(np.float32); b = (fy - j).astype(np.float32)
    i0, j0 = i % res, j % res
    i1, j1 = (i + 1) % res, (j + 1) % res
    return (g[j0, i0] * (1 - a) * (1 - b) + g[j0, i1] * a * (1 - b)
            + g[j1, i0] * (1 - a) * b + g[j1, i1] * a * b).astype(np.float32)


def fbm_grid(x, y, base, seed, octaves=4, persistence=.5):
    out = np.zeros_like(x, dtype=np.float32)
    amp = 1.0; total = 0.0
    for o in range(octaves):
        out += amp * periodic_noise(x, y, base * (2 ** o), seed + o * 13)
        total += amp; amp *= persistence
    return out / total


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def normal_from_height(h, strength=8.0, blur=0.8):
    if blur > 0:
        h = gaussian_filter(h, blur, mode='wrap')
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * .5
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * .5
    # image rows go down; +V is up. tangent normal = (-dh/du, -dh/dv, 1)
    nx = -dx * strength
    ny = dy * strength
    nz = np.ones_like(nx)
    l = np.sqrt(nx * nx + ny * ny + nz * nz)
    return np.stack((nx / l * .5 + .5, ny / l * .5 + .5, nz / l * .5 + .5), axis=2).astype(np.float32)


def save_rgb(name, arr):
    arr = np.clip(arr, 0, 1)
    Image.fromarray((arr * 255 + .5).astype(np.uint8), 'RGB').save(OUT / name)


def save_gray(name, arr):
    arr = np.clip(arr, 0, 1)
    Image.fromarray((arr * 255 + .5).astype(np.uint8), 'L').save(OUT / name)


def mix(a, b, t):
    return a[None, None, :] * (1 - t[..., None]) + b[None, None, :] * t[..., None]


# ------------------------------------------------------------------ scales
def build_scales(n):
    COLS, ROWS = 14, 18
    y, x = np.mgrid[0:n, 0:n] / n
    X, Y = x * COLS, y * ROWS
    Yc = Y - .5
    j0 = np.floor(Yc).astype(np.int32)
    rng = np.random.default_rng(1234)
    jx = rng.normal(0, .065, (ROWS, COLS)).astype(np.float32)
    jy = rng.normal(0, .065, (ROWS, COLS)).astype(np.float32)
    sx = np.clip(rng.normal(1, .11, (ROWS, COLS)), .75, 1.25).astype(np.float32)
    sy = np.clip(rng.normal(1, .11, (ROWS, COLS)), .75, 1.25).astype(np.float32)
    rot = rng.normal(0, .18, (ROWS, COLS)).astype(np.float32)
    hue = rng.random((ROWS, COLS)).astype(np.float32)
    bright = rng.normal(1, .10, (ROWS, COLS)).astype(np.float32)
    present = (rng.random((ROWS, COLS)) > .01).astype(np.float32)
    best_h = np.zeros((n, n), dtype=np.float32)
    best_z = np.full((n, n), -1e9, dtype=np.float32)
    best_hue = np.zeros((n, n), dtype=np.float32)
    best_bright = np.ones((n, n), dtype=np.float32)
    for dj in (-1, 0, 1):
        j = j0 + dj
        jm = j % ROWS
        offset = .5 * (j % 2)
        Xr = X - offset - .5
        i0 = np.floor(Xr).astype(np.int32)
        for k in (0, 1):
            i = i0 + k
            im = i % COLS
            dx = Xr - i - jx[jm, im]
            dy = Yc - j - jy[jm, im]
            ang = rot[jm, im]; ca = np.cos(ang); sa = np.sin(ang)
            dxr = dx * ca + dy * sa
            dyr = -dx * sa + dy * ca
            rx = .455 * sx[jm, im]; ry = .78 * sy[jm, im]
            v = dyr / ry
            wenv = np.sqrt(np.clip(1 - v * v, 0, 1))
            ww = wenv * (1 - .32 * np.clip(v, 0, 1))
            u = dxr / np.maximum(rx * ww, 1e-5)
            h = np.clip(1 - u * u, 0, 1) * (1 - np.clip(v * v, 0, 1))
            h += .24 * np.exp(-(dxr / (rx * .10)) ** 2) * wenv
            h += .11 * np.exp(-((v - .76) / .10) ** 2) * np.clip(1 - u * u, 0, 1)
            inside = (np.abs(v) < 1) & (np.abs(dxr) < rx * np.maximum(ww, 1e-5))
            h = np.where(inside & (present[jm, im] > 0), h, 0).astype(np.float32)
            zkey = (j - j0) * 1.2
            win = (h > 0) & (zkey > best_z)
            best_h = np.where(win, h, best_h)
            best_z = np.where(win, zkey, best_z)
            best_hue = np.where(win, hue[jm, im], best_hue)
            best_bright = np.where(win, bright[jm, im], best_bright)
    # fine surface detail
    fine = fbm_grid(x, y, 96, 42, 3)
    h = gaussian_filter(best_h, .65, mode='wrap')
    h += .025 * fine
    h = np.clip(h, 0, 1.25)
    # albedo: near-black obsidian, blue-violet sheen
    sh = smoothstep(.06, .95, h)
    crev = np.array([.012, .011, .019], dtype=np.float32)
    mid = np.array([.052, .048, .076], dtype=np.float32)
    high = np.array([.20, .18, .28], dtype=np.float32)
    alb = mix(crev, mid, smoothstep(.02, .55, h))
    alb = alb * (1 - smoothstep(.55, 1.05, h)[..., None]) + high[None, None, :] * smoothstep(.55, 1.05, h)[..., None]
    # per-scale brightness / cool-warm tint
    alb *= (best_bright * (0.90 + 0.18 * sh))[..., None]
    alb[..., 0] *= (0.92 + .16 * best_hue)
    alb[..., 2] *= (0.94 + .12 * (1 - best_hue))
    m = fbm_grid(x, y, 3, 333, 4)
    ps = fbm_grid(x, y, 6, 444, 3)
    alb[..., 0] += .010 * m
    alb[..., 1] += .009 * m
    alb[..., 2] += .018 * m
    # a touch of blue/green oxidation in crevices
    alb += np.array([.004, .008, .014], dtype=np.float32) * (1 - sh)[..., None]
    # worn scale edges catch the light
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * .5
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * .5
    edge = np.clip(np.sqrt(gx * gx + gy * gy) * 5.0, 0, 1)
    alb = alb * (1 - .10 * edge[..., None]) + np.array([.30, .27, .40], dtype=np.float32)[None, None, :] * (.10 * edge[..., None])
    alb = np.clip(alb, 0, 1)
    # roughness: glossy scale crowns, matte crevices
    rough = .38 + .40 * (1 - smoothstep(.10, .95, h)) + .09 * fine + .05 * ps
    rough = np.clip(rough, .18, .94).astype(np.float32)
    # AO (crevice darkening)
    ao = .42 + .58 * smoothstep(.0, .72, gaussian_filter(best_h, 4.0, mode='wrap'))
    ao = np.clip(ao, 0, 1)
    normal = normal_from_height(h, strength=4.5, blur=.7)
    return alb, normal, rough, np.clip(h / 1.25, 0, 1), ao


# ------------------------------------------------------------------ wing membrane
def build_wing(n):
    y, x = np.mgrid[0:n, 0:n] / n
    # general leathery fbm + wrinkles
    base = fbm_grid(x, y, 5, 71, 5)
    fine = fbm_grid(x, y, 40, 91, 3)
    # directional veins: ridged noise stretched roughly vertically and diagonally
    veinf = fbm_grid(x, y, 6, 201, 5)
    ridge = (1 - np.abs(veinf)) ** 7.0
    vein2 = fbm_grid(x, y, 11, 301, 4)
    ridge2 = (1 - np.abs(vein2)) ** 9.0
    veins = np.clip(ridge * .9 + ridge2 * .45, 0, 1)
    # raise main veins and thin secondary network
    h = .30 + .13 * base + .06 * fine + .43 * veins
    # fine wrinkles
    h += .04 * fbm_grid(x, y, 80, 55, 2)
    h = gaussian_filter(h, .5, mode='wrap')
    alb = mix(np.array([.060, .045, .080], dtype=np.float32),
              np.array([.225, .165, .29], dtype=np.float32),
              smoothstep(.22, .78, base + .15 * veins))
    # darker wet veins
    alb *= (1 - .35 * vein2[..., None] ** 2)
    # subtle purplish mottling
    m = fbm_grid(x, y, 4, 777, 4)
    alb[..., 0] += .012 * m; alb[..., 1] += .006 * m; alb[..., 2] += .025 * m
    alb = np.clip(alb, 0, 1)
    # leathery sheen: thinner panels smoother in patches
    rough = .58 + .20 * (1 - base) + .10 * fine - .12 * veins
    rough = np.clip(rough, .28, .90)
    normal = normal_from_height(h, strength=4.5, blur=.8)
    ao = np.clip(.45 + .55 * smoothstep(0, .8, h), 0, 1)
    return alb, normal, rough, np.clip(h, 0, 1), ao


# ------------------------------------------------------------------ horn / claw
def build_horn(n):
    y, x = np.mgrid[0:n, 0:n] / n
    # longitudinal flow lines + transverse growth rings
    flow = fbm_grid(x * 3.0, y * .35, 5, 88, 4)
    rings = fbm_grid(x * .6, y * 7.0, 6, 99, 3)
    fine = fbm_grid(x, y, 80, 111, 3)
    h = .42 + .22 * flow + .14 * rings + .05 * fine
    # sharp longitudinal ridges from a periodic stripe field
    stripes = (0.5 + 0.5 * np.sin((x * 46 + .8 * flow * 3) * 2 * np.pi))
    h += .10 * (stripes ** 2)
    h = gaussian_filter(h, .5, mode='wrap')
    alb = mix(np.array([.030, .024, .034], dtype=np.float32),
              np.array([.21, .17, .22], dtype=np.float32),
              smoothstep(.35, .85, h))
    alb[..., 1] += .012 * fbm_grid(x, y, 9, 202, 3)
    alb[..., 2] += .02 * flow
    alb = np.clip(alb, 0, 1)
    rough = .32 + .35 * (1 - h) + .12 * fine
    rough = np.clip(rough, .20, .72)
    normal = normal_from_height(h, strength=5.0, blur=.6)
    return alb, normal, rough, np.clip(h, 0, 1), None


# ------------------------------------------------------------------ teeth
def build_teeth(n):
    y, x = np.mgrid[0:n, 0:n] / n
    base = fbm_grid(x, y, 5, 313, 4)
    fine = fbm_grid(x, y, 60, 411, 3)
    cracks = (np.abs(fbm_grid(x * 3, y * .7, 9, 512, 4)) < .035).astype(np.float32)
    cracks = gaussian_filter(cracks, 1.3, mode='wrap')
    h = .5 + .10 * base + .03 * fine - .18 * cracks
    alb = mix(np.array([.105, .085, .060], dtype=np.float32),
              np.array([.58, .52, .38], dtype=np.float32),
              np.clip(.55 + .2 * base + .12 * fine - .3 * cracks, 0, 1))
    alb[..., 0] += .02 * base; alb[..., 1] += .012 * base
    alb = np.clip(alb, 0, 1)
    rough = .30 + .20 * (1 - base) + .10 * cracks
    normal = normal_from_height(h, strength=1.8, blur=.7)
    return alb, normal, np.clip(rough, .2, .7), np.clip(h, 0, 1), None


# ------------------------------------------------------------------ maw / tongue
def build_maw(n):
    y, x = np.mgrid[0:n, 0:n] / n
    base = fbm_grid(x, y, 7, 611, 5)
    cells = fbm_grid(x, y, 23, 711, 3)
    vein = (1 - np.abs(fbm_grid(x, y, 5, 811, 4))) ** 8
    h = .45 + .13 * base + .06 * cells + .25 * vein
    alb = mix(np.array([.10, .018, .035], dtype=np.float32),
              np.array([.46, .12, .16], dtype=np.float32),
              smoothstep(.30, .85, base + .25 * vein))
    alb[..., 2] += .05 * fbm_grid(x, y, 3, 901, 3)
    alb = np.clip(alb, 0, 1)
    rough = .20 + .19 * (1 - base) + .07 * cells
    normal = normal_from_height(h, strength=2.4, blur=.8)
    return alb, normal, np.clip(rough, .12, .5), np.clip(h, 0, 1), None


def write_set(prefix, builder, height=False, ao=False):
    print('building', prefix, 'at', N)
    alb, nrm, rough, h, ao_arr = builder(N)
    save_rgb(prefix + '_albedo.png', alb)
    save_rgb(prefix + '_normal.png', nrm)
    save_gray(prefix + '_roughness.png', rough)
    if height: save_gray(prefix + '_height.png', h)
    if ao and ao_arr is not None: save_gray(prefix + '_ao.png', ao_arr)


if __name__ == '__main__':
    write_set('scale', build_scales, height=True, ao=True)
    write_set('wing', build_wing, height=True, ao=True)
    write_set('horn', build_horn, height=True)
    write_set('teeth', build_teeth, height=True)
    write_set('maw', build_maw, height=True)
    print('done', OUT)
