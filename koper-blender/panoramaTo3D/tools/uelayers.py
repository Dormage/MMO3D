"""The recognition layers as see-through overlays for Unreal (or any glTF viewer): what the pipeline thinks is where.

    uv run python -m tools.uelayers [--model nw_street_ground]     (also run by tools.ueexport)

Writes out/ue/<area>/layers/<layer>.glb, one mesh per type (named "<layer>:<type>", vertex colours with alpha), and
labels.json ([{layer, text, position_m}]) for text in the level:
  use        the same regions coloured by use (carriageway, cycleway, footway, ...) once the layer has "use"
  surfaces   region outlines draped on the lidar terrain, coloured by type (road, path, lawn, kerb strip, ...)
  kerbs      kerb lines as ribbons raised to the kerb height, by type (barrier, mountable, edging, ...)
  markings   marking shapes and lines by type, arrows with their direction
  furniture  a post at every item (signs labelled with their meaning)
  vegetation crown outlines of trees and shrub/hedge outlines
Positions are metres from the area origin [east, north, height]; layers are drawn 5-30 cm above the terrain.
"""
from __future__ import annotations

import argparse
import colorsys
import importlib
import json
import zlib

import numpy as np
import trimesh

from p3d.area import Area
from p3d.kit import triangulate
from tools.common import ROOT

LAYERS = ROOT / "models" / "data" / "layers"
PALETTE = {  # type -> RGB (0-255); anything else gets a stable colour from its name
    "asphalt_road": (200, 40, 40), "asphalt_patch": (230, 120, 60), "asphalt_path": (240, 170, 30),
    "grass": (40, 200, 60), "grass_border": (150, 210, 60), "dirt_grass": (170, 150, 60), "kerb": (160, 160, 175),
    "concrete": (90, 170, 230), "concrete_pavers": (60, 110, 230), "grass_pavers": (40, 200, 170),
    "setts": (150, 90, 200), "paving": (230, 60, 160), "bushes": (20, 120, 40), "dirt": (140, 100, 60),
    "bare_soil": (120, 80, 50), "under_building": (60, 60, 60), "concrete_steps": (120, 200, 255),
    "barrier": (255, 60, 60), "mountable": (255, 200, 0), "edging": (0, 200, 255), "low": (255, 140, 0),
    "divider": (200, 0, 255), "sign": (255, 40, 40), "lamp_post": (255, 230, 80), "tree": (30, 160, 50),
    # use (stage 1 metadata)
    "carriageway": (210, 30, 30), "carriageway_junction": (255, 90, 90), "parking": (120, 120, 255),
    "cycleway": (0, 140, 255), "footway": (255, 200, 0), "shared_path": (0, 220, 160), "crossing_refuge": (255, 0, 200),
    "forecourt": (200, 150, 90), "service": (150, 80, 30), "island": (140, 140, 140), "verge": (150, 210, 60),
    "lawn": (40, 200, 60), "planting": (20, 120, 40), "under_building": (60, 60, 60),
}


def fast_triangulate(xy):
    """Triangles (index triples into xy) of the simple polygon xy, by shapely's constrained Delaunay."""
    import shapely
    from shapely.geometry import Polygon
    P = Polygon(xy)
    if not P.is_valid:
        P = P.buffer(0)
        if P.geom_type != "Polygon":
            P = max(getattr(P, "geoms", [P]), key=lambda g: g.area)
        xy = np.asarray(P.exterior.coords)[:-1]
    tri = shapely.constrained_delaunay_triangles(P)
    out = []
    from scipy.spatial import cKDTree
    kd = cKDTree(xy)
    for t in getattr(tri, "geoms", []):
        c = np.asarray(t.exterior.coords)[:3]
        _, idx = kd.query(c)
        if len(set(idx)) == 3:
            out.append(idx)
    return np.asarray(out, int).reshape(-1, 3)


def colour(t):
    if t in PALETTE:
        return PALETTE[t]
    h = (zlib.crc32(t.encode()) % 360) / 360
    return tuple(int(255 * c) for c in colorsys.hsv_to_rgb(h, 0.65, 0.95))


class Builder:
    def __init__(self, F, T):
        self.F, self.T = F, T
        self.parts = {}

    def en(self, ab):
        ab = np.asarray(ab, float)
        return self.F.to_world(np.c_[ab, np.zeros(len(ab))])[:, :2]

    def add(self, key, V, Fc, rgb, alpha):
        if len(Fc) == 0:
            return
        c = np.tile(np.r_[rgb, alpha * 255].astype(np.uint8), (len(V), 1))
        self.parts.setdefault(key, []).append((V, Fc, c))

    def area(self, key, ab, rgb, lift=0.06, alpha=0.45):
        """A filled region (constrained Delaunay via shapely; the pure-Python ear clipping of p3d.kit took ~10 min on
        the traced D surfaces with thousands of vertices)."""
        xy = self.en(ab)
        if len(xy) > 3 and np.allclose(xy[0], xy[-1]):
            xy = xy[:-1]
        if len(xy) < 3:
            return
        tris = fast_triangulate(xy)
        if len(tris) == 0:
            return
        V, Fc = trimesh.remesh.subdivide_to_size(np.c_[xy, np.zeros(len(xy))], tris, max_edge=1.0)
        V[:, 2] = self.T(V[:, :2]) + lift
        self.add(key, V, Fc, rgb, alpha)

    def ribbon(self, key, ab, width, rgb, lift=0.12, alpha=0.85, closed=False):
        xy = self.en(ab)
        if closed:
            xy = np.r_[xy, xy[:1]]
        if len(xy) < 2:
            return
        d = np.gradient(xy, axis=0)
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        n = np.c_[-d[:, 1], d[:, 0]] * width / 2
        z = self.T(xy) + lift
        V = np.r_[np.c_[xy + n, z], np.c_[xy - n, z]]
        k = len(xy)
        Fc = np.array([[i, i + 1, k + i + 1] for i in range(k - 1)] + [[i, k + i + 1, k + i] for i in range(k - 1)])
        self.add(key, V, Fc, rgb, alpha)

    def post(self, key, ab, h, rgb, r=0.12):
        xy = self.en([ab])[0]
        m = trimesh.creation.cylinder(radius=r, height=h, sections=8)
        m.apply_translation([xy[0], xy[1], self.T(xy[None])[0] + h / 2])
        self.add(key, m.vertices, m.faces, rgb, 0.9)

    def ring(self, key, ab, radius, rgb, lift=0.25):
        c = np.asarray(ab, float)
        t = np.linspace(0, 2 * np.pi, 33)
        self.ribbon(key, c + radius * np.c_[np.cos(t), np.sin(t)], 0.25, rgb, lift=lift)

    def scene(self, layer):
        sc = trimesh.Scene()
        for key, parts in sorted(self.parts.items()):
            if not key.startswith(layer + ":"):
                continue
            off = np.cumsum([0] + [len(p[0]) for p in parts[:-1]])
            V = np.concatenate([p[0] for p in parts])
            Fc = np.concatenate([p[1] + o for p, o in zip(parts, off)])
            C = np.concatenate([p[2] for p in parts])
            V = V[:, [0, 2, 1]] * np.array([1, 1, -1])  # east, north, up -> glTF east, up, south
            m = trimesh.Trimesh(V, Fc, process=False)
            m.visual = trimesh.visual.ColorVisuals(m, vertex_colors=C)
            sc.add_geometry(m, node_name=key, geom_name=key)
        return sc


def centre(pts):
    p = np.asarray(pts, float)
    return p.mean(0)


def build(model="nw_street_ground"):
    mod = importlib.import_module(f"models.{model}")
    area = Area(ROOT / mod.AREA)
    B = Builder(mod.FRAME, area.terrain)
    labels = []

    def label(layer, text, ab, h):
        xy = B.en([ab])[0]
        labels.append({"layer": layer, "text": text, "position_m": [round(float(xy[0]), 2), round(float(xy[1]), 2),
                                                                   round(float(area.terrain(xy[None])[0] + h), 2)]})

    own = getattr(mod, "LAYERS", LAYERS)  # a model with its own kerbs / surfaces layers (ground D: layers_d)
    S = json.loads((own / "surfaces.json").read_text())
    for r in S["regions"]:
        t = r["type"]
        B.area(f"surfaces:{t}", r["outline"], colour(t))
        if r.get("area_m2", 0) > 15:
            label("surfaces", f"{t} {r['id']}", centre(r["outline"]), 0.4)
        if r.get("use"):  # the use of the area (stage 1): carriageway, cycleway, footway, shared path, ...
            B.area(f"use:{r['use']}", r["outline"], colour(r["use"]), lift=0.08)
            if r.get("area_m2", 0) > 15:
                label("use", f"{r['use']} {r['id']}", centre(r["outline"]), 0.6)
    K = json.loads((own / "kerbs.json").read_text())
    for k in K["kerbs"]:
        t = k["type"]
        B.ribbon(f"kerbs:{t}", k["line"], 0.25, colour(t), lift=float(k.get("height_m") or 0.12) + 0.05)
        label("kerbs", f"{t} {k.get('height_m', '')} m {k['id']}", k["line"][len(k["line"]) // 2], 0.7)
    M = json.loads((LAYERS / "markings.json").read_text())
    for m in M["markings"]:
        t = m.get("group", "").split("_")[0] or m["type"]
        t = "arrow" if "arrow" in m else t
        t = m.get("meaning") or t  # stage 1: what the marking means (stop_line, give_way_line, zebra, ...)
        rgb = (255, 255, 255) if t != "arrow" else (0, 255, 255)
        if "outline" in m:
            B.area(f"markings:{t}", m["outline"], rgb, lift=0.1, alpha=0.8)
            if "arrow" in m:
                d = m["arrow"]["direction"]
                label("markings", f"arrow {m['arrow'].get('kind', '')} {'→' if d[0] > 0 else '←'} {m['id']}",
                      m["arrow"]["tip"], 0.5)
        elif "line" in m:
            B.ribbon(f"markings:{m['type']}", m["line"], float(m.get("width") or 0.12), rgb, lift=0.1)
            label("markings", f"{m.get('meaning') or m['type']} {m['id']}", m["line"][len(m["line"]) // 2], 0.5)
    Fu = json.loads((LAYERS / "furniture.json").read_text())
    for it in Fu["items"]:
        k = it["kind"]
        if "at" not in it:
            continue
        B.post(f"furniture:{k}", it["at"], 3.2 if k == "sign" else 2.0, colour(k))
        text = f"{k} {it['id']}"
        if k == "sign":
            text += ": " + " / ".join((f"{p['code']} " if p.get("code") else "") + str(p.get("meaning", "")).split(" (")[0]
                                      for p in it.get("plates", []))
            if (it.get("applies_to") or {}).get("approach"):
                text += f" [{it['applies_to']['approach']}]"
        label("furniture", text, it["at"], 3.5 if k == "sign" else 2.3)
    V = json.loads((LAYERS / "vegetation.json").read_text())
    for t in V.get("trees", []):
        B.ring("vegetation:tree", t["at"], max(t.get("crown_width_m") or [3]) / 2, colour("tree"),
               lift=float(t.get("crown_base_m") or 2))
        B.post("vegetation:trunk", t["at"], float(t.get("height_m") or 5), (120, 80, 40), r=0.15)
        label("vegetation", f"{t.get('name', t['id'])}: {str(t.get('species', '')).split(' (')[0]}", t["at"],
              float(t.get("height_m") or 5) + 0.5)
    for kind in ("shrubs", "hedges"):
        for s in V.get(kind, []):
            line = s.get("line") or s.get("outline")
            if line:
                B.ribbon(f"vegetation:{kind}", line, 0.3, (20, 120, 40), lift=0.3, closed=bool(s.get("closed")))
    out = ROOT / "out" / "ue" / area.dir.name / "layers"
    out.mkdir(parents=True, exist_ok=True)
    files = []
    for layer in ("surfaces", "use", "kerbs", "markings", "furniture", "vegetation"):
        sc = B.scene(layer)
        if sc.geometry:
            f = out / f"{layer}.glb"
            sc.export(f)
            files.append({"name": layer, "glb": str(f), "types": sorted(k.split(":")[1] for k in sc.geometry)})
    (out / "labels.json").write_text(json.dumps(labels, ensure_ascii=False, indent=0))
    return files, str(out / "labels.json")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="nw_street_ground")
    a = ap.parse_args(argv)
    files, lab = build(a.model)
    for f in files:
        print(f["name"], len(f["types"]), "types:", ", ".join(f["types"])[:120])
    print(lab)


if __name__ == "__main__":
    main()
