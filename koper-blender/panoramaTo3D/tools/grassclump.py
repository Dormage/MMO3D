"""Light grass clumps for scattering in Unreal: individual curved blades, vertex-coloured, a few hundred triangles.

    uv run python -m tools.grassclump      -> out/ue/assets/grass_{mown_a,mown_b,rough_a}.glb

Mown lawn: 5-9 cm blades in a 12 cm tuft, dense; rough grass: 12-28 cm, looser, some leaning and drier tips.
Colour lives in the vertex colours (darker base, lighter tip); UE's M_KoperGrass multiplies a per-instance tint.
Origin at the clump's foot, z up (glTF y up), metres. No imagery involved.

Patches (PATCHES, -> out/ue/assets/grass_patch_*.glb) are the lawn itself rather than tufts on a texture: a
0.6 m disc (thinning to its rim) with ~1500 blades (1.7x the tuft blade width: thin blades alias) (a few longer stalks and dry blades), for Nanite and a full cover at ~4 per m2 (tools.ueexport --grass-patches). Their vertex colours are
data for M_KoperGrass2, not colours: R = brightness from root (0.5) to tip (1), G = dry (0 green .. 1 straw), B = a
per-blade jitter; the green comes from the ground colour under each patch (the photo's lawn colour, per instance).
Normals lean towards up, so a lawn shades softly instead of as single blades.
"""
from __future__ import annotations

import numpy as np
import trimesh

from tools.common import ROOT

KINDS = {
    #            blades  height_m      radius  lean  base colour        tip colour         dry share  seed
    "mown_a": (44, (0.045, 0.085), 0.07, 0.35, (52, 78, 30), (118, 146, 62), 0.05, 1),
    "mown_b": (36, (0.04, 0.075), 0.08, 0.45, (58, 82, 34), (128, 150, 70), 0.10, 2),
    "rough_a": (34, (0.12, 0.28), 0.10, 0.6, (60, 80, 36), (150, 156, 86), 0.25, 3),
}


def blade(rng, h, root, lean, c0, c1, segs=3, wmul=1.0):
    w = rng.uniform(0.0035, 0.006) * (1.6 if h > 0.1 else 1.0) * wmul
    yaw = rng.uniform(0, 2 * np.pi)
    face = rng.uniform(0, 2 * np.pi)  # blade's flat side
    bend = rng.uniform(0.2, 1.0) * lean
    d = np.array([np.cos(yaw), np.sin(yaw), 0.0])
    side = np.array([np.cos(face), np.sin(face), 0.0])
    verts, cols = [], []
    for i in range(segs + 1):
        t = i / segs
        p = np.array([root[0], root[1], 0.0]) + d * bend * h * t * t + np.array([0, 0, h * t * (1 - 0.15 * bend * t)])
        hw = w * (1 - t) * 0.5 + (0.0004 if i == segs else 0)
        c = np.array(c0) * (1 - t) + np.array(c1) * t
        verts += [p - side * hw, p + side * hw]
        cols += [c, c]
    faces = []
    for i in range(segs):
        a = 2 * i
        faces += [[a, a + 1, a + 3], [a, a + 3, a + 2]]
    return np.array(verts), np.array(faces), np.array(cols)


def clump(kind):
    n, (h0, h1), r, lean, c0, c1, dry, seed = KINDS[kind]
    rng = np.random.default_rng(seed)
    V, F, C = [], [], []
    for _ in range(n):
        ang, rad = rng.uniform(0, 2 * np.pi), r * np.sqrt(rng.random())
        tip = np.array(c1) * rng.uniform(0.85, 1.1)
        if rng.random() < dry:
            tip = np.array([170, 160, 100]) * rng.uniform(0.85, 1.05)
        v, f, c = blade(rng, rng.uniform(h0, h1), (rad * np.cos(ang), rad * np.sin(ang)), lean,
                        np.array(c0) * rng.uniform(0.85, 1.1), tip)
        F.append(f + sum(len(x) for x in V))
        V.append(v)
        C.append(c)
    V, F, C = np.concatenate(V), np.concatenate(F), np.clip(np.concatenate(C), 0, 255)
    V = V[:, [0, 2, 1]] * np.array([1, 1, -1])  # z up -> glTF y up
    m = trimesh.Trimesh(V, F, process=False)
    m.visual = trimesh.visual.ColorVisuals(m, vertex_colors=np.column_stack([C, np.full(len(C), 255)]).astype(np.uint8))
    return m


# patches:  blades  height median, spread (lognormal)  stalk share  dry share  lean  seed
PATCHES = {
    "patch_lawn_a": (1500, 0.06, 0.35, 0.03, 0.04, 0.45, 11),
    "patch_lawn_b": (1500, 0.07, 0.40, 0.05, 0.08, 0.55, 12),
    "patch_lawn_c": (1400, 0.055, 0.30, 0.02, 0.03, 0.40, 13),
    "patch_rough_a": (1200, 0.10, 0.40, 0.08, 0.15, 0.6, 14),
}
PATCH_M = 0.6


def patch(kind):
    n, hm, hs, stalk, dry, lean, seed = PATCHES[kind]
    rng = np.random.default_rng(seed)
    half = PATCH_M / 2
    # roots in a disc, thinning towards its rim (overlapping patches then blend into an even lawn; squares and
    # clusters showed as tiles and clumps)
    rr = half * np.sqrt(rng.random(n * 2))
    keep = rng.random(n * 2) < np.clip(1.6 - 1.4 * rr / half, 0, 1)
    rr = rr[keep][:n]
    th = rng.uniform(0, 2 * np.pi, len(rr))
    roots = np.c_[rr * np.cos(th), rr * np.sin(th)]
    V, F, C, N = [], [], [], []
    for x, y in roots:
        h = float(np.clip(rng.lognormal(np.log(hm), hs), 0.02, 0.35))
        if rng.random() < stalk:
            h *= rng.uniform(1.4, 2.0)
        d = 1.0 if rng.random() < dry else rng.uniform(0, 0.15)
        j = rng.random()
        v, f, _ = blade(rng, h, (x, y), lean, (0, 0, 0), (0, 0, 0), segs=2, wmul=1.7)
        t = np.repeat(np.linspace(0, 1, 3), 2)
        c = np.c_[0.5 + 0.5 * t ** 0.8, np.full(len(t), d), np.full(len(t), j)] * 255
        F.append(f + sum(len(q) for q in V))
        V.append(v)
        C.append(c)
    V, F, C = np.concatenate(V), np.concatenate(F), np.clip(np.concatenate(C), 0, 255)
    V = V[:, [0, 2, 1]] * np.array([1, 1, -1])  # z up -> glTF y up
    m = trimesh.Trimesh(V, F, process=False)
    nrm = m.vertex_normals.copy()
    nrm = 0.2 * nrm * np.sign(nrm[:, 1:2] + 1e-9) + 0.8 * np.array([0, 1, 0])  # mostly up: soft lawn shading
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    m.vertex_normals = nrm
    m.visual = trimesh.visual.ColorVisuals(m, vertex_colors=np.column_stack([C, np.full(len(C), 255)]).astype(np.uint8))
    return m


def main():
    out = ROOT / "out" / "ue" / "assets"
    out.mkdir(parents=True, exist_ok=True)
    for k in KINDS:
        m = clump(k)
        trimesh.Scene({f"grass_{k}": m}).export(out / f"grass_{k}.glb")
        print(k, len(m.faces), "triangles")
    for k in PATCHES:
        m = patch(k)
        trimesh.Scene({f"grass_{k}": m}).export(out / f"grass_{k}.glb", include_normals=True)
        print(k, len(m.faces), "triangles")


if __name__ == "__main__":
    main()
