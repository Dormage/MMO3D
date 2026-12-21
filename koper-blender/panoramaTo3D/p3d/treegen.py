"""Tree archetypes with branches and alpha leaf cards (the forms seen on the Koper office map).

A tree is a skeleton (trunk, limbs, twigs as tapered tubes with bark) and a crown of leaf-card clumps
(crossed quads with an alpha-cut texture of leaves or needles). The crown follows a per-form silhouette
(envelope: crown radius as a function of height in the crown); clumps sit in a shell under its surface so
sky shows through between them, and each clump hangs on a twig from the nearest limb.

Leaf cards get "volume" normals (mostly pointing out from the crown centre, a little of the card's own),
which shades the crown as one soft mass instead of a pile of flat quads. Cards are wound to face outward,
so viewers that flip normals on back faces (double-sided materials) still light the near side right.

make(form, variant) -> {"bark": (v, uv, f, n), "leaves": (v, uv, f, n), "ref": (H, R, CB), "foliage": kind, "bark_kind": kind}
at the form's reference size, z up; instances scale it to their measured height and crown radius.
leaf_atlas(kind) -> RGBA 2x2 atlas of sprays; bark_texture(kind) -> bark albedo with a height field.
"""
from __future__ import annotations

import zlib
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from . import textures as tx

# ---------------------------------------------------------------- forms


@dataclass
class Form:
    H: float  # reference height, crown radius, crown base (m)
    R: float
    CB: float
    env: tuple  # (t, e): crown radius / R at t = (z - CB) / (H - CB)
    foliage: str
    bark: str
    trunk: str = "split"  # split: trunk ends in limbs at the crown base; leader: runs to the top; multi: several stems
    trunk_r: float = 0.16
    stems: int = 1
    limbs: int = 5
    limb_t: tuple = (0.0, 0.25)  # where limbs leave the trunk (fraction of crown depth; leader forms spread them up the trunk)
    limb_reach: float = 0.7  # limb tip at this fraction of the envelope radius
    limb_rise: float = 0.35  # limb tip height above its start, fraction of crown depth (split forms)
    clumps: int = 40
    cards: int = 5  # cards per clump
    clump_r: float = 0.6  # m
    clump_flat: float = 1.0  # vertical / horizontal clump extent
    card: float = 1.0  # card size (m)
    shell: float = 0.9  # shell depth (m) under the envelope surface in which clumps sit
    orient: str = "out"  # out | pad (horizontal pads) | spray (drooping horizontal sprays) | up (vertical fronds)
    lean: float = 0.25  # random trunk lean (m at the crown base)
    jitter: float = 0.12  # random irregularity of the envelope per variant
    upper_bias: float = 0.0  # >0 puts more clumps on the top of the crown (umbrella)
    twig_r: float = 0.025
    tags: dict = field(default_factory=dict)


FORMS = {
    # Pinus pinea: bare (often curved) trunk splitting into several limbs that fan up and out to a broad,
    # flat-topped dome of separate needle pads; sky between the pads, branches visible from below.
    "stone_pine": Form(9.0, 3.8, 4.4, ((0, .6), (.1, .92), (.3, 1.0), (.6, .95), (.8, .75), (.93, .42), (1, 0)), "pine", "pine",
                       trunk="split", trunk_r=0.2, limbs=6, limb_reach=0.62, limb_rise=0.42, clumps=64, cards=9, clump_r=0.9,
                       clump_flat=0.5, card=1.5, shell=1.0, orient="pad", lean=0.5, upper_bias=1.2, twig_r=0.04,
                       tags={"species": "Pinus pinea", "leaf": "evergreen", "form": "umbrella"}),
    # Young stone pine (lawns, roundabouts, Ferrarska ulica): rounder and denser dome that has not flattened yet.
    "stone_pine_young": Form(7.0, 3.0, 3.0, ((0, .6), (.15, .92), (.4, 1.0), (.7, .88), (.9, .55), (1, 0)), "pine", "pine",
                             trunk="split", trunk_r=0.15, limbs=5, limb_reach=0.55, limb_rise=0.45, clumps=62, cards=9,
                             clump_r=0.7, clump_flat=0.75, card=1.25, shell=0.9, orient="pad", lean=0.35, upper_bias=0.3,
                             twig_r=0.03, tags={"species": "Pinus pinea", "leaf": "evergreen", "form": "umbrella-young"}),
    # Cedrus (deodara / atlantica): leader to the top, tiers of near-horizontal limbs with drooping tips, broad
    # base, ragged conical-irregular outline, blue-green flat sprays.
    "cedar": Form(12.0, 3.6, 1.2, ((0, .95), (.15, 1.0), (.45, .72), (.75, .42), (.92, .18), (1, 0)), "cedar", "dark",
                  trunk="leader", trunk_r=0.22, limbs=16, limb_t=(0.0, 0.85), limb_reach=0.8, limb_rise=0.05, clumps=85, cards=7,
                  clump_r=0.8, clump_flat=0.35, card=1.45, shell=1.0, orient="spray", lean=0.15, twig_r=0.035,
                  tags={"species": "Cedrus sp.", "leaf": "evergreen", "form": "conical-tiered"}),
    # Platanus x hispanica in the car parks: clear trunk, a few ascending limbs, rounded-oval open crown of
    # broad lobed leaves, light yellow-green turning yellow in September.
    "plane": Form(8.5, 3.0, 2.6, ((0, .45), (.15, .85), (.45, 1.0), (.75, .88), (.92, .55), (1, 0)), "plane", "plane",
                  trunk="split", trunk_r=0.15, limbs=5, limb_reach=0.6, limb_rise=0.5, clumps=80, cards=7, clump_r=0.75,
                  clump_flat=0.85, card=1.25, shell=0.9, orient="out", lean=0.2,
                  tags={"species": "Platanus x hispanica", "leaf": "deciduous", "form": "round"}),
    # Quercus ilex: short trunk or several stems, dense dark grey-green rounded crown down to low, lumpy outline.
    "holm_oak": Form(10.0, 3.6, 1.8, ((0, .6), (.12, .9), (.4, 1.0), (.7, .92), (.9, .6), (1, 0)), "oak", "dark",
                     trunk="split", trunk_r=0.2, limbs=6, limb_reach=0.55, limb_rise=0.45, clumps=100, cards=7, clump_r=0.85,
                     clump_flat=0.9, card=1.3, shell=0.8, orient="out", lean=0.15, jitter=0.16,
                     tags={"species": "Quercus ilex", "leaf": "evergreen", "form": "round-dense"}),
    # Cupressus sempervirens 'Stricta': narrow dark column with a pointed top, foliage down to the ground.
    "cypress": Form(14.0, 1.2, 0.4, ((0, .5), (.06, .85), (.35, .9), (.7, .62), (.9, .28), (1, 0)), "cypress", "dark",
                    trunk="leader", trunk_r=0.14, limbs=10, limb_t=(0.0, 0.85), limb_reach=0.45, limb_rise=0.25, clumps=150, cards=5,
                    clump_r=0.28, clump_flat=2.2, card=0.5, shell=0.45, orient="up", lean=0.05, jitter=0.06, twig_r=0.02,
                    tags={"species": "Cupressus sempervirens", "leaf": "evergreen", "form": "columnar"}),
    # Young car-park / plaza trees with a small round head on a clean stem (olive-like grey-green, often
    # silvery): lollipop.
    "street_small": Form(5.5, 1.7, 2.2, ((0, .5), (.2, .92), (.5, 1.0), (.8, .8), (1, 0)), "olive", "grey",
                         trunk="split", trunk_r=0.09, limbs=4, limb_reach=0.5, limb_rise=0.45, clumps=40, cards=7, clump_r=0.45,
                         clump_flat=0.9, card=0.9, shell=0.6, orient="out", lean=0.08, twig_r=0.018,
                         tags={"leaf": "evergreen", "form": "round-small"}),
    # Pinus nigra / halepensis on the institute lawns: crooked trunk, irregular dense clumps from low down,
    # dark green, uneven outline.
    "irregular_pine": Form(9.5, 3.2, 1.6, ((0, .75), (.2, 1.0), (.5, .9), (.75, .7), (.92, .4), (1, 0)), "pine_dark", "pine",
                           trunk="leader", trunk_r=0.2, limbs=11, limb_t=(0.0, 0.8), limb_reach=0.72, limb_rise=0.2, clumps=75, cards=8,
                           clump_r=0.75, clump_flat=0.6, card=1.35, shell=0.9, orient="pad", lean=0.45, jitter=0.2, twig_r=0.035,
                           tags={"leaf": "evergreen", "form": "irregular-conifer"}),
    # Multi-stem shrub-trees (hawthorn, young maples, cherry laurel): several stems from the ground, open
    # rounded head of small leaves.
    "shrub_tree": Form(4.5, 2.0, 0.7, ((0, .55), (.25, .95), (.55, 1.0), (.85, .7), (1, 0)), "small_leaf", "grey",
                       trunk="multi", stems=4, trunk_r=0.06, limbs=0, limb_reach=0.6, limb_rise=0.6, clumps=48, cards=7, clump_r=0.5,
                       clump_flat=0.9, card=0.85, shell=0.6, orient="out", lean=0.0, twig_r=0.015,
                       tags={"leaf": "deciduous", "form": "multi-stem"}),
}

# ---------------------------------------------------------------- geometry helpers


def _frames(pts):
    """Parallel-transport frames along a polyline: tangent, normal, binormal per point."""
    t = np.gradient(pts, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12
    ref = np.array([1.0, 0, 0]) if abs(t[0, 2]) > 0.9 else np.array([0, 0, 1.0])
    n = np.cross(t[0], ref)
    n /= np.linalg.norm(n)
    N, B = [n], [np.cross(t[0], n)]
    for i in range(1, len(pts)):
        n = N[-1] - np.dot(N[-1], t[i]) * t[i]
        n /= np.linalg.norm(n) + 1e-12
        N.append(n)
        B.append(np.cross(t[i], n))
    return t, np.array(N), np.array(B)


def tube(pts, radii, sides=6, u_scale=1.0):
    """Tapered tube along a polyline; end capped by shrinking to the last radius (twigs end thin anyway)."""
    pts = np.asarray(pts, float)
    _, N, B = _frames(pts)
    ang = np.linspace(0, 2 * np.pi, sides + 1)
    v, nrm, uv = [], [], []
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    for i, (p, r) in enumerate(zip(pts, radii)):
        for a in ang:
            d = np.cos(a) * N[i] + np.sin(a) * B[i]
            v.append(p + r * d)
            nrm.append(d)
            uv.append([a / (2 * np.pi) * u_scale * max(radii[0], 0.05) / 0.16, s[i] / 1.0])
    f = []
    m = sides + 1
    for i in range(len(pts) - 1):
        for j in range(sides):
            a0, a1, b0, b1 = i * m + j, i * m + j + 1, (i + 1) * m + j, (i + 1) * m + j + 1
            f += [[a0, a1, b1], [a0, b1, b0]]
    return np.array(v), np.array(uv), np.array(f), np.array(nrm)


def _bezier(p0, p1, p2, n):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2


def _merge(parts):
    vs, uvs, fs, ns, off = [], [], [], [], 0
    for v, uv, f, n in parts:
        vs.append(v)
        uvs.append(uv)
        fs.append(f + off)
        ns.append(n)
        off += len(v)
    return np.vstack(vs), np.vstack(uvs), np.vstack(fs), np.vstack(ns)


# ---------------------------------------------------------------- tree


def make(form: str, variant: int = 0):
    F = FORMS[form]
    rng = np.random.default_rng(zlib.crc32(f"{form}/{variant}".encode()))
    H, R, CB = F.H, F.R, F.CB
    depth = H - CB
    et, ee = np.array(F.env).T
    # per-variant irregularity: the envelope bulges on some sides (low-frequency in azimuth and height)
    k_az = rng.normal(0, 1, 3) * F.jitter
    ph = rng.uniform(0, 2 * np.pi, 3)
    off = rng.normal(0, 0.12 * R, 2) * (F.jitter / 0.12)  # crown offset (lopsided)

    def env(z, az):
        t = np.clip((z - CB) / depth, 0, 1)
        e = np.interp(t, et, ee)
        bump = 1 + k_az[0] * np.sin(az + ph[0]) + k_az[1] * np.sin(2 * az + ph[1]) + k_az[2] * np.sin(3 * az + 5 * t + ph[2])
        return e * R * bump

    def inside(p):
        q = p[..., :2] - off * np.clip((p[..., 2] - CB) / depth, 0, 1)[..., None]
        r = np.hypot(q[..., 0], q[..., 1])
        az = np.arctan2(q[..., 1], q[..., 0])
        ok = (p[..., 2] >= CB - 0.1 * depth) & (p[..., 2] <= H)
        return ok & (r <= env(p[..., 2], az))

    zc = CB + 0.45 * depth
    bark_parts, leaf_parts = [], []

    # trunk(s)
    lean = rng.normal(0, F.lean, 2)
    stems = []
    nst = F.stems if F.trunk == "multi" else 1
    for s in range(nst):
        if F.trunk == "multi":
            a = 2 * np.pi * s / nst + rng.uniform(-0.3, 0.3)
            base = np.array([np.cos(a) * 0.15, np.sin(a) * 0.15, 0.0])
            top = np.array([np.cos(a) * R * 0.45, np.sin(a) * R * 0.45, CB + depth * rng.uniform(0.45, 0.65)])
            mid = (base + top) / 2 + [0, 0, 0.4]
            pts = _bezier(base, mid, top, 7)
            r0 = F.trunk_r * rng.uniform(0.8, 1.15)
        else:
            top_z = H * 0.93 if F.trunk == "leader" else CB + 0.15 * depth
            top = np.array([*(lean + off), top_z])
            bend = np.array([*rng.normal(0, F.lean * 0.6, 2), top_z * 0.5])
            pts = _bezier(np.zeros(3), bend, top, 9 if F.trunk == "leader" else 7)
            r0 = F.trunk_r
        radii = np.linspace(r0 * 1.15, r0 * (0.18 if F.trunk == "leader" else 0.7), len(pts))
        radii[0] *= 1.3  # root flare
        stems.append((pts, radii))
        bark_parts.append(tube(pts, radii, sides=8))

    # limbs: polylines with radius, used as attachment for twigs
    limbs = [(p, r) for p, r in stems]
    if F.limbs:
        trunk_pts, trunk_r = stems[0]
        tz = trunk_pts[:, 2]
        golden = np.pi * (3 - np.sqrt(5))
        az0 = rng.uniform(0, 2 * np.pi)
        for k in range(F.limbs):
            if F.trunk == "leader":
                t0 = F.limb_t[0] + (F.limb_t[1] - F.limb_t[0]) * (k + rng.uniform(0, 1)) / F.limbs
            else:
                t0 = rng.uniform(*F.limb_t) if F.limb_t[1] > 0.0 else 0.0
            z0 = CB + t0 * depth if F.trunk == "leader" else trunk_pts[-1, 2] - rng.uniform(0, 0.5)
            i = int(np.clip(np.searchsorted(tz, z0), 1, len(tz) - 1))
            p0 = trunk_pts[i]
            az = az0 + k * golden + rng.uniform(-0.3, 0.3)
            z1 = min(z0 + F.limb_rise * depth * rng.uniform(0.7, 1.2), H - 0.15 * depth)
            reach = env(z1, az) * F.limb_reach * rng.uniform(0.8, 1.1)
            p2 = np.array([p0[0] * 0.3 + np.cos(az) * reach + off[0] * 0.5, p0[1] * 0.3 + np.sin(az) * reach + off[1] * 0.5, z1])
            if F.orient == "spray":  # cedar: limbs go out level and the tips droop
                p2[2] = z0 + rng.uniform(-0.3, 0.4)
                p1 = p0 + (p2 - p0) * 0.5 + [0, 0, 0.35]
            else:
                p1 = p0 + (p2 - p0) * np.array([0.35, 0.35, 0.75])
            pts = _bezier(p0, p1, p2, 5)
            r_start = float(trunk_r[i]) * (0.55 if F.trunk == "split" else 0.45)
            radii = np.linspace(r_start, max(r_start * 0.3, 0.02), len(pts))
            limbs.append((pts, radii))
            bark_parts.append(tube(pts, radii, sides=5 if r_start > 0.06 else 4))

    # clumps in the crown shell
    lo = np.array([-R * 1.5, -R * 1.5, CB - 0.1 * depth])
    hi = np.array([R * 1.5, R * 1.5, H])
    centres = []
    d = F.shell
    tries = 0
    while len(centres) < F.clumps and tries < 20000:
        tries += 1
        p = lo + rng.random(3) * (hi - lo)
        if not inside(p):
            continue
        out = p.copy()
        rad = p[:2] - off * np.clip((p[2] - CB) / depth, 0, 1)
        rad /= np.linalg.norm(rad) + 1e-9
        shell = not inside(p + np.r_[rad * d, 0]) or not inside(p + [0, 0, d * 0.8]) or not inside(p - [0, 0, d * 0.8])
        if not shell and rng.random() > 0.2:  # a few clumps inside so the crown is not hollow
            continue
        if F.upper_bias and rng.random() < F.upper_bias * 0.35 and inside(p + [0, 0, d * 0.8]):
            continue  # umbrella: thin out clumps under the crown (flat, open underside)
        if centres and np.min(np.linalg.norm(np.array(centres) - p, axis=1)) < F.clump_r * 0.7:
            continue
        centres.append(p)
    centres = np.array(centres)

    # twigs from the nearest limb point to each clump
    lp = np.vstack([p for p, _ in limbs])
    lr = np.concatenate([r for _, r in limbs])
    for c in centres:
        j = int(np.argmin(np.linalg.norm(lp - c, axis=1) + 0.3 * (lp[:, 2] > c[2])))
        a = lp[j]
        if np.linalg.norm(c - a) < 0.3:
            continue
        tip = c - (c - a) * 0.15
        mid = (a + tip) / 2 + [0, 0, 0.15 if F.orient != "spray" else 0.25]
        pts = _bezier(a, mid, tip, 3)
        r0 = min(float(lr[j]) * 0.6, F.twig_r * 1.6)
        bark_parts.append(tube(pts, np.linspace(r0, F.twig_r * 0.4, 3), sides=3))

    # leaf cards
    up = np.array([0, 0, 1.0])
    for ci, c in enumerate(centres):
        o_c = c - np.array([off[0] * 0.5, off[1] * 0.5, zc])
        o_c[2] *= R / max(depth * 0.5, 1e-6)
        o_c /= np.linalg.norm(o_c) + 1e-9
        for k in range(F.cards):
            p = c + rng.normal(0, 1, 3) * F.clump_r * np.array([0.5, 0.5, 0.5 * F.clump_flat])
            o = p - np.array([off[0] * 0.5, off[1] * 0.5, zc])
            o[2] *= R / max(depth * 0.5, 1e-6)  # ellipsoidal crown normal
            o /= np.linalg.norm(o) + 1e-9
            if F.orient == "pad":
                n = up * 1.0 + o * 0.6 + rng.normal(0, 0.35, 3)
            elif F.orient == "spray":
                n = up * 1.0 + o * 0.35 + rng.normal(0, 0.25, 3)
            elif F.orient == "up":
                n = o * 1.0 + rng.normal(0, 0.4, 3)
                n[2] *= 0.3
            else:
                n = o * 0.8 + rng.normal(0, 0.6, 3)
            n /= np.linalg.norm(n)
            if np.dot(n, o) < 0:
                n = -n
            # in-plane axes: for vertical fronds keep the card's long side up
            ref = up if abs(n[2]) < 0.9 else np.array([np.cos(ci), np.sin(ci), 0])
            ax = np.cross(n, ref)
            ax /= np.linalg.norm(ax)
            ay = np.cross(n, ax)  # ax x ay = n: the card's front faces out of the crown
            rot = rng.uniform(-0.6, 0.6) if F.orient == "up" else rng.uniform(0, 2 * np.pi)
            ax, ay = ax * np.cos(rot) + ay * np.sin(rot), -ax * np.sin(rot) + ay * np.cos(rot)
            s = F.card * rng.uniform(0.75, 1.25)
            w, h = s, s * (1.4 if F.orient == "up" else 1.0)
            q = np.array([p - ax * w / 2 - ay * h / 2, p + ax * w / 2 - ay * h / 2, p + ax * w / 2 + ay * h / 2, p - ax * w / 2 + ay * h / 2])
            if F.orient == "spray":  # drooping outer edge
                q[[1, 2], 2] -= 0.25 * s
            cell = rng.integers(4)
            u0, v0 = (cell % 2) * 0.5, (cell // 2) * 0.5
            flip = rng.random() < 0.5
            us = [u0 + 0.5, u0, u0, u0 + 0.5] if flip else [u0, u0 + 0.5, u0 + 0.5, u0]
            uv = np.array([[us[0], v0], [us[1], v0], [us[2], v0 + 0.5], [us[3], v0 + 0.5]])
            sn = 0.25 * n + 0.6 * o + 0.35 * up  # sky light from above: undersides not black
            sn /= np.linalg.norm(sn)
            leaf_parts.append((q, uv, np.array([[0, 1, 2], [0, 2, 3]]), np.repeat(sn[None], 4, 0)))

    return {"bark": _merge(bark_parts), "leaves": _merge(leaf_parts), "ref": (H, R, CB), "foliage": F.foliage,
            "bark_kind": F.bark, "tags": F.tags}


# ---------------------------------------------------------------- textures

LEAF_COLOURS = {  # (dark, light, accent, accent share) per foliage kind, from the September panoramas
    "pine": ((44, 72, 38), (122, 148, 80), (140, 150, 86), 0.1),
    "pine_dark": ((34, 56, 32), (92, 120, 66), (110, 122, 74), 0.08),
    "cedar": ((42, 66, 58), (118, 142, 120), (136, 154, 132), 0.15),
    "plane": ((62, 88, 32), (146, 158, 70), (178, 146, 60), 0.16),
    "oak": ((44, 58, 38), (108, 120, 82), (146, 150, 124), 0.25),
    "cypress": ((20, 36, 20), (58, 80, 40), (70, 86, 46), 0.1),
    "olive": ((80, 98, 68), (150, 162, 124), (186, 194, 170), 0.3),
    "small_leaf": ((62, 94, 40), (140, 168, 80), (160, 130, 66), 0.12),
    # kinds for p3d.plantgen presets (lime, broadleaf, ash, shrubs, hedges, palm)
    "lime": ((56, 84, 30), (146, 166, 70), (170, 170, 84), 0.12),
    "maple": ((48, 74, 30), (124, 148, 60), (150, 150, 70), 0.1),
    "ash": ((62, 90, 38), (150, 170, 88), (170, 168, 96), 0.1),
    "laurel": ((26, 48, 24), (96, 128, 62), (156, 176, 124), 0.18),
    "oleander": ((38, 60, 30), (108, 132, 74), (214, 112, 150), 0.06),
    "pittosporum": ((50, 74, 38), (132, 152, 96), (164, 176, 128), 0.15),
    "box": ((34, 58, 26), (102, 128, 58), (128, 140, 70), 0.1),
    "juniper": ((68, 98, 60), (150, 176, 114), (160, 172, 122), 0.12),
    "fir": ((26, 48, 32), (82, 110, 74), (98, 120, 84), 0.1),
    "palm": ((48, 74, 34), (132, 152, 80), (156, 148, 84), 0.12),
    # nw-street kinds (models/nw_street_vegetation_c.py): catalpa (big pale heart leaves, hanging bean pods), Judas tree
    # (blue-green kidney leaves, red-brown pods), poplar (glossy triangular leaves), giant reed (long strap leaves)
    "catalpa": ((96, 118, 44), (196, 204, 104), (132, 118, 64), 0.1),
    "cercis": ((74, 104, 50), (168, 186, 112), (140, 80, 58), 0.16),
    "poplar": ((72, 98, 52), (164, 180, 118), (182, 188, 150), 0.18),
    "reed": ((96, 124, 60), (182, 196, 122), (196, 186, 132), 0.15),
    "pine_lit": ((82, 120, 60), (180, 204, 120), (184, 190, 112), 0.1),  # stone pines in full sun (nw-street)
}

# broadleaf sprays: leaf length (fraction of the card), width / length, leaves per card, lobes (0: entire)
BROADLEAF = {"plane": (0.17, 1.0, 48, 5), "oak": (0.07, 0.55, 300, 0), "olive": (0.11, 0.2, 190, 0), "small_leaf": (0.085, 0.5, 200, 0),
             "lime": (0.13, 0.85, 90, 0), "maple": (0.13, 1.0, 70, 5), "ash": (0.075, 0.32, 260, 0), "laurel": (0.15, 0.38, 80, 0),
             "oleander": (0.18, 0.14, 110, 0), "pittosporum": (0.09, 0.5, 170, 0), "box": (0.045, 0.6, 420, 0),
             "catalpa": (0.095, 0.72, 150, 0), "cercis": (0.055, 0.85, 320, 0), "poplar": (0.055, 0.8, 330, 0)}


def _col(rng, kind, light=None):
    dk, lt, acc, share = LEAF_COLOURS[kind]
    t = rng.random() if light is None else light
    c = np.array(dk) + (np.array(lt) - dk) * t
    if rng.random() < share:
        c = c * 0.5 + np.array(acc) * 0.5
    return tuple(int(x) for x in np.clip(c + rng.normal(0, 5, 3), 0, 255))


def _leaf_poly(cx, cy, length, width, ang, lobes=0):
    t = np.linspace(0, np.pi, 14)
    if lobes:  # palmate (plane): star-like outline around the blade centre
        a = np.linspace(0, 2 * np.pi, 41)
        r = length * 0.5 * (0.5 + 0.5 * np.abs(np.cos(a * lobes / 2)) ** 2.5)
        pts = np.c_[np.cos(a) * r, np.sin(a) * r * 0.95 + length * 0.1]
    else:
        x = np.r_[np.cos(t) * length / 2, -np.cos(t) * length / 2]
        y = np.r_[np.sin(t) * width / 2, -np.sin(t) * width / 2]
        pts = np.c_[x + length / 2, y]
    c, s = np.cos(ang), np.sin(ang)
    return [(cx + px * c - py * s, cy + px * s + py * c) for px, py in pts]


def _spray(kind, seed, S=1024):
    """One card's worth of foliage, drawn at 2x and returned as RGBA S/2."""
    rng = np.random.default_rng(seed)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    twig = (78, 62, 48, 255)
    if kind in ("pine", "pine_dark", "pine_lit"):
        # dense needle brushes at the ends of short shoots, fanning out from the bottom of the card
        nb = int(rng.integers(9, 13))
        for b in range(nb):
            bx, by = S * rng.uniform(0.22, 0.78), S * rng.uniform(0.2, 0.72)
            dr.line([(S * 0.5 + rng.uniform(-40, 40), S * 0.98), (bx, by)], fill=twig, width=9)
        for b in range(nb):
            bx, by = S * rng.uniform(0.22, 0.78), S * rng.uniform(0.2, 0.72)
            for k in range(110):
                a = rng.uniform(0, 2 * np.pi)
                L = S * rng.uniform(0.07, 0.15)
                t = 0.5 + 0.5 * np.sin(a) * -1  # upper needles catch the light
                c0 = _col(rng, kind, 0.1 + 0.2 * t)
                c1 = _col(rng, kind, 0.3 + 0.7 * t * rng.uniform(0.6, 1))
                x1, y1 = bx + np.cos(a) * L, by + np.sin(a) * L
                xm, ym = bx + np.cos(a) * L * 0.5, by + np.sin(a) * L * 0.5
                dr.line([(bx, by), (xm, ym)], fill=c0, width=5)
                dr.line([(xm, ym), (x1, y1)], fill=c1, width=4)
    elif kind in ("cedar", "fir"):
        # flat branchlets: main twigs across, side twigs, dense short-shoot rosettes all along them
        shoots = []
        for m in range(2):
            y0 = S * (0.38 + 0.22 * m) + rng.uniform(-30, 30)
            dr.line([(S * 0.02, y0 - S * 0.05), (S * 0.5, y0), (S * 0.97, y0 + S * 0.12)], fill=twig, width=8)
            for k in range(13):
                t = (k + 0.5) / 13
                x, y = S * (0.05 + 0.9 * t), y0 + S * 0.1 * (t - 0.4) ** 2
                for sgn in (-1, 1):
                    L = S * (0.3 - 0.18 * t) * rng.uniform(0.7, 1.1)
                    ex, ey = x + L * 0.55, y + sgn * L * 0.75 + L * 0.2
                    dr.line([(x, y), (ex, ey)], fill=twig, width=5)
                    for u in np.linspace(0.1, 1, 6):
                        shoots.append((x + (ex - x) * u, y + (ey - y) * u))
                shoots.append((x, y))
        for sx, sy in shoots:
            for k in range(22):
                a = rng.uniform(0, 2 * np.pi)
                L = S * rng.uniform(0.028, 0.05)
                dr.line([(sx, sy), (sx + np.cos(a) * L, sy + np.sin(a) * L)], fill=_col(rng, kind, 0.3 + 0.7 * max(0, -np.sin(a))), width=5)
    elif kind == "palm":
        # one pinnate frond per cell: rachis up the middle of the card, leaflets angled up and out on both sides
        dr.line([(S * 0.5, S * 0.99), (S * 0.5, S * 0.02)], fill=twig, width=8)
        for k in range(60):
            t = (k + 0.5) / 60
            y = S * (0.97 - 0.94 * t)
            L = S * 0.47 * (1 - 0.75 * t ** 1.5) * rng.uniform(0.85, 1.05)
            for sgn in (-1, 1):
                a = -np.pi / 2 + sgn * rng.uniform(0.95, 1.2)
                x1, y1 = S * 0.5 + np.cos(a) * L, y + np.sin(a) * L
                w = int(max(7, 22 * (1 - 0.6 * t)))
                dr.line([(S * 0.5, y), (x1, y1)], fill=_col(rng, kind, rng.uniform(0.2, 1.0)), width=w)
    elif kind == "reed":
        # giant reed: a few canes up the card, long arching strap leaves off them
        for c in range(3):
            x0 = S * rng.uniform(0.3, 0.7)
            top = (x0 + rng.uniform(-60, 60), S * rng.uniform(0.02, 0.12))
            dr.line([(x0, S * 0.99), top], fill=(150, 150, 96, 255), width=8)
            for k in range(9):
                t = rng.uniform(0.1, 0.95)
                bx, by = x0 + (top[0] - x0) * t, S * 0.99 + (top[1] - S * 0.99) * t
                sgn = rng.choice([-1, 1])
                L = S * rng.uniform(0.25, 0.45)
                pts = []
                for u in np.linspace(0, 1, 8):
                    pts.append((bx + sgn * L * 0.55 * u, by - L * 1.0 * u + L * 0.55 * u * u))
                col = _col(rng, kind, rng.uniform(0.2, 1.0))
                for (x1, y1), (x2, y2), u in zip(pts[:-1], pts[1:], np.linspace(1, 0.2, 7)):
                    dr.line([(x1, y1), (x2, y2)], fill=col, width=int(4 + 14 * u))
    elif kind in ("cypress", "juniper"):
        # ragged cloud of tiny scale sprays, denser in the middle: neighbouring cards merge into one column
        for g in range(5):
            gx, gy = S * rng.uniform(0.3, 0.7), S * rng.uniform(0.25, 0.75)
            for k in range(320):
                x = gx + rng.normal(0, 0.13 * S)
                y = gy + rng.normal(0, 0.17 * S)
                if not (0.03 * S < x < 0.97 * S and 0.03 * S < y < 0.97 * S):
                    continue
                r = S * rng.uniform(0.007, 0.016)
                c = _col(rng, kind, rng.uniform(0, 1) * (0.4 + 0.6 * (y < gy)))
                dr.ellipse([x - r, y - r * 1.6, x + r, y + r * 1.6], fill=c)
    else:
        # broadleaf: forking twig, leaves along it
        size, width, n, lobes = BROADLEAF[kind]
        branches = []
        nb = int(rng.integers(5, 8))
        for b in range(nb):
            a = -np.pi / 2 + (b / (nb - 1) - 0.5) * 2.0 + rng.uniform(-0.15, 0.15)
            L = S * rng.uniform(0.5, 0.78)
            p0 = np.array([S * 0.5, S * 0.98])
            p1 = p0 + [np.cos(a) * L, np.sin(a) * L]
            dr.line([tuple(p0), tuple(p1)], fill=twig, width=7)
            branches.append((p0, p1))
        for k in range(n):
            p0, p1 = branches[k % len(branches)]
            t = rng.uniform(0.25, 1.0)
            base = p0 + (p1 - p0) * t
            a = np.arctan2(*(p1 - p0)[::-1]) + rng.choice([-1, 1]) * rng.uniform(0.4, 1.3)
            L = S * size * rng.uniform(0.75, 1.2)
            tipdir = np.array([np.cos(a), np.sin(a)])
            stalk = base + tipdir * L * (0.25 if lobes else 0.08)
            dr.line([tuple(base), tuple(stalk)], fill=twig, width=3)
            light = rng.random()
            dr.polygon(_leaf_poly(*stalk, L, L * width, a, lobes), fill=_col(rng, kind, light))
            # lit half and midrib
            dr.polygon(_leaf_poly(*stalk, L * 0.92, L * width * 0.45, a - 0.12, lobes), fill=_col(rng, kind, min(1, light + 0.25)))
            dr.line([tuple(stalk), tuple(stalk + tipdir * L * (0.45 if lobes else 0.9))], fill=_col(rng, kind, light * 0.5), width=2)
    im = im.resize((S // 2, S // 2), Image.LANCZOS)
    a = np.asarray(im).astype(float)
    # bleed colour into transparent pixels so mip-maps don't fringe dark or black
    rgb, al = a[..., :3], a[..., 3:] / 255
    blur_rgb = np.asarray(Image.fromarray((rgb * al).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6)), float)
    blur_a = np.asarray(Image.fromarray((al[..., 0] * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6)), float)[..., None] / 255
    fill = blur_rgb / np.maximum(blur_a, 1e-3)
    rgb = np.where(al > 0.5, rgb, fill)
    return np.dstack([np.clip(rgb, 0, 255), a[..., 3]]).astype(np.uint8)


def leaf_atlas(kind: str, seed: int = 0) -> Image.Image:
    """2x2 atlas of four different sprays (RGBA, 1024 px), alpha cut at 0.5."""
    from .plantgen import CLUMP_LEAVES, clump_atlas

    if kind in CLUMP_LEAVES:  # big-leaf kinds: rosettes of whole leaves, sunlit and shaded cells (p3d.plantgen)
        return clump_atlas(kind, seed)
    cells =[_spray(kind, seed * 10 + k) for k in range(4)]
    top = np.hstack(cells[:2])
    bottom = np.hstack(cells[2:])
    # card v runs upwards, image rows downwards: put cells 0,1 in the bottom row of the image
    return Image.fromarray(np.vstack([bottom, top]), "RGBA")


BARK = {  # base colour, kind
    "pine": ((118, 80, 62), "plates"),
    "dark": ((76, 68, 62), "plates"),
    "grey": ((104, 100, 92), "smooth"),
    "plane": ((150, 146, 118), "mottled"),
    "palm": ((112, 92, 70), "plates"),
}


def bark_texture(kind: str) -> Image.Image:
    base, style = BARK[kind]
    if style == "plates":
        return tx.bark(base, plates=7 if kind == "pine" else 11)
    n = 256
    if style == "smooth":
        h = np.clip(0.5 + 0.18 * tx._periodic_noise(n, 1.6, 7) + 0.08 * tx._periodic_noise(n, 0.8, 8), 0, 1)
        return tx._img(np.asarray(base, float)[None, None] * (0.75 + 0.5 * h)[..., None], relief=0.006, height=h)
    # plane: patches of grey-olive, cream and khaki where the bark flakes off
    p = tx._periodic_noise(n, 2.4, 9)
    cols = np.array([(118, 116, 92), (196, 190, 160), (150, 146, 112), (98, 100, 80)], float)
    idx = np.digitize(p, [-0.7, 0.0, 0.6])
    a = cols[idx] * (0.92 + 0.08 * tx._periodic_noise(n, 1.0, 10))[..., None]
    return tx._img(a, relief=0.004, height=(idx / 3.0))
