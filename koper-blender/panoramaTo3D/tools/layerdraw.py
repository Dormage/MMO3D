"""Draw the recognition layers (a model's LAYERS, else models/data/layers/*.json) onto any image, given a function from (a, b) to pixels.

Used by tools.comparepage for the "mapped" panels: the layers over the orthophoto (top-down tiles, regions
tinted by type) and projected into each angled photo (outlines only, so occlusion is easy to judge).
Colours: regions by type (legend REGION_COL), kerbs by type (KERB_COL), markings white, furniture as rings
with a short label.
"""
from __future__ import annotations

import json

import numpy as np
from PIL import Image, ImageDraw

from tools.common import ROOT, layer_file

LAYERS = ROOT / "models" / "data" / "layers"
REGION_COL = {
    "asphalt_road": (90, 110, 160), "asphalt_patch": (255, 150, 40), "asphalt_path": (170, 110, 220),
    "grass": (60, 200, 70), "grass_border": (170, 120, 60), "dirt_grass": (170, 120, 60), "dirt": (150, 100, 50),
    "bare_soil": (150, 100, 50), "bushes": (20, 120, 40), "planted_bed": (20, 120, 40), "grass_pavers": (120, 220, 160),
    "concrete": (80, 220, 230), "concrete_pavers": (60, 180, 255), "paving": (60, 180, 255), "setts": (230, 200, 120),
    "kerb": (255, 0, 200), "under_building": (60, 60, 60), "concrete_steps": (80, 220, 230),
    "stone_slabs": (200, 170, 120), "stone_slabs_sawn": (150, 160, 200), "stone_band": (255, 250, 220),
    "sett_paving": (230, 200, 120),
}
KERB_COL = {"barrier": (255, 40, 40), "low": (255, 150, 0), "mountable": (255, 90, 200), "sloped": (255, 200, 0),
            "dropped": (255, 255, 120), "flush": (200, 200, 255), "edging": (255, 255, 0), "divider": (255, 120, 255)}


def load(version="", model=None):
    """The layers to draw: a ground model's own (model: name or module; each layer from its LAYERS, else its base),
    else models/data/layers[/version] (nw-street's shared layers, tools.comparepage)."""
    d = LAYERS / version if version else LAYERS
    out = {}
    for n in ("surfaces", "kerbs", "markings", "furniture"):
        p = layer_file(model, n) if model is not None else d / f"{n}.json"
        out[n] = json.loads(p.read_text()) if p.exists() else {}
    return out


def _dense(pts, step=0.25):
    pts = [np.asarray(p[:2], float) for p in pts]
    out = []
    for s, e in zip(pts[:-1], pts[1:]):
        n = max(2, int(np.linalg.norm(e - s) / step) + 1)
        out += list(np.linspace(s, e, n))
    return out or pts


def _poly(d, P, pts, col, width, fill=None, closed=False, dense=True):
    pts = list(pts) + ([pts[0]] if closed and len(pts) > 2 else [])
    q = _dense(pts) if dense else [np.asarray(p[:2], float) for p in pts]
    uv, ok = P(q)
    if fill is not None and ok.all() and len(uv) > 2:
        d.polygon([tuple(x) for x in uv], fill=fill)
    for i in range(len(uv) - 1):
        if ok[i] and ok[i + 1]:
            d.line([tuple(uv[i]), tuple(uv[i + 1])], fill=col, width=width)


def draw(im: Image.Image, P, layers, top=True, box=None):
    """P: list of [a, b] -> (pixels (n, 2), visible mask). top=True tints regions; box (a0, a1, b0, b1) limits work."""
    im = im.convert("RGBA")
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    def near(pts):
        if box is None:
            return True
        a = np.asarray([p[:2] for p in pts], float)
        return (a[:, 0].max() > box[0] and a[:, 0].min() < box[1] and a[:, 1].max() > box[2] and a[:, 1].min() < box[3])

    for r in layers.get("surfaces", {}).get("regions", []):
        o = r.get("outline")
        if not o or len(o) < 3 or not near(o) or r.get("type") == "under_building":
            continue
        c = REGION_COL.get(r.get("type"), (200, 200, 200))
        _poly(d, P, o, (*c, 230), 2, fill=(*c, 55) if top else None, closed=True, dense=not top)
    for k in layers.get("kerbs", {}).get("kerbs", []):
        if k.get("line") and near(k["line"]):
            _poly(d, P, k["line"], (*KERB_COL.get(k.get("type"), (255, 0, 255)), 255), 4 if top else 3, dense=not top)
    for e in layers.get("kerbs", {}).get("no_kerb_edges", []):
        if e.get("line") and near(e["line"]):
            _poly(d, P, e["line"], (150, 90, 40, 255), 4, dense=not top)
    for m in layers.get("markings", {}).get("markings", []):
        for key in ("outline", "line"):
            v = m.get(key)
            if isinstance(v, list) and len(v) >= 2 and isinstance(v[0], (list, tuple)) and near(v):
                _poly(d, P, v, (255, 255, 255, 240), 2, fill=(255, 255, 255, 120) if top and key == "outline" else None,
                      closed=key == "outline", dense=not top)
    fur = layers.get("furniture", {}).get("items", [])
    byid = {f["id"]: f for f in fur}
    for f in fur:
        if f.get("kind") == "chain" and f.get("from") in byid and f.get("to") in byid:
            _poly(d, P, [byid[f["from"]]["at"], byid[f["to"]]["at"]], (255, 255, 255, 255), 2)
            continue
        at = f.get("at")
        if not at or not near([at]):
            continue
        uv, ok = P([at])
        if not ok[0]:
            continue
        x, y = uv[0]
        flat = f.get("kind") in ("manhole", "service_cover", "grate", "valve")
        col = (0, 255, 255, 255) if flat else (255, 60, 60, 255)
        d.ellipse([x - 7, y - 7, x + 7, y + 7], outline=col, width=3)
        d.text((x + 9, y - 7), f.get("id", f.get("kind", ""))[:22], fill=col, stroke_width=2, stroke_fill=(0, 0, 0, 255))
    return Image.alpha_composite(im, ov).convert("RGB")
