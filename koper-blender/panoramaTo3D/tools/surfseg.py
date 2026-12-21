"""The surfaces layer from what the panoramas say the ground is, matching the kerbs layer (tools.kerbseg).

    uv run python -m tools.surfseg <model>

Where the ground is seen from near a camera (tools.kerbseg's trusted labels: road / pavement / green), the label
decides WHERE each surface is; the old surfaces layer only says WHICH kind of road, pavement or green it is (asphalt
road or patch, setts, pavers, red paving, grass, grass pavers, bushes ...): the old type at that spot if it fits the
label, else the type that fits most of that labelled patch, else a default. Where no camera is near (far, behind
things, the orthophoto fill), the old layer stays. Building footprints stay. The result is traced to polygons (with
holes) on a 5 cm grid, specks under 0.3 m2 merged into their neighbours.

Layer folders from the model file (tools.common.layer_dirs): the old kinds from its base surfaces layer, the result
into its own LAYERS/surfaces.json (nw-street: nw_street_ground_d, layers_d); review images (old | new, coloured by
type) in out/surfseg/<area>/. A model may set SURFSEG_DEFAULT = {"road": type, "side": type, "green": type}: the kind
a labelled patch gets where the old layer has none that fits (old town: stone_slabs for road and side), and that type
then fits the label too.
"""
from __future__ import annotations

import argparse
import importlib
import json

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from shapely.geometry import Polygon

from p3d.area import Area
from p3d.variant_c.vocab import PRIORITY
from tools.common import ROOT, layer_dirs
from tools.kerbseg import CLASS, GREEN, LABEL_REACH, PX, ROAD, SIDE, clean, colour_fix
G5 = 0.05  # m, the grid the regions are traced on
FITS = {
    ROAD: ["asphalt_road", "asphalt_patch", "setts", "asphalt_path", "sett_paving", "stone_slabs", "stone_slabs_sawn"],
    SIDE: ["asphalt_path", "concrete", "concrete_pavers", "paving", "setts", "concrete_steps", "grass_pavers", "stone_slabs",
           "stone_slabs_sawn", "stone_band", "sett_paving"],
    GREEN: ["grass", "grass_border", "dirt_grass", "bushes", "dirt", "bare_soil", "grass_pavers", "planted_bed"],
}
DEFAULT = {ROAD: "asphalt_road", SIDE: "concrete", GREEN: "grass"}
# (PRIORITY: p3d/variant_c/vocab.py, the generator's order)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model", help="ground model (models/<model>.py); its LAYERS/surfaces.json is written")
    a = ap.parse_args(argv)
    mod = importlib.import_module(f"models.{a.model}")
    OUT_LAYERS, LAYERS = layer_dirs(mod, write=True)  # own (written), base (the previous layer: which kind of surface)
    for key, c in (("road", ROAD), ("side", SIDE), ("green", GREEN)):
        t = getattr(mod, "SURFSEG_DEFAULT", {}).get(key)
        if t:
            DEFAULT[c] = t
            FITS[c] = list(dict.fromkeys(FITS[c] + [t]))
    area = Area(ROOT / mod.AREA)
    F = mod.FRAME
    A0, A1, B0, B1 = mod.EXTENT
    a0, b0 = A0 - 5, B0 - 5
    gv = ROOT / "out" / "groundview" / area.dir.name / "edit"
    lab = np.asarray(Image.open(gv / "labels.png"))
    # trusted labels, cleaned exactly as for the kerbs
    from scipy.spatial import cKDTree
    seen = lab != 255
    cams = F.to_frame(np.asarray([p.centre for p in area.panos.values()]))[:, :2]
    gy, gx = np.mgrid[0:lab.shape[0]:4, 0:lab.shape[1]:4]
    dist, _ = cKDTree(cams).query(np.c_[a0 + (gx.ravel() + 0.5) * PX, b0 + (gy.ravel() + 0.5) * PX])
    seen &= cv2.resize((dist.reshape(gx.shape) < LABEL_REACH).astype(np.uint8), (lab.shape[1], lab.shape[0]),
                       interpolation=cv2.INTER_NEAREST) > 0
    raw = np.zeros(lab.shape, np.uint8)
    for k, v in CLASS.items():
        raw[lab == k] = v
    rgb = np.asarray(Image.open(gv / "groundview.jpg").convert("RGB"))
    cls = clean(colour_fix(raw, rgb), seen)
    # to the 5 cm grid, over the model extent
    s = int(round(G5 / PX))
    cls = cls[::s, ::s]
    H, W = cls.shape
    toab = lambda c, r: (a0 + (c + 0.5) * G5, b0 + (r + 0.5) * G5)
    S = json.loads((LAYERS / "surfaces.json").read_text())
    types = sorted({r["type"] for r in S["regions"]} | {t for v in FITS.values() for t in v})
    tid = {t: i + 1 for i, t in enumerate(types)}
    old_t = np.zeros((H, W), np.int16)
    old_r = np.full((H, W), -1, np.int32)
    order = sorted(range(len(S["regions"])), key=lambda i: -(PRIORITY.index(S["regions"][i]["type"])
                                                            if S["regions"][i]["type"] in PRIORITY else len(PRIORITY)))
    pix = lambda pts: np.round((np.asarray(pts, float) - [a0, b0]) / G5 * 4).astype(np.int32)  # 1/4 px precision
    for i in order:  # lowest priority first, so the higher ones win where they overlap (as the generator does)
        r = S["regions"][i]
        if r["type"] == "kerb" or len(r["outline"]) < 3:
            continue
        m = np.zeros((H, W), np.uint8)
        cv2.fillPoly(m, [pix(r["outline"])], 1, shift=2)
        for h in r.get("holes") or []:
            cv2.fillPoly(m, [pix(h)], 0, shift=2)
        old_t[m > 0] = tid[r["type"]]
        old_r[m > 0] = i
    new_t = old_t.copy()
    new_r = old_r.copy()
    building = old_t == tid.get("under_building", -99)
    for c in (ROAD, SIDE, GREEN):
        fits = [tid[t] for t in FITS[c]]
        mc = (cls == c) & ~building
        lab_c, n = ndi.label(mc)
        for j, sl in enumerate(ndi.find_objects(lab_c), 1):
            if sl is None:
                continue
            comp = lab_c[sl] == j
            ot = old_t[sl][comp]
            ok = np.isin(ot, fits)
            if ok.any():
                vals, cnt = np.unique(ot[ok], return_counts=True)
                major = vals[cnt.argmax()]
                rr = old_r[sl][comp]
                major_r = np.bincount(rr[(ot == major) & (rr >= 0)]).argmax() if ((ot == major) & (rr >= 0)).any() else -1
            else:
                major, major_r = tid[DEFAULT[c]], -1
            sub_t = new_t[sl]
            sub_r = new_r[sl]
            keep = comp & np.isin(old_t[sl], fits)  # the old kind where it fits the label
            change = comp & ~keep
            sub_t[change] = major
            sub_r[change] = major_r
    # regions: connected areas of one type (and one old region for colour / use), traced with holes
    out_regions = []
    key = new_t.astype(np.int64) * 100000 + (new_r + 1)
    # specks: areas under 0.3 m2 take their neighbours' key
    keys = np.unique(key[new_t > 0])
    labmap = np.zeros(key.shape, np.int32)
    nid = 0
    info = {}
    for kk in keys:
        mk = key == kk
        l2, n2 = ndi.label(mk)
        for j in range(1, n2 + 1):
            nid += 1
            labmap[l2 == j] = nid
            info[nid] = kk
    sizes = ndi.sum(np.ones_like(labmap), labmap, range(nid + 1)) * G5 * G5
    small = np.isin(labmap, np.nonzero(sizes < 0.3)[0]) & (labmap > 0)
    if small.any():
        d, (iy, ix) = ndi.distance_transform_edt(small | (labmap == 0), return_indices=True)
        labmap[small] = labmap[iy[small], ix[small]]
    ys = []
    for j in np.unique(labmap[labmap > 0]):
        kk = info[j]
        t = types[kk // 100000 - 1]
        ri = kk % 100000 - 1
        m = (labmap == j).astype(np.uint8)
        cs, hier = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        if hier is None:
            continue
        for ci, c in enumerate(cs):
            if hier[0][ci][3] != -1 or len(c) < 3:
                continue
            outer = [toab(x, y) for x, y in c[:, 0, :]]
            holes = [[toab(x, y) for x, y in cs[h][:, 0, :]] for h in range(len(cs)) if hier[0][h][3] == ci and len(cs[h]) >= 3]
            P = Polygon(outer, holes).buffer(0).simplify(0.04)
            if P.is_empty or P.area < 0.3:
                continue
            for poly in getattr(P, "geoms", [P]):
                if poly.area < 0.3:
                    continue
                src = S["regions"][ri] if ri >= 0 else {}
                out_regions.append({
                    "id": f"{t}_{len(out_regions)}", "type": t,
                    "outline": np.round(np.asarray(poly.exterior.coords), 3).tolist(),
                    "holes": [np.round(np.asarray(h.coords), 3).tolist() for h in poly.interiors if Polygon(h).area > 0.3],
                    "colour": src.get("colour", [150, 150, 150]), "variation": src.get("variation", "-"),
                    "texture": src.get("texture", "-"), "condition": src.get("condition", ""),
                    "use": src.get("use") if src.get("type") == t else None,
                    "area_m2": round(poly.area, 2), "confidence": 0.7 if ri >= 0 else 0.5,
                    "evidence": ("where: the segmented panoramas (tools.surfseg); kind: the old surfaces layer"
                                 + (f" ({src.get('id')})" if src else ", default")),
                })
    S["regions"] = out_regions
    S["source"] = ("regions traced from the panorama labels (tools.surfseg) where a camera is near, the previous layer's "
                   "kinds of surface kept; elsewhere the previous layer (in git history)")
    OUT_LAYERS.mkdir(parents=True, exist_ok=True)
    (OUT_LAYERS / "surfaces.json").write_text(json.dumps(S, indent=1, ensure_ascii=False))
    # review image
    out = ROOT / "out" / "surfseg" / area.dir.name
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    pal = rng.integers(40, 255, (len(types) + 2, 3)).astype(np.uint8)
    pal[0] = 0
    named = {"grass": (60, 190, 70), "asphalt_road": (90, 90, 95), "asphalt_path": (150, 110, 90), "concrete": (200, 200, 200),
             "asphalt_patch": (60, 60, 70), "setts": (180, 160, 140), "under_building": (40, 40, 40)}
    for t, col in named.items():
        if t in tid:
            pal[tid[t]] = col
    Image.fromarray(np.concatenate([pal[old_t], np.zeros((H, 8, 3), np.uint8), pal[new_t]], 1)).save(out / "old_new.png")
    print(f"{len(out_regions)} regions ({len(S['regions'])}); {OUT_LAYERS / 'surfaces.json'}; review {out / 'old_new.png'}")


if __name__ == "__main__":
    main()
