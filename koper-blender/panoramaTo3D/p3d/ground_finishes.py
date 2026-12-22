"""Ground finish keys shared by buildarea and Studio's exporter for older surveys.

This module deliberately only needs the standard library. The physical surface
(footsteps), node use (parking, sidewalk, etc.) and render finish are independent.
"""

import re

# Slot -> finish key suffix, component. Keep paint, joints and inlays independent.
SLOTS = {
    "flag_lime": ("stone.flag_lime", "paving"),
    "stone_slabs": ("stone.slabs", "paving"),
    "stone_slabs_sawn": ("stone.sawn", "paving"),
    "stone_band": ("stone.band", "inlay"),
    "line_band": ("stone.band", "inlay"),
    "setts": ("stone.setts", "paving"),
    "sett_paving": ("stone.setts_mortar", "paving"),
    "line_setts": ("stone.setts_strip", "inlay"),
    "line_setts1": ("stone.setts_single", "inlay"),
    "worn_footway": ("footway.worn", "footway"),
    "patch_seal": ("asphalt.seal", "repair"),
    "kerb_concrete": ("kerb.concrete", "kerb"),
    "kerb_granite": ("kerb.granite", "kerb"),
    "line_drain": ("drain.channel", "drain"),
    "line_slot": ("drain.slot", "drain"),
    "paint_grime": ("weather.grime", "overlay"),
    "concrete": ("concrete", "paving"),
    "blocks": ("blocks", "paving"),
    "pavers": ("grass_pavers", "paving"),
    "red": ("granules.red", "paving"),
    "grass_lawn": ("grass.lawn", "planting"),
    "grass_rough": ("grass.rough", "planting"),
    "dirtgrass": ("grass.dirt", "planting"),
    "soil": ("soil", "planting"),
    "mulch": ("mulch", "planting"),
    "gravel": ("gravel", "aggregate"),
    "flat": ("backing", "backing"),
    "ground_backing": ("backing", "backing"),
    **{
        f"asph_{k}": (f"asphalt.{k}", "paving")
        for k in ("fine", "medium", "coarse", "vcoarse")
    },
    **{
        f"struct_{k}": (f"structure.{k}", "structure")
        for k in ("ashlar", "tread", "plaster", "rubble", "concrete", "granite")
    },
}

# Relative deposits and polish. Studio's viewer also reads these from the tags.
# Dec 2026: the worn grey slabs stay matte (little polish); honed variants: tag() above.
WEAR = {
    "stone_slabs": (1, 0.3),
    "stone_slabs_sawn": (1, 0.5),
    "stone_band": (0.8, 1),
    "line_band": (0.8, 1),
    "sett_paving": (1.1, 0.6),
    "setts": (1.1, 0.6),
    "line_setts": (0.85, 0.5),
    "line_setts1": (0.85, 0.5),
    "worn_footway": (0.85, 0.25),
    "concrete": (0.8, 0.35),
    "blocks": (0.9, 0.5),
    "red": (0.65, 0.15),
    "kerb_concrete": (0.7, 0.35),
    "kerb_granite": (0.7, 0.55),
}


def classify(base):
    if base in SLOTS:
        return SLOTS[base]
    if re.fullmatch(r"paint_decal_[a-z0-9_]+", base):
        shape = base.removeprefix("paint_decal_")
        if shape in (
            "manhole_round",
            "cover_rect",
            "cover_square",
            "cover_square_ring",
            "grate",
            "valve",
        ):
            return "iron." + shape, "ironwork"
        return "decal." + shape, "overlay"
    if re.fullmatch(r"paint_[a-z0-9_]+", base):
        return "paint." + base[6:], "marking"
    if re.fullmatch(r"furniture_[a-z0-9_]+", base):
        return "furniture." + re.sub(r"_[0-9a-f]{6}$", "", base[10:]), "furniture"
    if base in ("veg_tuft", "veg_bush"):
        return "vegetation." + base[4:], "planting"
    return None, base


def tag(doc, model, *, specs=None, heights=None, overrides=None, semantics=None):
    """Enrich glTF extras in place, retaining explicit recipe choices on re-export."""
    table = {}
    for i, material in enumerate(doc.get("materials", [])):
        name = material.setdefault("name", f"material_{i}")
        base, _, variant = name.partition("__")
        suffix, component = classify(base)
        extra = material.setdefault("extras", {})
        sem = (semantics or {}).get(name, {})
        if "source" in sem:
            extra.setdefault("source", sem["source"])
        tag = {
            "key": f"ground.{suffix}" if suffix else "unknown",
            "component": component,
            "finish": suffix.split(".")[-1] if suffix else "unspecified",
            "condition": "worn"
            if base.endswith("_worn") or base == "worn_footway"
            else "unspecified",
            "evidence": "inferred" if suffix else "unknown",
            "uv": "unknown",
            "tile_m": [None, None],
        }
        if variant:
            tag["variant"] = variant
        if base in WEAR:
            deposits, polish = WEAR[base]
            tag["wear"] = {"deposits": deposits, "polish": polish}
        spec = (specs or {}).get(name) or {}
        if spec.get("finish") == "honed":
            # pale honed limestone: smoother and shinier, takes little dirt (p3d.variant_c.genc.HONED)
            tag["finish"] = "honed"
            tag["wear"] = {"deposits": 0.6, "polish": 1}
        if spec.get("relief") == "geometry":
            tag["relief"] = "geometry"  # slabs built proud of their joints: no further displacement
        tag.update(extra.get("koper", {}))
        fields = (overrides or {}).get(name, {})
        unknown = set(fields) - {
            "key",
            "component",
            "finish",
            "condition",
            "evidence",
            "variant",
        }
        if unknown or any(not isinstance(v, str) or not v for v in fields.values()):
            raise ValueError(f"{name}: invalid ground finish fields {fields}")
        tag.update(fields)
        if not re.fullmatch(r"[a-z0-9_]+(?:\.[a-z0-9_]+)*", tag["key"]):
            raise ValueError(f"{name}: invalid ground material key")
        if tag["evidence"] not in ("observed", "inferred", "unknown"):
            raise ValueError(f"{name}: invalid ground material evidence")
        tag["slot"] = name
        spec = (specs or {}).get(name)
        if spec:
            tag["uv"] = spec.get("uv", "tile")
            if tag["uv"] == "tile" and "tile" in spec:
                tag["tile_m"] = list(map(float, spec["tile"]))
            elif tag["uv"] == "fit" and base in WEAR and "tile" in spec:
                tag["nominal_tile_m"] = list(map(float, spec["tile"]))
            if "rgb" in spec:
                tag["tint_srgb"] = list(map(int, spec["rgb"]))
        if name in (heights or {}):
            tag["relief_m"] = heights[name]["relief_m"]
        extra["koper"] = tag
        table[name] = extra
    doc["asset"].setdefault("extras", {})["koper"] = {
        "schema": 1,
        "id": str(model),
        "kind": "ground",
        "lod": 2,
        "keys": sorted({row["koper"]["key"] for row in table.values()}),
    }
    return table
