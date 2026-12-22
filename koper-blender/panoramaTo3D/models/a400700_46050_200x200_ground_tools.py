"""Helpers for models/a400700_46050_200x200_ground.py (this area only).

Moved into the shared tools (Nov 2026); the commands below only say where:
    seedposes   -> p3d.area.Area.google_poses (tilt, roll and the EPSG:3794 grid convergence) is the seed of every job
                   without alignment.json; nothing to write
    masktiles   -> tools.panoseg masks partial panoramas' missing tiles as it segments (--mask-tiles: existing labels)
    acceptfits  -> tools.groundedit <model> --fitposes --accept-beyond [M]
    tool        -> every tool takes the model's own LAYERS (and base layers) from the model file
                   (tools.common.layer_dirs): run tools.<name> a400700_46050_200x200_ground directly; surfseg's old-town
                   defaults are the model's SURFSEG_DEFAULT
    flagstones  -> the shared old-town vocabulary (p3d/variant_c/vocab.py: stone_slabs, stone_slabs_sawn, stone_band,
                   sett_paving; lines sett_line, stone_band, drain_channel, slot_drain)
Still here: seg (panoseg in shards), basesurf, lidarkerbs, finalize, manifest.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
MODEL = "a400700_46050_200x200_ground"
AREA_DIR = ROOT / "areas" / "a400700_46050_200x200"


def seg(shard, nshards):
    """tools.panoseg for every nshards-th panorama (ids starting with '-' trip its --only argument)."""
    import cv2
    from PIL import Image

    import tools.panoseg as PS

    import os

    cv2.setNumThreads(int(os.environ.get("P3D_CV_THREADS", "0")) or -1)
    out = ROOT / "out" / "groundview" / AREA_DIR.name / "seg"
    out.mkdir(parents=True, exist_ok=True)
    net =cv2.dnn.readNetFromONNX(str(PS.MODEL))
    ids = [m["pano_id"] for m in json.loads((AREA_DIR / "panoramas.json").read_text()) if m.get("tilt")][shard::nshards]
    for i, pid in enumerate(ids):
        f = out / f"{pid}.png"
        if f.exists():
            continue
        path = next(iter(sorted((AREA_DIR / "panoramas").glob(f"{pid}*.jpg"))))
        Image.fromarray(PS.segment_pano(net, np.asarray(Image.open(path).convert("RGB")))).save(f)
        print(f"{i + 1}/{len(ids)} {pid}", flush=True)


ASPH_REACH = 8.0


def basesurf():
    """LAYERS/base/surfaces.json: the "previous layer" tools.surfseg takes the KIND of surface from (it takes WHERE from
    the panorama labels). There was none for this area: building footprints (GURS), grass where the lidar ground is green
    (NDVI > 0.05 and excess green > 0.02, cleaned, >= 3 m2), asphalt ZONES along OSM's asphalt ways (ASPH_REACH m either
    side, cut at the buildings) and its parking areas (tools.surfseg then keeps asphalt only where the panoramas say
    road, stone flags where they say pavement), and the old town's stone flags (type stone_slabs) everywhere else."""
    import cv2
    from shapely.geometry import LineString, Polygon, box
    from shapely.ops import unary_union

    from p3d.area import Area
    from models.a400700_46050_200x200_ground import LAYERS

    area = Area(AREA_DIR)
    E = box(-105, -105, 105, 105)
    ab = lambda pts: [(x, -y) for x, y in pts]
    bld = unary_union([Polygon(ab(b["ring"])).buffer(0) for b in area.buildings]).intersection(E)
    # lidar grass on a 0.25 m grid
    L = area.lidar
    g = L["cls"] == 2
    xyz, rgb, ndvi = L["xyz"][g], L["rgb"][g], L["ndvi"][g]
    exg = (2 * rgb[:, 1] - rgb[:, 0] - rgb[:, 2]) / (rgb.sum(1) + 1e-6)
    px, n = 0.25, int(210 / 0.25)
    c = ((xyz[:, 0] + 105) / px).astype(int)
    r = ((-xyz[:, 1] + 105) / px).astype(int)
    k = (c >= 0) & (r >= 0) & (c < n) & (r < n)
    vote = np.zeros((n, n), np.float32)
    cnt = np.zeros((n, n), np.float32)
    np.add.at(vote, (r[k], c[k]), ((ndvi[k] > 0.05) & (exg[k] > 0.02)).astype(np.float32))
    np.add.at(cnt, (r[k], c[k]), 1)
    m = ((vote / np.maximum(cnt, 1)) > 0.5).astype(np.uint8)
    m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    grass = unary_union([Polygon((cc[:, 0, :] + 0.5) * px - 105).buffer(0) for cc in cs if len(cc) >= 3])
    grass = grass.difference(bld)
    asph = []
    for f in area.osm:
        p, geo = f["properties"], f["geometry"]
        if geo["type"] == "LineString" and p.get("highway") and p.get("surface") == "asphalt":
            asph.append(LineString(ab(geo["local"])).buffer(ASPH_REACH, cap_style="flat"))  # no round caps into the squares
        if geo["type"] == "Polygon" and p.get("amenity") in ("parking", "parking_space"):
            asph.append(Polygon(ab(geo["local"][0])).buffer(1.0))
    asph = unary_union(asph).difference(bld).difference(grass).intersection(E)
    paving = E.difference(unary_union([bld, grass, asph]))
    regs = []

    def add(geom, t, colour, use, ev):
        for poly in getattr(geom, "geoms", [geom]):
            if poly.geom_type != "Polygon" or poly.area < 3.0:
                continue
            regs.append({"id": f"{t}_{len(regs)}", "type": t, "outline": np.round(np.asarray(poly.exterior.coords), 3).tolist(),
                         "holes": [np.round(np.asarray(h.coords), 3).tolist() for h in poly.interiors if Polygon(h).area > 0.3],
                         "colour": colour, "use": use, "evidence": ev, "confidence": 0.4})

    add(bld, "under_building", [150, 150, 150], "under_building", "buildings.geojson (GURS footprints)")
    add(grass, "grass", [96, 112, 62], "lawn", "lidar ground NDVI / excess green")
    add(asph, "asphalt_road", [118, 116, 112], "carriageway", f"OSM asphalt ways ({ASPH_REACH} m either side, cut at buildings) and parking areas: kind only")
    add(paving, "stone_slabs", [136, 134, 129], "footway", "old town default: limestone flags (OSM: sett / paving_stones)")
    d = LAYERS / "base"
    d.mkdir(parents=True, exist_ok=True)
    (d / "surfaces.json").write_text(json.dumps({"source": basesurf.__doc__, "regions": regs, "defects": []}, indent=1))
    from collections import Counter
    print(len(regs), Counter(r["type"] for r in regs))


def _thin(m):
    """Zhang-Suen thinning of a boolean image (no skimage / opencv-contrib here)."""
    m = np.pad(m.astype(np.uint8), 1)
    while True:
        changed = False
        for step in (0, 1):
            P = [np.roll(np.roll(m, -dy, 0), -dx, 1) for dy, dx in
                 ((-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1))]
            B = sum(P)
            A = sum(((P[i] == 0) & (P[(i + 1) % 8] == 1)).astype(np.uint8) for i in range(8))
            if step == 0:
                c = (P[0] * P[2] * P[4] == 0) & (P[2] * P[4] * P[6] == 0)
            else:
                c = (P[0] * P[2] * P[6] == 0) & (P[0] * P[4] * P[6] == 0)
            rm = (m == 1) & (B >= 2) & (B <= 6) & (A == 1) & c
            if rm.any():
                m[rm] = 0
                changed = True
        if not changed:
            return m[1:-1, 1:-1].astype(bool)


def _paths(sk):
    """Pixel paths of a skeleton: walks between end points / junctions (8-connected), as (row, col) arrays."""
    pts = set(zip(*np.nonzero(sk)))
    nb = lambda p: [(p[0] + dy, p[1] + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if (dy or dx) and (p[0] + dy, p[1] + dx) in pts]
    nodes = {p for p in pts if len(nb(p)) != 2}
    used, out = set(), []
    for s in list(nodes) + sorted(pts):
        for q in nb(s):
            if (s, q) in used:
                continue
            path, prev, cur = [s], s, q
            used.add((s, q))
            used.add((q, s))
            while True:
                path.append(cur)
                if cur in nodes or cur == s:
                    break
                nxt = [r for r in nb(cur) if r != prev and (cur, r) not in used]
                if not nxt:
                    break
                used.add((cur, nxt[0]))
                used.add((nxt[0], cur))
                prev, cur = cur, nxt[0]
            out.append(np.array(path))
        nodes.add(s)
    return out


def lidarkerbs(min_len=3.0):
    """LAYERS/kerbs.json from the raw lidar: the panorama-label kerbs (tools.kerbseg) were label edges on flush stone
    paving, with no step. Here a kerb is a step of 5-40 cm in the lidar ground (0.25 m grid, as the lidar sheets draw
    it), long (>= min_len m), outside the building footprints and not along a wall (0.3 m: plinths); each traced line is
    snapped onto the step in the raw points (p3d.snap.snap_line: raised side and height), smoothed (p3d.curvefit),
    and typed by height: barrier >= 9 cm, low 4-9 cm. The panorama ground view then checks them."""
    import cv2
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union

    from p3d.area import Area
    from p3d.curvefit import fit_curve
    from p3d.snap import snap_line
    from models.a400700_46050_200x200_ground import FRAME, LAYERS

    area = Area(AREA_DIR)
    T = area.terrain
    zz = cv2.medianBlur(T.z.astype(np.float32), 5)
    rng_ = cv2.dilate(zz, np.ones((3, 3))) - cv2.erode(zz, np.ones((3, 3)))
    step = (rng_ > 0.05) & (rng_ < 0.40) & T.known
    bld = unary_union([Polygon(b["ring"]).buffer(0) for b in area.buildings]).buffer(0.3)
    H, W = zz.shape
    bm = np.zeros((H, W), np.uint8)
    for poly in getattr(bld, "geoms", [bld]):
        q = (np.asarray(poly.exterior.coords) - T.lo) / T.cell
        cv2.fillPoly(bm, [np.round(q * 4).astype(np.int32)], 1, shift=2)
    step &= bm == 0
    n, lab, stats, _ = cv2.connectedComponentsWithStats(step.astype(np.uint8), connectivity=8)
    step = np.isin(lab, np.nonzero(stats[:, cv2.CC_STAT_AREA] >= 12)[0][1:])
    sk = _thin(step)
    kerbs = []
    for path in _paths(sk):
        xy = T.lo + (path[:, ::-1] + 0.5) * T.cell  # (col, row) -> x, y
        ab = FRAME.to_frame(np.c_[xy, np.zeros(len(xy))])[:, :2]
        if len(ab) < 4 or LineString(ab).length < min_len:
            continue
        if not ((np.abs(ab) < 100.5).all(1)).any():
            continue
        rough = np.asarray(fit_curve(ab, tol=0.15, step=1.0))
        line, raised, h, found = snap_line(FRAME, T, rough, search=0.5, min_h=0.04)
        if raised is None or found < 0.35 or h < 0.04:
            continue
        line = np.asarray(fit_curve(np.asarray(line), tol=0.04, step=0.5))
        L = LineString(line)
        if L.length < min_len:
            continue
        typ = "barrier" if h >= 0.09 else "low"
        kerbs.append({"id": f"k{len(kerbs) + 1}", "type": typ, "profile": typ, "raised": raised, "height_m": round(h, 3),
                      "line": np.round(np.asarray(L.coords), 3).tolist(), "length_m": round(L.length, 2),
                      "sections": [{"from_m": 0.0, "to_m": round(L.length, 2), "type": typ, "height_m": round(h, 3),
                                    "lidar_step_m": round(h, 3)}],
                      "material": "granite", "colour": [188, 184, 176], "confidence": round(min(0.9, 0.4 + found / 2), 2),
                      "evidence": f"lidar ground step {h * 100:.0f} cm found at {found:.0%} of the stations (p3d.snap); "
                                  "line from the lidar, checked on the panorama ground view"})
    base = json.loads((LAYERS / "base" / "kerbs.json").read_text())
    out = {"source": lidarkerbs.__doc__, "frame": "a east, b south from E 400800 N 46150 (models/a400700_46050_200x200_ground.py)",
           "profiles": base.get("profiles", {}), "kerbs": kerbs, "inferred": [], "old_photos_only": []}
    (LAYERS / "kerbs.json").write_text(json.dumps(out, indent=1))
    print(f"{len(kerbs)} kerbs, {sum(k['length_m'] for k in kerbs):.0f} m:",
          {t: sum(1 for k in kerbs if k["type"] == t) for t in ("barrier", "low")})


# Corrections to the label-traced surfaces (frame a east, b south), read off the ground view and the photos:
OVERRIDES = [
    # Brolo garden south of the road: tree-covered bed and a paved stone plaza, no asphalt (OSM's asphalt footway runs
    # through it; panoramas of 2024 show stone flags and planting)
    {"poly": [(51, 23), (72, 22.5), (87, 29), (89, 45), (81, 53), (51, 56)], "from": ("asphalt_road",), "to": "stone_slabs",
     "why": "Brolo garden: stone-paved plaza and paths (2024 panoramas), not asphalt"},
    {"poly": [(51.5, 24), (61, 24), (61.5, 56), (51.5, 56)], "from": ("stone_slabs",), "to": "planted_bed",
     "why": "Brolo garden west strip: bed under the trees (2024 panoramas, lidar crowns)"},
    # car park south-east (hospital): no panorama sees it; the orthophoto shows cars on dark asphalt
    {"poly": [(56, 68), (101, 68), (101, 101), (56, 101)], "from": ("stone_slabs",), "to": "asphalt_road",
     "why": "INFERRED: car park south-east, orthophoto only (no panorama): asphalt with parked cars", "inferred": True},
    # Trg Brolo east of the cathedral: asphalt with parking bays, a turn arrow and a zebra (check view T47, 2024)
    {"poly": [(86, -22), (101, -22), (101, 12), (86, 12)], "from": ("stone_slabs",), "to": "asphalt_road",
     "why": "Trg Brolo east: asphalt car park and road (2024 panorama y2QUqe, check view T47)"},
    # the square's south-east corner: stone flags up to the road (check view T44_I1QPLz), the OSM asphalt ways end there
    {"poly": [(8, -20), (22, -20), (22, 14), (8, 14)], "from": ("asphalt_road",), "to": "stone_slabs",
     "why": "Titov trg south-east corner: stone flags up to the road at a 22 (check view T44, 2014 panorama I1QPLz)"},
]
# Parking-bay and centre lines the paint tracer missed (fragmented by cars and seams): traced by hand on the panorama
# ground view at 4 cm/px, about +-0.2 m. Inside these boxes they replace the traced paint.
HAND_BOXES = [(52, 92, -68, -28), (-80, -40, 38, 68)]
HAND_MARKS = [
    # Trg Brolo car park (2024 panoramas S4f2RO and neighbours): west bays, the central block, the yellow lines
    *[{"type": "line", "line": l, "width": 0.12, "colour": "white", "meaning": "parking_bay"} for l in (
        [[54.8, -56.6], [58.4, -56.4]], [[54.8, -54.2], [58.2, -54.0]], [[54.8, -51.2], [57.8, -51.0]],
        [[54.0, -48.5], [57.2, -48.3]], [[53.6, -45.8], [56.8, -45.6]],
        [[64.4, -49.8], [69.6, -47.2], [75.2, -46.6]], [[69.6, -47.2], [69.4, -41.2]], [[70.4, -40.8], [70.4, -36.4]],
        [[69.6, -44.9], [74.4, -44.6]], [[70.8, -43.0], [74.2, -42.8]], [[70.4, -38.2], [74.0, -38.0]],
        [[64.8, -41.8], [69.2, -40.4]])],
    {"type": "dashed", "line": [[75.6, -46.2], [78.0, -45.6], [79.6, -44.4], [80.0, -42.4], [79.8, -40.0], [79.6, -37.6],
                                [79.4, -36.0]], "width": 0.12, "dash": 1.0, "gap": 1.0, "colour": "yellow",
     "meaning": "centre_line"},
    {"type": "dashed", "line": [[69.6, -52.6], [76.0, -51.0], [81.0, -49.4], [86.4, -47.8]], "width": 0.12, "dash": 1.0,
     "gap": 1.0, "colour": "yellow", "meaning": "edge_line"},
    # south-west car park (2014/2024 panoramas vmm2Y1, T2-Kzs): the long bay line and the separators
    *[{"type": "line", "line": l, "width": 0.12, "colour": "white", "meaning": "parking_bay"} for l in (
        [[-62.4, 51.6], [-50.2, 54.6], [-44.8, 56.8]], [[-62.2, 50.2], [-66.8, 58.4]], [[-57.2, 51.8], [-60.0, 59.0]],
        [[-52.4, 52.8], [-54.4, 59.0]], [[-50.4, 55.0], [-51.4, 61.0]], [[-42.4, 56.8], [-46.0, 63.6]])],
]
LOOK = {  # daylight colours (the photos are overcast / wet: lifted towards sunlit stone and asphalt)
    "stone_slabs": {"colour": [136, 134, 129], "use": "footway",
               "texture": "large grey limestone / sandstone flags, irregular courses, light joints (check views T23, T33, "
                          "T34, T43, T44: grey, not the light Istrian white of the bands)",
               "condition": "worn smooth by feet, a few cracked and patched flags"},
    "asphalt_road": {"colour": [112, 111, 108], "use": "carriageway", "texture": "dense medium asphalt",
                     "condition": "patched, worn; parking bays painted"},
    "grass": {"colour": [92, 110, 58], "use": "lawn"},
    "planted_bed": {"colour": [96, 84, 62], "use": "planting"},
    "under_building": {"colour": [150, 150, 150], "use": "under_building"},
}


def finalize():
    """LAYERS/surfaces.json and markings.json from the automatic passes (tools.surfseg with this area's asphalt zones,
    tools.markseg): OVERRIDES applied, the old town's looks set (LOOK), and the paint reduced to what lies on asphalt (on
    the stone flags the light mortar joints read as paint: 1932 shapes, almost all joints)."""
    from shapely.geometry import Polygon, mapping, shape
    from shapely.ops import unary_union

    from models.a400700_46050_200x200_ground import LAYERS

    S = json.loads((LAYERS / "surfaces.json").read_text())
    regs = []
    for r in S["regions"]:
        g = Polygon(r["outline"], r.get("holes") or []).buffer(0)
        regs.append((r, g))
    inferred = ["surfaces where no panorama sees the ground (courtyards, back lanes, the south-east car park): kind from "
                "OSM / the lidar, outline from the building footprints and the orthophoto-filled ground view"]
    for ov in OVERRIDES:
        P = Polygon(ov["poly"])
        new = []
        for r, g in regs:
            if r["type"] in ov["from"] and g.intersects(P):
                inside, outside = g.intersection(P), g.difference(P)
                for part, rr in ((inside, {**r, "type": ov["to"], "evidence": ov["why"]}), (outside, r)):
                    for q in getattr(part, "geoms", [part]):
                        if q.geom_type == "Polygon" and q.area > 0.3:
                            new.append((rr, q))
            else:
                new.append((r, g))
        regs = new
        if ov.get("inferred"):
            inferred.append(ov["why"])
    # the extent covered exactly: surfseg's 5 cm tracing and dropped specks leave gaps; each gap goes to the region it
    # shares the most border with (clipped to the extent)
    from shapely.geometry import box
    E = box(-100, -100, 100, 100)
    regs = [(r, g.intersection(E)) for r, g in regs]
    regs = [(r, g) for r, g in regs if not g.is_empty]
    gaps = E.difference(unary_union([g for _, g in regs]))
    for gp in sorted(getattr(gaps, "geoms", [gaps]), key=lambda p: -p.area):
        if gp.is_empty or gp.area < 1e-6:
            continue
        near = gp.buffer(0.1)
        best = max(range(len(regs)), key=lambda i: regs[i][1].intersection(near).area if regs[i][1].intersects(near) else 0)
        regs[best] = (regs[best][0], unary_union([regs[best][1], gp]).buffer(0))
    flat = []
    import shapely
    for r, g in regs:
        g = shapely.make_valid(shapely.set_precision(g, 0.001))  # valid after rounding to mm
        for q in getattr(g, "geoms", [g]):
            if q.geom_type == "Polygon" and q.area > 0.05:
                flat.append((r, q))
    regs = flat
    out = []
    for i, (r, g) in enumerate(regs):
        look = LOOK.get(r["type"], {})
        out.append({**{k: v for k, v in r.items() if k not in ("outline", "holes", "area_m2")}, **look,
                    "id": f"{r['type']}_{i}", "outline": np.round(np.asarray(g.exterior.coords), 3).tolist(),
                    "holes": [np.round(np.asarray(h.coords), 3).tolist() for h in g.interiors if Polygon(h).area > 0.3],
                    "area_m2": round(g.area, 2)})
    S["regions"] = out
    S["inferred"] = inferred
    S["old_photos_only"] = ["the square's paving pattern and colour (Titov trg is seen only in 2013/2014 panoramas; the 2025 "
                            "lidar confirms the level, flush surface)"]
    S["source"] = (finalize.__doc__ or "") + " Regions: " + str(S.get("source", ""))
    (LAYERS / "surfaces.json").write_text(json.dumps(S, indent=1))
    asph = unary_union([g for r, g in regs if r["type"] == "asphalt_road"]).buffer(-0.15)
    M = json.loads((LAYERS / "markings_auto.json").read_text())
    keep = []
    for m in M["markings"]:
        if "outline" not in m or len(m["outline"]) < 3:
            continue
        g = Polygon(m["outline"]).buffer(0)
        if g.area < 0.08 or g.intersection(asph).area < 0.9 * g.area:
            continue
        # paint is a clean band or bar: long and narrow (lines, bay lines, zebra bars), solid; car glints and puddle
        # reflections are blobs
        import cv2
        (_, _), (w_, h_), _ = cv2.minAreaRect(np.asarray(g.exterior.coords, np.float32))
        w_, l_ = min(w_, h_), max(w_, h_)
        if not (0.06 <= w_ <= 0.65) or l_ < 3.0 * w_ or l_ < 0.8 or g.area < 0.6 * w_ * l_:
            continue
        c = np.asarray(g.centroid.coords[0])
        if any(A0 <= c[0] <= A1 and B0 <= c[1] <= B1 for A0, A1, B0, B1 in HAND_BOXES):
            continue  # replaced by HAND_MARKS
        keep.append({**m, "colour": m.get("colour", "white"), "wear": 0.3,
                     "evidence": m.get("evidence", "") + "; kept: on asphalt (finalize)"})
    for i, m in enumerate(HAND_MARKS):
        keep.append({**m, "id": f"hand_{i + 1}", "wear": 0.3, "confidence": 0.6,
                     "evidence": "traced by hand on the panorama ground view (4 cm/px), +-0.2 m"})
    M2 = {"source": "tools.markseg paint on the ground view, kept only on asphalt (finalize)", "markings": keep,
          "inferred": [], "old_photos_only": []}
    (LAYERS / "markings.json").write_text(json.dumps(M2, indent=1))
    from collections import Counter
    c = Counter()
    for r in out:
        c[r["type"]] += r["area_m2"]
    print({k: round(v) for k, v in c.items()}, f"markings kept {len(keep)} of {len(M['markings'])}")


def manifest():
    """Adds to out/<model>/manifest.json what the brief asks for beyond tools.buildarea's keys: what rests only on
    photos older than 2022 (from_old_photos_only), the photo dates, how the poses were made and the checks that are known
    to be weak."""
    import models.a400700_46050_200x200_ground as M

    f = ROOT / "out" / MODEL / "manifest.json"
    man = json.loads(f.read_text())
    P = json.loads((ROOT / "models" / "data" / "poses" / f"{AREA_DIR.name}.json").read_text())
    from collections import Counter
    man["from_old_photos_only"] = M.OLD_PHOTOS_ONLY
    man["photos"] = {"panoramas": dict(Counter(m["date"][:4] for m in json.loads((AREA_DIR / "panoramas.json").read_text()))),
                     "note": "2024: mostly the edge roads; 2013/2014 (and 2018/2020): the square and the inner streets. "
                             "Geometry from the 2025 lidar; looks from the photos"}
    man["poses"] = {"file": f"models/data/poses/{AREA_DIR.name}.json", "fitted": dict(Counter(v["fit"]["kept"] for v in P.values())),
                    "method": "Google's poses with tilt, roll and grid convergence (seed), fitted to the lidar intensity "
                              "(tools.groundedit --fitposes, 3 rounds, fits beyond its 4-unit limit accepted), bundled, warped",
                    "misalignment_between_panoramas_cm": {"median": 33, "p90": 99}}
    man["lidar_classes"] = "terrain from class 2 only; class 8 (roofs here) treated as building / object, never ground"
    f.write_text(json.dumps(man, indent=1))
    print("manifest updated:", f)


MOVED = {"seedposes": "nothing to do: p3d.area.Area.google_poses seeds with tilt, roll and grid convergence",
         "masktiles": "uv run python -m tools.panoseg areas/a400700_46050_200x200 --mask-tiles",
         "acceptfits": "uv run python -m tools.groundedit a400700_46050_200x200_ground --fitposes --accept-beyond",
         "tool": "uv run python -m tools.<name> a400700_46050_200x200_ground [args] (layer folders from the model file)"}


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd in MOVED:
        raise SystemExit(f"{cmd} moved into the shared tools: {MOVED[cmd]}")
    if cmd == "manifest":
        manifest()
    elif cmd == "finalize":
        finalize()
    elif cmd == "lidarkerbs":
        lidarkerbs()
    elif cmd == "basesurf":
        basesurf()
    elif cmd == "seg":
        seg(int(sys.argv[2]), int(sys.argv[3]))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
