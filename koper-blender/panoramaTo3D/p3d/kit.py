"""Small modelling kit: walls with openings, windows, loggias, slabs, prisms, and GLB export.

Geometry is authored in the building frame (a, b, z) and stored in the job's local frame
(x east, y north, z up). Every face has its own vertices, so shading is flat.
"""
from __future__ import annotations

import json
from collections import defaultdict

import numpy as np
import trimesh
from pathlib import Path

from . import architecture, facade_completion, finishes
from .frame import Frame
from .textures import surface_maps

Z = np.array([0.0, 0.0, 1.0])

# what the building kit's materials are (p3d.semantics: surface class, role, physical surface), by material name;
# a model passes sem=... to Builder.material for anything else (or to override)
BUILDING_SEMANTICS = {
    "plaster": ("plaster", "base", "concrete"), "plaster_warm": ("plaster", "base", "concrete"),
    "plaster_in": ("plaster", "base", "concrete"), "plaster_dark": ("plaster", "base", "concrete"),
    "concrete": ("concrete", "base", "concrete"), "fin": ("concrete", "base", "concrete"),
    "shadow": ("concrete", "base", "concrete"), "soffit": ("soffit", "base", "concrete"),
    "spandrel": ("metal", "base", "metal"), "panel_grey": ("metal", "base", "metal"),
    "terrace": ("pavers", "base", "concrete"), "ground": ("concrete", "base", "concrete"),
    "roof": ("roof", "base", "concrete"), "membrane": ("roof", "base", "plastic"), "spandrel_roof": ("roof", "base", "metal"),
    "turf": ("grass_lawn", "base", "grass"), "green_roof": ("grass_rough", "base", "grass"), "decking": ("decking", "base", "wood"),
    "glass": ("glass", "object", "glass"), "glass_curtain": ("glass", "object", "glass"), "loggia_glass": ("glass", "object", "glass"),
    "shop_glass": ("glass", "object", "glass"), "glass_rail": ("glass", "object", "glass"),
    "frame": ("metal", "object", "metal"), "steel": ("metal", "object", "metal"), "rail_grey": ("metal", "object", "metal"),
    "mesh": ("metal", "object", "metal"), "screen": ("metal", "object", "metal"), "dark": ("metal", "object", "metal"),
    "blind": ("blind", "object", "metal"), "blind_half": ("blind", "object", "metal"), "blind_brown": ("blind", "object", "metal"),
    "awning": ("blind", "object", "plastic"), "door": ("door", "object", "metal"), "door_brown": ("door", "object", "wood"),
    "planter": ("planter", "object", "concrete"), "streaks": ("grime_decal", "overlay", "concrete"),
}


def srgb_to_linear(c):
    c = np.asarray(c, float) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def triangulate(poly) -> list[tuple[int, int, int]]:
    """Ear clipping for a simple polygon given as [(x, y), ...]."""
    pts = np.asarray(poly, float)
    n = len(pts)
    x, y = pts[:, 0], pts[:, 1]
    area = 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)
    idx = list(range(n))
    if area < 0:
        idx.reverse()

    def cross(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])

    tris = []
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            p0, p1, p2 = pts[i0], pts[i1], pts[i2]
            if cross(p0, p1, p2) <= 1e-12:
                continue
            inside = False
            for j in idx:
                if j in (i0, i1, i2):
                    continue
                q = pts[j]
                if cross(p0, p1, q) >= 0 and cross(p1, p2, q) >= 0 and cross(p2, p0, q) >= 0:
                    inside = True
                    break
            if inside:
                continue
            tris.append((i0, i1, i2))
            idx.pop(k)
            break
        else:
            break
    if len(idx) == 3:
        tris.append(tuple(idx))
    return tris


def _signed_area_xy(P):
    P = np.asarray(P, float)
    x, y = P[:, 0], P[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def _facing(pts, uv, want):
    """pts (and uv) in reverse order when the polygon's normal points against `want` (a direction)."""
    P = np.asarray(pts, float)
    n = np.cross(P[1] - P[0], P[2] - P[0])
    if want is not None and float(np.dot(n, want)) < 0:
        return P[::-1], (uv[::-1] if uv is not None else None)
    return P, uv


class Builder:
    def __init__(self, frame: Frame):
        self.frame = frame
        self.lod = architecture.level.get()
        self.finishes = {}
        self.wall_panels = []
        self.ridge_segments = []
        self.v = defaultdict(list)
        self.uv = defaultdict(list)   # "fit" coordinates: 0..1 across the element the face belongs to
        self.uvw = defaultdict(list)  # metric coordinates on the face: (along the face, up) or (x, y) when flat
        self.f = defaultdict(list)
        self.materials: dict[str, dict] = {}
        self.openings: list[dict] = []  # windows, shopfronts and loggias, for tools/check.py
        self.height_maps: dict[str, dict] = {}  # material -> height map file, written next to the GLB on export

    def material(self, name, rgb, alpha=1.0, rough=0.9, metal=0.0, texture=None, uv="tile", tile=(1.0, 1.0), box=None, sem=None):
        """texture: PIL image. uv: "tile" repeats every tile=(m, m); "tile_u" repeats along the face and is
        stretched once over the element's height; "fit" is stretched once over the element.
        sem: what the material is (p3d.semantics.sem(...) or a (surface, role, phys) tuple), written into the GLB's
        material extras; default BUILDING_SEMANTICS by name."""
        from .semantics import sem as _sem

        if sem is None and name in BUILDING_SEMANTICS:
            sem = BUILDING_SEMANTICS[name]
        if isinstance(sem, (tuple, list)):
            sem = _sem(*sem)
        self.materials[name] = {"rgb": rgb, "alpha": alpha, "rough": rough, "metal": metal, "texture": texture, "uv": uv, "tile": tile,
                                "box": box, "sem": sem}

    def detail_normal(self, name, image, tile_m, depth_m):
        """Use a separate metric normal tile over a larger painted or weathered surface."""
        spec = self.materials[name]
        if spec["uv"] != "tile" or spec["texture"] is None or "height" not in spec["texture"].info:
            raise ValueError("Detail normals need a metric base texture with a height field")
        if image.mode != "RGB" or not np.isfinite([tile_m, depth_m]).all() or min(tile_m, depth_m) <= 0:
            raise ValueError("Expected an RGB normal tile and positive metric dimensions")
        spec["detail_normal"] = (image, tile_m, depth_m)

    def finish(self, name, key, component, **fields):
        """Declare a reusable material key independently of the preview material."""
        self.finishes[name] = dict(key=key, component=component, **fields)

    def semantics(self) -> dict:
        """Material name -> semantics dict for every material that has one."""
        return {k: v["sem"] for k, v in self.materials.items() if v.get("sem")}

    # --- primitives in the local (world) frame -------------------------------------------------
    def poly3(self, mat, pts, uvs=None):
        """Planar polygon from 3D points (triangulated as a fan for quads, ear-clipped otherwise)."""
        pts = np.asarray(pts, float)
        if len(pts) >= 3 and np.linalg.norm(np.cross(pts[1] - pts[0], pts[2] - pts[0])) < 1e-9 and \
                np.linalg.norm(np.cross(pts[-1] - pts[0], pts[-2] - pts[0])) < 1e-9:
            return  # degenerate (zero area)
        base = len(self.v[mat])
        self.v[mat].extend(pts.tolist())
        self.uv[mat].extend(uvs if uvs is not None else [[0.0, 0.0]] * len(pts))
        n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
        n = n / (np.linalg.norm(n) + 1e-12)
        if abs(n[2]) > 0.7:
            self.uvw[mat].extend(pts[:, :2].tolist())
        else:
            h = np.cross(Z, n)
            h /= np.linalg.norm(h)
            self.uvw[mat].extend(np.c_[pts @ h, pts[:, 2]].tolist())
        if len(pts) == 3:
            self.f[mat].append((base, base + 1, base + 2))
        elif len(pts) == 4:
            self.f[mat].append((base, base + 1, base + 2))
            self.f[mat].append((base, base + 2, base + 3))
        else:
            # project to the dominant plane for triangulation
            n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
            drop = int(np.argmax(np.abs(n)))
            keep = [i for i in range(3) if i != drop]
            for t in triangulate(pts[:, keep]):
                self.f[mat].append(tuple(base + i for i in t))

    def poly3_out(self, mat, pts, out, uvs=None):
        """poly3 with its front looking along `out` (a world direction): the vertex order is reversed if needed."""
        P, uvs = _facing(pts, uvs, np.asarray(out, float))
        self.poly3(mat, P, uvs)

    # --- building-frame helpers -----------------------------------------------------------------
    def W(self, abz):
        return self.frame.to_world(np.asarray(abz, float))

    def flat(self, mat, poly_ab, z, up=None):
        """Horizontal polygon at height z (or per-vertex heights) from building-frame (a, b) vertices.
        up: True / False makes its front face up / down whatever the vertex order (the frame is mirrored: a polygon
        counter-clockwise in (a, b) is clockwise in the world); None keeps the order given."""
        poly_ab = np.asarray(poly_ab, float)
        zz = np.broadcast_to(np.asarray(z, float), (len(poly_ab),))
        P = self.W(np.c_[poly_ab, zz])
        if up is not None and (_signed_area_xy(P) > 0) != bool(up):
            P = P[::-1]
        self.poly3(mat, P)

    def prism(self, mat, poly_ab, z0, z1, top=None, sides=True, skip_edges=()):
        """Vertical extrusion of a polygon: side faces facing out and a top face facing up."""
        poly_ab = np.asarray(poly_ab, float)
        n = len(poly_ab)
        ccw = _signed_area_xy(self.W(np.c_[poly_ab, np.zeros(n)])) > 0  # in the world
        if sides:
            for i in range(n):
                if i in skip_edges:
                    continue
                p, q = poly_ab[i], poly_ab[(i + 1) % n]
                quad = [[*p, z0], [*q, z0], [*q, z1], [*p, z1]]
                self.poly3(mat, self.W(quad if ccw else quad[::-1]))
        self.flat(top or mat, poly_ab, z1, up=True)

    def box_ab(self, mat, a0, a1, b0, b1, z0, z1, top=None):
        self.prism(mat, [(a0, b0), (a1, b0), (a1, b1), (a0, b1)], z0, z1, top=top)

    def pergola(self, mat, a0, a1, b0, b1, z0, z1, posts_a=(), t=0.14):
        """Open steel frame: posts at the corners (and at posts_a along both long sides) with a ring of beams."""
        for a in (a0, a1 - t, *posts_a):
            for b in (b0, b1 - t):
                self.box_ab(mat, a, a + t, b, b + t, z0, z1 - t)
        self.box_ab(mat, a0, a1, b0, b0 + t, z1 - t, z1)
        self.box_ab(mat, a0, a1, b1 - t, b1, z1 - t, z1)
        for a in (a0, a1 - t, *posts_a):  # cross beams between the long beams, without end caps against them
            self.prism(mat, [(a, b0 + t), (a + t, b0 + t), (a + t, b1 - t), (a, b1 - t)], z1 - t, z1, skip_edges={0, 2})

    # --- export -----------------------------------------------------------------------------------
    def stats(self):
        return {m: len(f) for m, f in self.f.items()}

    def export(self, path, extras=None, *, building=None, tags=None):
        scene = trimesh.Scene()
        for mat, faces in self.f.items():
            if not faces:
                continue
            v = np.asarray(self.v[mat], float)
            v_gltf = np.c_[v[:, 0], v[:, 2], -v[:, 1]]  # glTF is Y up
            spec = {"rgb": (200, 0, 200), "alpha": 1.0, "rough": 0.9, "metal": 0.0, "texture": None, "uv": "tile", "tile": (1.0, 1.0)}
            spec.update(self.materials.get(mat, {}))
            tex = spec["texture"]
            if building is not None and self.lod == 3 and tex is not None and tex.mode != "RGBA":
                tex = None
            blend = spec["alpha"] < 1 or (tex is not None and tex.mode == "RGBA")
            rgba = [1.0, 1.0, 1.0, spec["alpha"]] if tex is not None else [*srgb_to_linear(spec["rgb"]).tolist(), spec["alpha"]]
            maps = surface_maps(tex, spec["tile"] if spec["uv"] == "tile" else spec["box"][2:] if spec["uv"] == "planar" else (spec["tile"][0], 1.0) if spec["uv"] == "tile_u" else (1.0, 1.0),
                                spec["rough"], spec["metal"], lossless=self.lod <= 1) if tex is not None else None
            extra = {}
            if maps:
                normal, orm, height = maps
                if building is not None and "detail_normal" in spec:
                    normal = spec["detail_normal"][0]
                extra = {"normalTexture": normal, "occlusionTexture": orm, "metallicRoughnessTexture": orm}
                hdir = Path(path).parent / "textures"
                hdir.mkdir(exist_ok=True)
                if Path(mat).name != mat or "\\" in mat:
                    raise ValueError(f"Invalid material filename {mat!r}")
                height.save(hdir / f"{mat}_height.png")
                self.height_maps[mat] = {"file": f"textures/{mat}_height.png", "relief_m": tex.info["relief"],
                                         "uv": "same as baseColor"}
            pbr = trimesh.visual.material.PBRMaterial(
                name=mat, baseColorFactor=rgba, baseColorTexture=tex,
                metallicFactor=1.0 if maps else spec["metal"], roughnessFactor=1.0 if maps else spec["rough"],
                alphaMode="BLEND" if blend else "OPAQUE", doubleSided=mat != "render_room", **extra)
            fit, metric = np.asarray(self.uv[mat], float), np.asarray(self.uvw[mat], float)
            tu, tv = spec["tile"]
            if spec["uv"] == "planar":  # baked texture over a box in the local x, y frame
                x0, y0, wm, hm = spec["box"]
                vv = np.asarray(self.v[mat], float)
                uv = np.c_[(vv[:, 0] - x0) / wm, (vv[:, 1] - y0) / hm]
            elif spec["uv"] == "fit":
                uv = fit
            elif spec["uv"] == "tile_u":
                uv = np.c_[metric[:, 0] / tu, fit[:, 1]]
            else:
                uv = np.c_[metric[:, 0] / tu, metric[:, 1] / tv]
            mesh = trimesh.Trimesh(v_gltf, np.asarray(faces), process=False)
            mesh.visual = trimesh.visual.TextureVisuals(uv=uv, material=pbr)
            if building is not None:
                finishes.shading(mesh, uv)
                if maps and "detail_normal" in spec:
                    # Same tangent axes as the base texture. Trimesh flips only UV0.
                    grain_uv = metric / spec["detail_normal"][1]
                    mesh.vertex_attributes["_GRAIN_UV"] = np.c_[grain_uv[:, 0], 1 - grain_uv[:, 1]].astype("<f4")
            scene.add_geometry(mesh, node_name=mat, geom_name=mat)
        if extras:
            scene.metadata["extras"] = extras
        if building is not None:
            self.material_table = finishes.slots(self, tags or {})
            scene.export(path, tree_postprocessor=lambda doc: finishes.embed(doc, self.material_table, building, self.lod))
            from .glb import dedupe_images
            dedupe_images(path)
            return sum(len(f) for f in self.f.values())
        scene.export(path)
        from .glb import dedupe_images, tag_semantics

        dedupe_images(path)
        self.material_table = tag_semantics(path, self.semantics())
        return sum(len(f) for f in self.f.values())


class Wall:
    """A vertical wall plane. s runs left to right as seen from outside, depth is positive into the building."""

    def __init__(self, b: Builder, left_ab, right_ab, name="", mat="plaster"):
        self.b = b
        self.name = name
        self.mat = mat  # wall material used for reveals and recesses
        p0 = b.W([*left_ab, 0.0])
        p1 = b.W([*right_ab, 0.0])
        self.p0 = p0
        self.length = float(np.linalg.norm(p1 - p0))
        self.d = (p1 - p0) / self.length
        self.n = np.array([self.d[1], -self.d[0], 0.0])  # outward
        self.holes: list[tuple[float, float, float, float]] = []

    def pt(self, s, z, depth=0.0):
        return self.p0 + s * self.d - depth * self.n + z * Z

    def _opening(self, kind, s0, s1, z0, z1, at):
        self.b.openings.append({"wall": self.name, "kind": kind, "p0": self.pt(s0, z0, at).tolist(), "p1": self.pt(s1, z1, at).tolist()})

    def check_outward(self, inside_ab):
        inside = self.b.W([*inside_ab, 0.0])
        mid = self.pt(self.length / 2, 0.0)
        if np.dot(inside - mid, self.n) > 0:
            raise ValueError(f"wall {self.name}: left/right are swapped (normal points inside)")

    # --- faces --------------------------------------------------------------------------------------
    # face: the direction the front of the face looks to: +1 / -1 along the wall's outward normal n (rect), along
    # s (side), up / down (hquad); None keeps the vertex order (front along +n, +s, and up when d0 < d1)
    def rect(self, mat, s0, s1, z0, z1, depth=0.0, face=None):
        uv = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]
        P, uv = _facing([self.pt(s0, z0, depth), self.pt(s1, z0, depth), self.pt(s1, z1, depth), self.pt(s0, z1, depth)], uv,
                        None if face is None else face * self.n)
        self.b.poly3(mat, P, uv)

    def hquad(self, mat, s0, s1, d0, d1, z, face=None):
        P, _ = _facing([self.pt(s0, z, d0), self.pt(s1, z, d0), self.pt(s1, z, d1), self.pt(s0, z, d1)], None,
                       None if face is None else face * Z)
        self.b.poly3(mat, P)

    def side(self, mat, s, d0, d1, z0, z1, face=None):
        uv = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]
        P, uv = _facing([self.pt(s, z0, d0), self.pt(s, z0, d1), self.pt(s, z1, d1), self.pt(s, z1, d0)], uv,
                        None if face is None else face * self.d)
        self.b.poly3(mat, P, uv)

    def box(self, mat, s0, s1, z0, z1, d0, d1, faces="fbLRtu"):
        """Box between depths d0 (nearer the street) and d1. faces: f front, b back, L/R sides, t top, u underside;
        every face looks out of the box."""
        out = 1 if d1 >= d0 else -1  # the front is the street side (smaller depth) for d0 < d1
        if "f" in faces:
            self.rect(mat, s0, s1, z0, z1, d0, face=out)
        if "b" in faces:
            self.rect(mat, s0, s1, z0, z1, d1, face=-out)
        if "L" in faces:
            self.side(mat, min(s0, s1), d0, d1, z0, z1, face=-1)
        if "R" in faces:
            self.side(mat, max(s0, s1), d0, d1, z0, z1, face=1)
        if "t" in faces:
            self.hquad(mat, s0, s1, d0, d1, max(z0, z1), face=1)
        if "u" in faces:
            self.hquad(mat, s0, s1, d0, d1, min(z0, z1), face=-1)

    def reveal(self, mat, s0, s1, z0, z1, d0, d1, floor_mat=None):
        """Sides, head and sill of an opening from s0 to s1, z0 to z1: every face looks into the opening."""
        self.side(mat, min(s0, s1), d0, d1, z0, z1, face=1)
        self.side(mat, max(s0, s1), d0, d1, z0, z1, face=-1)
        self.hquad(mat, s0, s1, d0, d1, max(z0, z1), face=-1)
        self.hquad(floor_mat or mat, s0, s1, d0, d1, min(z0, z1), face=1)

    def panel(self, mat, s0, s1, z0, z1, depth=0.0, holes=None):
        """Wall surface with rectangular openings cut out (all holes registered on this wall by default)."""
        defer = facade_completion.defer_panel.get()
        if defer and holes is None and not self.holes and defer(self, mat, s0, s1, z0, z1, depth):
            return
        self.b.wall_panels.append((self.name, mat, self.pt(s0, z0, depth), self.pt(s1, z1, depth)))
        holes = self.holes if holes is None else holes
        hs = [(max(a, s0), min(b, s1), max(c, z0), min(d, z1)) for a, b, c, d in holes]
        hs = [h for h in hs if h[1] - h[0] > 1e-6 and h[3] - h[2] > 1e-6]
        ss = sorted({s0, s1, *[h[0] for h in hs], *[h[1] for h in hs]})
        zs = sorted({z0, z1, *[h[2] for h in hs], *[h[3] for h in hs]})
        for j in range(len(zs) - 1):
            zc = 0.5 * (zs[j] + zs[j + 1])
            run = None
            for i in range(len(ss) - 1):
                sc = 0.5 * (ss[i] + ss[i + 1])
                solid = not any(h[0] < sc < h[1] and h[2] < zc < h[3] for h in hs)
                if solid and run is None:
                    run = ss[i]
                if run is not None and (not solid or i == len(ss) - 2):
                    end = ss[i + 1] if solid else ss[i]
                    self.rect(mat, run, end, zs[j], zs[j + 1], depth)
                    run = None

    # --- elements -----------------------------------------------------------------------------------
    def window(self, s0, s1, z0, z1, kind="glass", reveal=0.16, panes=2, wall_mat=None, frame=0.06, at=0.0, frame_mat="frame"):
        wall_mat = wall_mat or self.mat
        self.holes.append((s0, s1, z0, z1))
        self._opening("window", s0, s1, z0, z1, at)
        self.reveal(wall_mat, s0, s1, z0, z1, at, at + reveal)
        if architecture.opening(self, s0, s1, z0, z1, at, at + reveal, kind, panes, frame, frame_mat=frame_mat):
            return
        self.rect(kind, s0, s1, z0, z1, at + reveal)
        d = at + reveal - 0.015
        # frame pieces butt against each other instead of overlapping (overlaps flicker in viewers)
        self.rect(frame_mat, s0, s1, z1 - frame, z1, d)
        self.rect(frame_mat, s0, s1, z0, z0 + frame, d)
        self.rect(frame_mat, s0, s0 + frame, z0 + frame, z1 - frame, d)
        self.rect(frame_mat, s1 - frame, s1, z0 + frame, z1 - frame, d)
        for k in range(1, panes):
            sm = s0 + (s1 - s0) * k / panes
            self.rect(frame_mat, sm - frame / 2, sm + frame / 2, z0 + frame, z1 - frame, d)

    def glazing(self, s0, s1, z0, z1, depth=0.25, module=1.25, transom=None, mat="shop_glass", wall_mat=None, at=0.0):
        """Shopfront: recessed glass with dark mullions about every `module` metres and an optional transom."""
        wall_mat = wall_mat or self.mat
        self.holes.append((s0, s1, z0, z1))
        self._opening("shopfront", s0, s1, z0, z1, at)
        self.reveal(wall_mat, s0, s1, z0, z1, at, at + depth)
        count = max(1, int(round((s1 - s0) / module)))
        if architecture.opening(self, s0, s1, z0, z1, at, at + depth, mat, count, 0.07, transom, shop=True):
            return
        self.rect(mat, s0, s1, z0, z1, at + depth)
        d = at + depth - 0.02
        n = max(1, int(round((s1 - s0) / module)))
        f = 0.07
        mull = [min(max(s0 + (s1 - s0) * k / n, s0 + f / 2), s1 - f / 2) for k in range(n + 1)]
        for sm in mull:
            self.rect("frame", sm - f / 2, sm + f / 2, z0 + f, z1 - f, d)
        self.rect("frame", s0, s1, z1 - f, z1, d)
        self.rect("frame", s0, s1, z0, z0 + f, d)
        if transom:
            for p, q in zip(mull[:-1], mull[1:]):
                self.rect("frame", p + f / 2, q - f / 2, transom - f / 2, transom + f / 2, d)

    def loggia(self, s0, s1, z0, z1, depth=1.5, rail=None, floor=None, door=True, wall_mat=None, at=0.0, back=None):
        """Recess with a back wall, a glazed door on the back wall and an optional railing panel in the wall plane.

        rail = (material, z_low, z_high); floor = finished floor height inside the recess.
        """
        wall_mat = wall_mat or self.mat
        self.holes.append((s0, s1, z0, z1))
        self._opening("loggia", s0, s1, z0, z1, at)
        depth = at + depth
        self.reveal(wall_mat, s0, s1, z0, z1, at, depth, floor_mat="concrete")
        self.rect(back or wall_mat, s0, s1, z0, z1, depth)
        fz = z0 if floor is None else floor
        if door and s1 - s0 > 1.2:
            m = min(0.35, 0.15 * (s1 - s0))
            top = min(fz + 2.25, z1 - 0.15)
            self.rect("glass", s0 + m, s1 - m, fz, top, depth - 0.02)
            self.rect("frame", s0 + m, s1 - m, top - 0.06, top, depth - 0.035)
            sm = 0.5 * (s0 + s1)
            self.rect("frame", sm - 0.03, sm + 0.03, fz, top - 0.06, depth - 0.035)
        if rail:
            self.rect(rail[0], s0, s1, rail[1], rail[2], at + 0.04)

    def frame_box(self, mat, s0, s1, d0, d1, z0, z1, t=0.14):
        """Open pergola frame: four posts and a ring of beams at the top."""
        for s in (s0, s1 - t):
            for d in (d0, d1 - t):
                self.box(mat, s, s + t, z0, z1, d, d + t, faces="fbLR")
        self.box(mat, s0, s1, z1 - t, z1, d0, d0 + t)
        self.box(mat, s0, s1, z1 - t, z1, d1 - t, d1)
        self.box(mat, s0, s0 + t, z1 - t, z1, d0, d1)
        self.box(mat, s1 - t, s1, z1 - t, z1, d0, d1)


def write_extras(path, data):
    with open(path, "w") as fh:
        json.dump(data, fh, indent=1)
