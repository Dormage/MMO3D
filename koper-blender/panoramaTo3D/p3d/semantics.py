"""What every material and ground mesh means, written into the GLBs so an engine needs no name guessing.

Material extras (glTF materials[i].extras), set by the builder that defines the material:

    {"surface": <class>, "role": <role>, "phys": <physical surface>}   (+ the existing {"paint": true} on paint)

- surface: the look class an engine maps to its own material (SURFACES).
- role: base (ground or wall surface), paint (road markings), overlay (grime / colour layers lying on a base),
  decal (small items lying on a base: covers, cracks, patches), object (furniture, plants, building parts).
- phys: the physical surface (footsteps, tyres, impacts): PHYS.

Builders pass sem(...) with their material (kit.Builder.material(..., sem=...), the ground and furniture tables);
FALLBACK below only covers names a builder left without one (the manifest says which: "source": "fallback").

Ground mesh nodes are split by use (USES): node "<material>|<use>", node extras {"use", "use_source",
"region_ids"}; use comes from the surfaces layer's "use" field, else default_use() from the region type
("use_source": "default").
"""
from __future__ import annotations

import re

SURFACES = ("ground_backing", "asphalt", "paving_red", "road_paint", "ironwork", "grime_decal", "kerb_concrete", "kerb_granite", "setts",
            "pavers", "grass_pavers", "concrete", "grass_lawn", "grass_rough", "grass_dirt", "soil", "mulch", "gravel",
            "grass_tuft", "foliage_mass", "leaves", "bark", "lamp_lens", "furniture", "glass", "plaster", "metal", "roof",
            "blind", "door", "decking", "planter", "soffit", "stone_slabs", "stone_slabs_sawn", "stone_band", "sett_mortar",
            "drain_channel", "stone_ashlar", "stone_steps", "stone_wall", "other")
ROLES = ("base", "paint", "overlay", "decal", "object")
PHYS = ("asphalt", "concrete", "stone", "grass", "soil", "gravel", "wood", "metal", "glass", "plastic", "foliage")
USES = ("carriageway", "carriageway_junction", "parking", "cycleway", "footway", "shared_path", "crossing_refuge",
        "forecourt", "service", "island", "verge", "lawn", "planting", "under_building", "drainage", "paving_detail", "steps",
        "structure", "other")


def sem(surface: str, role: str = "base", phys: str | None = None) -> dict:
    """Material semantics, checked against the vocabularies above."""
    if surface not in SURFACES:
        raise ValueError(f"unknown surface class {surface!r} (p3d.semantics.SURFACES)")
    if role not in ROLES:
        raise ValueError(f"unknown role {role!r}")
    if phys is not None and phys not in PHYS:
        raise ValueError(f"unknown phys {phys!r}")
    return {"surface": surface, "role": role, "phys": phys}


# name -> semantics for materials a builder did not describe (first match wins; names as the builders write them)
FALLBACK = [
    (r"^asph_", ("asphalt", "base", "asphalt")),
    (r"^red$", ("paving_red", "base", "gravel")),
    (r"^paint_grime", ("grime_decal", "overlay", "asphalt")),
    (r"^paint_decal_(manhole|cover|valve|grate)", ("ironwork", "decal", "metal")),
    (r"^paint_decal_", ("grime_decal", "decal", "asphalt")),
    (r"^paint_", ("road_paint", "paint", "asphalt")),
    (r"^kerb_granite", ("kerb_granite", "base", "stone")),
    (r"^kerb_", ("kerb_concrete", "base", "concrete")),
    (r"^setts", ("setts", "base", "stone")),
    (r"^stone_slabs_sawn", ("stone_slabs_sawn", "base", "stone")),
    (r"^stone_slabs", ("stone_slabs", "base", "stone")),
    (r"^(stone_band|line_band)", ("stone_band", "base", "stone")),
    (r"^(sett_paving|line_setts)", ("sett_mortar", "base", "stone")),
    (r"^line_(drain|slot)", ("drain_channel", "base", "stone")),
    (r"^struct_(ashlar|granite)", ("stone_ashlar", "object", "stone")),
    (r"^struct_tread", ("stone_steps", "base", "stone")),
    (r"^struct_rubble", ("stone_wall", "object", "stone")),
    (r"^struct_plaster", ("plaster", "object", "concrete")),
    (r"^struct_concrete", ("concrete", "object", "concrete")),
    (r"^pavers$", ("grass_pavers", "base", "concrete")),
    (r"^blocks$", ("pavers", "base", "concrete")),
    (r"^grass_lawn|^turf$", ("grass_lawn", "base", "grass")),
    (r"^grass_rough", ("grass_rough", "base", "grass")),
    (r"^dirtgrass", ("grass_dirt", "base", "soil")),
    (r"^soil", ("soil", "base", "soil")),
    (r"^mulch", ("mulch", "base", "soil")),
    (r"^gravel", ("gravel", "base", "gravel")),
    (r"^veg_tuft", ("grass_tuft", "object", "grass")),
    (r"^veg_bush|^mass_", ("foliage_mass", "object", "foliage")),
    (r"^(leaves_|foliage_)", ("leaves", "object", "foliage")),
    (r"^bark", ("bark", "object", "wood")),
    (r"^furniture_lamp_lens", ("lamp_lens", "object", "glass")),
    (r"^furniture_", ("furniture", "object", "metal")),
    (r"glass", ("glass", "object", "glass")),
    (r"^plaster", ("plaster", "base", "concrete")),
    (r"^(concrete|flat)$", ("concrete", "base", "concrete")),
    (r"^(frame|steel|rail_grey|mesh|screen|metal|dark)", ("metal", "object", "metal")),
    (r"^(roof|membrane|spandrel_roof)", ("roof", "base", "concrete")),
    (r"^(blind|awning)", ("blind", "object", "plastic")),
    (r"^door", ("door", "object", "wood")),
    (r"^streaks$", ("grime_decal", "overlay", "concrete")),
]


def fallback(name: str) -> dict:
    for pat, (s, r, p) in FALLBACK:
        if re.search(pat, name):
            return sem(s, r, p)
    return sem("other", "base", None)


# --- ground use ----------------------------------------------------------------------------------------------
USE_BY_TYPE = {
    "asphalt_road": "carriageway", "asphalt_patch": "carriageway", "asphalt_path": "footway", "concrete": "footway",
    "concrete_pavers": "footway", "concrete_steps": "footway", "paving": "footway", "setts": "carriageway",
    "grass_pavers": "service", "grass": "lawn", "grass_border": "verge", "dirt_grass": "verge", "bare_soil": "verge",
    "dirt": "other", "bushes": "planting", "under_building": "under_building", "kerb": "other", "planted_bed": "planting",
    "stone_slabs": "footway", "stone_slabs_sawn": "footway", "stone_band": "footway", "sett_paving": "footway",
}
# words in a region id that say more than its type (still a default: "use_source": "default")
USE_BY_ID = [(r"cycle", "cycleway"), (r"park", "parking"), (r"junction", "carriageway_junction"),
             (r"median|island|splitter|refuge", "island"), (r"entrance|forecourt|plaza", "forecourt"),
             (r"verge", "verge")]


def default_use(region: dict) -> str:
    t, rid = region.get("type", ""), str(region.get("id", ""))
    use = USE_BY_TYPE.get(t, "other")
    if t in ("asphalt_road", "asphalt_patch", "asphalt_path", "concrete", "concrete_pavers", "paving", "grass_pavers"):
        for pat, u in USE_BY_ID:
            if re.search(pat, rid):
                return u
    return use


def region_use(region: dict) -> tuple[str, str]:
    """(use, source) of a surfaces.json region: the layer's own "use" when present, else the default."""
    u = region.get("use")
    if u:
        return str(u), "layer"
    return default_use(region), "default"
