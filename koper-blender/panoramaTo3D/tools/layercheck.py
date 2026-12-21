"""Checks a ground model's recognition layers for the faults the D check rounds kept finding, before building.

    uv run python -m tools.layercheck <model>          (exit code 1 on errors)

Each check is one lesson from the fix rounds of ground model D (Nov 2026):
  vocabulary every region type and line type is one the generator knows (p3d/variant_c/vocab.py; an unknown one used to
             become fine asphalt silently); ground_material is a generator material; type and look agree where it is
             cheap to tell (errors): 'paving' (red granules) not grey, grass green, no green hard surface; a warning
             where the region's texture words name another kind and not its own (stale words or a wrong type)
  lines      the surfaces layer's lines: known type, at least 2 points, a sane width, inside the extent
  surfaces   valid polygons; the extent covered (gaps / overlaps in m2, after the generator's priority order);
             no slivers under 0.2 m2; no needles (parts under 16 cm wide, > 0.15 m2); road asphalt reaching more than 0.3 m onto the raised side of a barrier kerb
             (it was built as road-level strips behind kerbs); wobbly edges: lawn / hard-surface boundaries that a
             p3d.curvefit fit moves by more than 0.12 m on average (green-pixel traces; real edges are straight or
             smoothly curved, ragged only for grass_border / dirt_grass)
  kerbs      free ends 0.3-3 m short of another kerb (run tools.kerbjoin: the stones usually continue);
             self-intersections; folds (> 60 deg between vertices < 0.3 m apart); sections not running 0..length;
             ends just inside the extent (< 0.3 m: sliver end caps at the model edge)
  markings   load with p3d.paint.markings_from_layer; paint on a raised kerb line (> 3 cm);
             possible car bay dividers stopping short of the kerb
  structures the structures layer (steps, walls, retaining walls, plinths, raised beds: p3d/variant_c/structures.py):
             known kind and material, geometry, sane heights / risers, evidence per item (errors); overlaps between
             structures, footprints that cut a kerb (warnings)
  furniture  rectangular covers without heading_deg (laid along the a axis whatever the photo shows); p3d.furniture.plan
  sources    items whose evidence names the orthophoto where a panorama sees the ground (the ortho is 16 cm and ~0.3 m
             off the lidar; out/groundview/<area>/edit/winner.png tells where panoramas see)
Warnings are listed, errors fail. Read the list; not every warning is wrong.
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys

import numpy as np
from PIL import Image
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from p3d.variant_c.vocab import LINE_TYPES, PRIORITY, SURFACE_TYPES
from tools.common import ROOT

GREEN = {"grass", "grass_border", "dirt_grass", "bushes", "bare_soil", "dirt", "planted_bed"}
RAGGED_OK = {"grass_border", "dirt_grass", "dirt", "bare_soil", "bushes", "planted_bed"}
# words in a region's texture / condition that name a kind of surface, and the types that kind may be. A region whose
# words name another kind and none of its own is mistyped (Titov trg: grey limestone flags typed 'paving', red granules).
KINDS = [
    (("limestone", "sandstone", "istrian", "flagstone", "stone flag", "stone slab", "flags"), {"stone_slabs", "stone_slabs_sawn", "stone_band"}),
    (("sett", "cobble"), {"setts", "sett_paving"}),
    (("asphalt", "tarmac", "bitumen"), {"asphalt_road", "asphalt_patch", "asphalt_path"}),
    (("lawn", "turf", "grass"), {"grass", "grass_border", "dirt_grass", "grass_pavers", "bare_soil", "bushes", "planted_bed", "dirt"}),
    (("crushed brick", "granule", "red gravel"), {"paving"}),
    (("concrete",), {"concrete", "concrete_steps", "concrete_pavers", "grass_pavers", "kerb"}),
]


def vocabulary(regions, lines, err, warn, materials):
    """Surface and line types the generator knows; type / look agreement (cheap checks)."""
    for r in regions:
        t, rid = r.get("type"), r.get("id")
        if t not in SURFACE_TYPES:
            err.append(f"surface {rid}: type {t!r} is not in the generator's vocabulary (p3d/variant_c/vocab.py): "
                       + ", ".join(SURFACE_TYPES))
            continue
        gm = r.get("ground_material")
        if gm and gm not in materials:
            err.append(f"surface {rid}: ground_material {gm!r} is not a generator material (genc.MATS)")
        c = r.get("colour")
        if c is not None and len(c) >= 3:
            R_, G_, B_ = (float(x) for x in c[:3])
            if t == "paving" and R_ - B_ < 25:
                err.append(f"surface {rid}: type 'paving' is RED granules but its colour {list(c)} is not red: grey stone "
                           "flags are stone_slabs / stone_slabs_sawn")
            if t == "grass" and G_ < max(R_, B_):
                err.append(f"surface {rid}: grass with a colour that is not green {list(c)}")
            if t not in GREEN and t != "grass_pavers" and G_ > R_ + 15 and G_ > B_ + 15:
                err.append(f"surface {rid}: hard surface '{t}' with a green colour {list(c)}")
        words = " ".join(str(r.get(k) or "") for k in ("texture", "condition")).lower()
        own = [kw for kw, types in KINDS if t in types]
        if words and not any(w in words for kws in own for w in kws):
            other = [kws[0] for kws, types in KINDS if t not in types and any(w in words for w in kws)]
            if other:
                warn.append(f"surface {rid}: type '{t}' but its texture / condition says {', '.join(other)} "
                           f"({words[:80]!r})")
    for ln in lines:
        lid = ln.get("id")
        if ln.get("type") not in LINE_TYPES:
            err.append(f"line {lid}: type {ln.get('type')!r} is not a line type (vocab.LINE_TYPES): " + ", ".join(LINE_TYPES))
            continue
        if len(ln.get("line") or []) < 2:
            err.append(f"line {lid}: fewer than 2 points")
            continue
        w = float(ln.get("width_m") or LINE_TYPES[ln["type"]]["width"])
        if not 0.05 <= w <= 1.5:
            err.append(f"line {lid}: width {w} m (0.05-1.5)")


def check_weathering(patches, extent):
    """Check optional Studio paving marks without treating them as coverage regions."""
    if not isinstance(patches, list):
        yield "weathering must be a list of observed patches"
        return
    for i, patch in enumerate(patches):
        label = f"weathering {i}"
        if not isinstance(patch, dict) or patch.get("kind") not in ("stain", "soil_wash", "polish", "clean"):
            yield f"{label}: expected stain, soil_wash, polish or clean"
            continue
        if not patch.get("evidence"):
            yield f"{label}: missing evidence for the traced patch"
        try:
            polygon = Polygon(patch.get("outline"), patch.get("holes"))
        except (ValueError, TypeError):
            polygon = None
        if polygon is None or not polygon.is_valid or polygon.area <= 0:
            yield f"{label}: invalid polygon"
        elif not extent.intersects(polygon):
            yield f"{label}: outside the extent"


def parking_warnings(markings, kerbs, extent):
    """Suggest a photo check for mid-bay stops. Never fill intentional gaps automatically."""
    roadsides = unary_union([LineString(k["line"]) for k in kerbs if len(k.get("line", [])) >= 2])
    if roadsides.is_empty:
        return
    a, A, b, B = extent
    tile = box(a, b, A, B)
    lines = [m for m in markings if m.get("meaning") == "parking_line" and m.get("type") == "line"
             and len(m.get("line", [])) >= 2]
    paint = unary_union([LineString(m["line"]) for m in lines])
    for m in lines:
        # Ignore short corner marks and full-length dividers. Look along both
        # bearings because a line may have been traced from either end.
        points = np.asarray(m["line"], float)
        for start, end in zip(points[:-1], points[1:]):
            length = np.linalg.norm(end - start)
            if not 1.8 <= length < 4:
                continue
            for p, q in ((start, end), (end, start)):
                unit = (q - p) / length
                ray = LineString([q, p + 5.6 * unit]).intersection(tile)
                hit = ray.intersection(roadsides)
                if hit.is_empty:
                    continue
                gap = Point(q).distance(hit)
                if gap < 0.8 or length + gap < 4.0:
                    continue
                if paint.distance(Point(q + 0.35 * unit)) < 0.12:
                    continue  # divider already continues past a joint
                yield (f"parking {m.get('id', '?')} ends {gap:.2f} m before the kerb. "
                       "Check for paint hidden by a vehicle or an intentional corner mark.")
                break


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    a = ap.parse_args(argv)
    mod = importlib.import_module(f"models.{a.model}")
    L = mod.layers()
    A0, A1, B0, B1 = mod.EXTENT
    E = box(A0, B0, A1, B1)
    err, warn = [], []

    # --- vocabulary
    from p3d.variant_c.genc import MATS
    vocabulary(L["surfaces"]["regions"], L["surfaces"].get("lines", []), err, warn, MATS)  # shared materials only
    err.extend(check_weathering(L["surfaces"].get("weathering", []), E))
    for ln in L["surfaces"].get("lines", []):
        if len(ln.get("line") or []) >= 2 and not LineString(ln["line"]).intersects(E):
            warn.append(f"line {ln.get('id')}: outside the extent")

    # --- check the traced inlays against independent survey returns
    if (ROOT / "ground-context.json").is_file() and not err:
        from p3d.area import Area
        from p3d.paving_review import inspect_bands
        for row in inspect_bands(Area(ROOT / mod.AREA), mod.FRAME, L["surfaces"]):
            warn.append(f"stone band {row['id']}: {row['issue']}")

    # --- surfaces
    regs = []
    for r in L["surfaces"]["regions"]:
        P = Polygon(r["outline"], r.get("holes") or [])
        if not P.is_valid:
            err.append(f"surface {r['id']}: invalid polygon")
            P = P.buffer(0)
        regs.append((r, P))
    order = sorted(regs, key=lambda t: PRIORITY.index(t[0]["type"]) if t[0]["type"] in PRIORITY else len(PRIORITY))
    taken, pieces, needles = Polygon(), [], []
    for r, P in order:
        if r["type"] == "kerb":
            continue
        g = P.intersection(E).difference(taken)
        taken = unary_union([taken, g])
        pieces.append((r, g))
        if 0 < g.area < 0.2:
            warn.append(f"surface {r['id']}: sliver {g.area:.2f} m2 after priority")
        # needles: parts narrower than 16 cm (the generator gives them away; many of them mean a bad outline)
        if g.area > 0.2:
            needle = g.difference(g.buffer(-0.08, join_style="mitre").buffer(0.08, join_style="mitre", mitre_limit=1.8)).area
            if needle > 0.15:
                needles.append((needle, r["id"]))
    if needles:
        needles.sort(reverse=True)
        warn.append(f"{len(needles)} surfaces have needles / strips under 16 cm ({sum(n for n, _ in needles):.1f} m2; the "
                    f"generator gives them to their neighbours, large ones mean an outline off the kerbs): "
                    + ", ".join(f"{i} {n:.1f}" for n, i in needles[:8]))
    gap = E.difference(taken).area
    # (kerb strips and the generator's gap filling cover small gaps; a large one is a missing region)
    (err if gap > 50.0 else warn).append(f"surfaces: {gap:.2f} m2 of the extent not covered by regions (kerb strips and "
                                          f"the generator's gap filling take small gaps)")
    # asphalt road on the raised side of barrier kerbs
    roads = unary_union([g for r, g in pieces if r["type"] in ("asphalt_road", "asphalt_patch")])
    for k in L["kerbs"]["kerbs"]:
        if k.get("raised") not in ("left", "right") or float(k.get("height_m") or 0) < 0.08 or len(k["line"]) < 2:
            continue
        ln = LineString(k["line"])
        side = 1 if k["raised"] == "left" else -1
        band = ln.buffer(side * 0.9, single_sided=True).difference(ln.buffer(0.3))
        bad = band.intersection(roads).area
        if bad > 1.0:
            warn.append(f"kerb {k['id']}: {bad:.1f} m2 of road asphalt behind the raised face (road-level strip?)")
    # wobbly lawn / hard edges
    try:
        from p3d.curvefit import fit_curve
        green = unary_union([g for r, g in pieces if r["type"] in GREEN - RAGGED_OK])
        hard = unary_union([g for r, g in pieces if r["type"] not in GREEN and r["type"] != "under_building"])
        # A paved tile can have no lawn. Shapely collections have no boundary.
        if green.geom_type == "GeometryCollection":
            green = green.buffer(0)
        edge = green.boundary.intersection(hard.buffer(0.05))
        for part in getattr(edge, "geoms", [edge]):
            if not isinstance(part, LineString) or part.length < 4:
                continue
            q = np.asarray(part.simplify(0.01).coords)
            try:
                fitted = LineString(np.asarray(fit_curve(q)))
            except Exception:
                continue
            dev = np.mean([fitted.distance(Point(p)) for p in q])
            if 0.12 < dev < 1.5:  # (larger: the fit itself failed on a branching boundary)
                c = part.interpolate(0.5, normalized=True)
                warn.append(f"wobbly lawn edge at ({c.x:.1f}, {c.y:.1f}), {part.length:.1f} m, mean {dev * 100:.0f} cm off a smooth fit")
    except ImportError:
        pass

    # --- kerbs
    klines = {k["id"]: LineString(k["line"]) for k in L["kerbs"]["kerbs"] if len(k["line"]) > 1}
    for k in L["kerbs"]["kerbs"]:
        if k.get("raised") not in ("left", "right") or len(k["line"]) < 2 or np.allclose(k["line"][0], k["line"][-1]):
            continue
        for end in (k["line"][0], k["line"][-1]):
            P_ = Point(end)
            if min(end[0] - A0, A1 - end[0], end[1] - B0, B1 - end[1]) < 0.5:
                continue
            dists = [(g.distance(P_), i) for i, g in klines.items() if i != k["id"]]
            if dists:
                dmin, oid = min(dists)
                if 0.3 < dmin < 3.0:
                    warn.append(f"kerb {k['id']}: free end {dmin:.1f} m short of {oid} (stones continuing? tools.kerbjoin)")
    for k in L["kerbs"]["kerbs"]:
        q = np.asarray(k["line"], float)
        if len(q) < 2:
            continue
        ln = LineString(q)
        if not ln.is_simple and not np.allclose(q[0], q[-1]):
            err.append(f"kerb {k['id']}: self-intersecting")
        d = np.diff(q, axis=0)
        n = np.linalg.norm(d, axis=1)
        u = d / np.maximum(n[:, None], 1e-9)
        ang = np.degrees(np.arccos(np.clip((u[1:] * u[:-1]).sum(1), -1, 1)))
        short = np.minimum(n[1:], n[:-1]) < 0.3
        if (ang[short] > 60).any():
            err.append(f"kerb {k['id']}: fold > 60 deg between short segments")
        secs = k.get("sections") or []
        if secs and (abs(secs[0]["from_m"]) > 0.05 or abs(secs[-1]["to_m"] - ln.length) > 0.1):
            warn.append(f"kerb {k['id']}: sections run {secs[0]['from_m']}..{secs[-1]['to_m']}, line is {ln.length:.2f} m")
        if not np.allclose(q[0], q[-1]):
            for p in (q[0], q[-1]):
                inside = min(p[0] - A0, A1 - p[0], p[1] - B0, B1 - p[1])
                if 0 < inside < 0.3:
                    warn.append(f"kerb {k['id']}: end {inside * 100:.0f} cm inside the extent edge (sliver end cap)")

    # --- markings
    try:
        from p3d.paint import markings_from_layer
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(L["markings"], f)
        ms = markings_from_layer(f.name, extent=mod.EXTENT)
        warn.extend(parking_warnings(L["markings"].get("markings", []), L["kerbs"]["kerbs"], mod.EXTENT))
        raised = unary_union([LineString(k["line"]).buffer(0.08) for k in L["kerbs"]["kerbs"]
                              if len(k["line"]) > 1 and float(k.get("height_m") or 0) >= 0.05])
        for m in ms:
            ov = m["geom"].intersection(raised).area
            if ov > 0.03:
                warn.append(f"marking {m.get('id', '?')}: {ov:.2f} m2 on a raised kerb")
    except Exception as e:  # noqa: BLE001
        err.append(f"markings: do not load ({e!r})")

    # --- structures
    st = L.get("structures") or {}
    if st.get("items"):
        from p3d.variant_c.structures import footprint, validate
        fps = []
        for it in st["items"]:
            e = validate(it)
            err += e
            if not e:
                fps.append((it["id"], footprint(it)))
        for i, (ia, ga) in enumerate(fps):
            for ib, gb in fps[i + 1:]:
                ov = ga.intersection(gb).area
                if ov > 0.02:
                    warn.append(f"structures {ia} and {ib} overlap by {ov:.2f} m2")
        kl = unary_union([LineString(k["line"]) for k in L["kerbs"]["kerbs"] if len(k["line"]) > 1])
        for i, g in fps:
            cut = g.buffer(-0.05).intersection(kl).length
            if cut > 0.5:
                warn.append(f"structure {i}: {cut:.1f} m of kerb line inside its footprint (the kerb is built through it)")

    # --- furniture
    rect = {"service_cover", "manhole", "grate", "valve"}
    nohead = []
    for it in L["furniture"]["items"]:
        if it["kind"] in rect and it.get("shape", "rect") not in ("round", "circle") and "heading_deg" not in it \
                and "diameter_m" not in it:
            nohead.append(it["id"])
    if nohead:
        warn.append(f"{len(nohead)} rectangular covers without heading_deg (laid along a; fine only if the photo shows "
                    f"them so): " + ", ".join(nohead[:12]) + (" ..." if len(nohead) > 12 else ""))
    try:
        from p3d.furniture import plan
        plan(L["furniture"]["items"])
    except TypeError:
        pass
    except Exception as e:  # noqa: BLE001
        err.append(f"furniture: plan fails ({e!r})")

    # --- sources: orthophoto evidence where a panorama sees
    ortho = []
    win = ROOT / "out" / "groundview" / mod.AREA.split("/")[-1] / "edit" / "winner.png"
    if win.exists():
        W = np.asarray(Image.open(win).convert("RGB")).sum(-1) > 0
        a0, b0, px = A0 - 5, B0 - 5, 0.025
        seen = lambda x, y: 0 <= int((y - b0) / px) < W.shape[0] and 0 <= int((x - a0) / px) < W.shape[1] and W[int((y - b0) / px), int((x - a0) / px)]
        for layer, key, geo in (("surfaces", "regions", "outline"), ("markings", "markings", None), ("furniture", "items", "at")):
            for it in L[layer][key]:
                ev = json.dumps({k: it.get(k) for k in ("evidence", "source", "note")}).lower()
                if "ortho" not in ev or it.get("inferred"):
                    continue
                g = it.get(geo) if geo else (it.get("outline") or it.get("line"))
                if not g:
                    continue
                c = np.asarray(g, float).reshape(-1, 2).mean(0)
                if seen(*c):
                    ortho.append(f"{layer}:{it['id']}")

    if ortho:
        warn.append(f"{len(ortho)} items cite the orthophoto where a panorama sees the ground (re-check them on the "
                    f"ground view): " + ", ".join(ortho[:12]) + (" ..." if len(ortho) > 12 else ""))
    for w in warn:
        print("WARN ", w)
    for e in err:
        print("ERROR", e)
    print(f"{len(err)} errors, {len(warn)} warnings")
    sys.exit(1 if err else 0)


if __name__ == "__main__":
    main()
