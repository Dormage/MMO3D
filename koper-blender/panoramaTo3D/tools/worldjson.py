"""Engine-independent description of an area: what is where and what it is for, in metres from the area origin.

    uv run python -m tools.worldjson [--area areas/nw-street] [--models ...] [--layers-model nw_street_ground]

Writes out/world/<area>/world.json (docs/integration.md, "world.json"):
  area, crs, origin_e_n_h, axes      the frame: [east, north, height] metres from origin_e_n_h
  models                             name, kind, glb (path from the project root), offset_m (model origin - area origin)
  areas                              every surfaces.json region: id, type, surface (look class), use (+ use_detail,
                                     use_parts, use_source), polygon_m / holes_m
  markings                           id, meaning, code, arrow_kind, direction (unit [e, n]), geometry_m (painted
                                     polygons), line_m (when the layer has a line), applies_to (region ids)
  kerbs                              id, type, raised side, height_m, material, sections, line_m
  signs                              the sign instances (plates with code / meaning, role, applies_to)
  instances                          every instance of every model (instances.json), with its model name
  buildings                          id, model, footprint_m, base_m / top_m / height_m, entrances (none known yet: [])
Positions are local metres from the area origin. Fields the recognition layers do not have yet are left out or null.
Reads the built models' manifest.json / instances.json, so run it after the builds.
"""
from __future__ import annotations

import argparse
import importlib
import json

import numpy as np
from shapely.geometry import MultiPolygon, Polygon

from p3d.area import Area
from p3d.semantics import region_use
from tools.common import ROOT

AREA_MODELS = ["nw_street_ground_d", "nw_street_vegetation_c", "koper_office", "b100200000309443550"]
LAYERS = ROOT / "models" / "data" / "layers"


def _r(a, k=3):
    return np.round(np.asarray(a, float), k).tolist()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--area", default="areas/nw-street")
    ap.add_argument("--models", nargs="*", default=AREA_MODELS)
    ap.add_argument("--layers-model", default="nw_street_ground_d", help="model whose layers are used (its own LAYERS where it has them)")
    a = ap.parse_args(argv)
    area = Area(ROOT / a.area)
    origin = np.asarray(area.origin, float)
    lm = importlib.import_module(f"models.{a.layers_model}")
    F = lm.FRAME  # layers are in this model's (a, b) frame
    own = getattr(lm, "LAYERS", LAYERS)
    from p3d.paint import marking_geom
    from p3d.variant_c.genc import SEM, mat_key

    def W(ab):  # (a, b) points -> local [e, n]
        ab = np.asarray(ab, float).reshape(-1, 2)
        return F.to_world(np.c_[ab, np.zeros(len(ab))])[:, :2]

    def Wdir(d):
        v = np.asarray(d, float)[0] * F.u + np.asarray(d, float)[1] * F.v
        return _r(v / (np.linalg.norm(v) + 1e-12), 4)

    layer = {k: json.loads(((own if (own / f"{k}.json").exists() else LAYERS) / f"{k}.json").read_text())
             for k in ("surfaces", "markings", "kerbs", "furniture")}

    # --- surfaces -------------------------------------------------------------------------------------------
    areas = []
    for r in layer["surfaces"]["regions"]:
        use, src = region_use(r)
        e = {"id": r["id"], "type": r["type"], "surface": SEM.get(mat_key(r), ("other",))[0] if r["type"] != "kerb" else "kerb_concrete",
             "use": use, "use_source": src}
        for k in ("use_detail", "use_parts"):
            if r.get(k) is not None:
                e[k] = r[k]
        e["polygon_m"] = _r(W(r["outline"]))
        if r.get("holes"):
            e["holes_m"] = [_r(W(h)) for h in r["holes"]]
        areas.append(e)

    # --- markings -------------------------------------------------------------------------------------------
    markings = []
    for m in layer["markings"]["markings"]:
        g = marking_geom(m)
        polys = [] if g is None or g.is_empty else (list(g.geoms) if isinstance(g, MultiPolygon) else [g] if isinstance(g, Polygon) else
                                                    [p for p in getattr(g, "geoms", []) if isinstance(p, Polygon)])
        e = {"id": m.get("id"), "meaning": m.get("meaning"), "code": m.get("code"), "type": m.get("type")}
        if m.get("arrow_kind"):
            e["arrow_kind"] = m["arrow_kind"]
        d = (m.get("arrow") or {}).get("direction") or m.get("direction")
        if d is not None and np.ndim(d) == 1 and len(d) == 2:
            e["direction"] = Wdir(d)
        if m.get("line"):
            e["line_m"] = _r(W(m["line"]))
        e["geometry_m"] = [{"outline": _r(W(np.asarray(p.exterior.coords)[:-1])),
                            **({"holes": [_r(W(np.asarray(h.coords)[:-1])) for h in p.interiors]} if p.interiors else {})} for p in polys]
        e["applies_to"] = m.get("applies_to", [])
        markings.append(e)
    for t in layer["markings"].get("text", []):
        markings.append({"id": f"text_{t['text'].lower()}_{len(markings)}", "meaning": "text", "text": t["text"],
                         "position_m": _r(W(t["at"])[0]), "direction": Wdir(t["direction"]) if t.get("direction") else None,
                         "applies_to": t.get("applies_to", [])})

    # --- kerbs ----------------------------------------------------------------------------------------------
    kerbs = [{"id": k["id"], "type": k["type"], "raised": k.get("raised"), "height_m": k.get("height_m"),
              "material": k.get("material"), "sections": k.get("sections", []), "line_m": _r(W(k["line"]))}
             for k in layer["kerbs"]["kerbs"] if len(k.get("line", [])) > 1]

    # --- models, instances, buildings -----------------------------------------------------------------------
    models, instances, buildings = [], [], []
    for name in a.models:
        d = ROOT / "out" / name
        man = json.loads((d / "manifest.json").read_text())
        off = np.asarray(man["origin_e_n_h"], float) - origin
        models.append({"name": name, "kind": man.get("kind"), "id": man.get("id"), "glb": f"out/{name}/{man['glb']}",
                       "offset_m": _r(off), "manifest": f"out/{name}/manifest.json"})
        if (d / "instances.json").exists():
            for it in json.loads((d / "instances.json").read_text()):
                it = {"model": name, **it}
                p = it.get("position_m")
                if p is not None:
                    it["position_m"] = [None if v is None else round(v + o, 3) for v, o in zip(p, off)]
                for key in ("line_m",):
                    if it.get(key):
                        L = np.asarray(it[key], float)
                        it[key] = _r(L + off[:L.shape[1]])
                instances.append(it)
        if man.get("kind") == "building":
            from p3d.data import Job

            job = Job(ROOT / man["job"])
            (lo, hi) = np.asarray(man["bbox_local_xyz"], float)
            base, top = lo[2] + off[2] + 0.3, hi[2] + off[2]  # walls start 0.3 m below the lowest ground
            buildings.append({"id": man.get("id", name), "model": name, "footprint_m": _r(job.outline + (job.origin[:2] - origin[:2])),
                              "base_m": round(float(base), 2), "top_m": round(float(top), 2), "height_m": round(float(top - base), 2),
                              "entrances": []})
    signs = [i for i in instances if i.get("kind") == "sign"]

    world = {"area": area.dir.name, "id": area.meta.get("id"), "crs": "EPSG:3794", "origin_e_n_h": origin.tolist(),
             "axes": "positions [east, north, height] in metres from origin_e_n_h (x east, y north, z up); yaw_deg counter-clockwise "
                     "from east; glTF files use +x east, +y up, -z north",
             "bbox_m": _r([area.lo, area.hi]), "models": models, "areas": areas, "markings": markings, "kerbs": kerbs,
             "signs": signs, "instances": instances, "buildings": buildings,
             "sources": {"layers": f"{own.relative_to(ROOT)} where present, else models/data/layers (surfaces, markings, kerbs, furniture)", "layers_frame": f"models/{a.layers_model}.py FRAME"}}
    out = ROOT / "out" / "world" / area.dir.name
    out.mkdir(parents=True, exist_ok=True)
    (out / "world.json").write_text(json.dumps(world, indent=1, ensure_ascii=False))
    from collections import Counter

    print(out / "world.json", f"{(out / 'world.json').stat().st_size / 1e6:.2f} MB:", len(areas), "areas", dict(Counter(e["use"] for e in areas)),
          len(markings), "markings,", len(kerbs), "kerbs,", len(signs), "signs,", len(instances), "instances,", len(buildings), "buildings")


if __name__ == "__main__":
    main()
