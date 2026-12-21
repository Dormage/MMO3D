"""The ground generator's vocabulary: which surface and line types a ground layer may use, in which order surfaces
win where outlines overlap, and the old-town stone kinds' parameters. One source for p3d.variant_c.genc (builds
them), tools.layercheck (fails on anything else), tools.surfseg and tools.layerdraw. Light: no geometry imports.

Surfaces layer (surfaces.json):
    regions[]  {"id", "type" (SURFACE_TYPES), "outline", "holes", "colour" (daylight sRGB), "texture", "condition",
                "use", optional "ground_material" (a key of genc.MATS: overrides the type's material),
                optional "course_deg" (stone kinds: direction the courses run, degrees from the frame's a axis towards
                b; default the layer's top-level "course_deg", else the long side of the region's minimum rectangle),
                optional "course_origin" [a, b] (where a course joint and a cross joint meet; default 0, 0: regions of
                one square with one direction continue each other's joints)}
    weathering[] (optional, Studio web viewer) {"kind": "stain", "soil_wash", "polish" or "clean",
                "outline": polygon in a,b metres, optional "holes", "evidence": source views and observation}.
                These masks adjust the assembled paving finish without changing the coverage geometry.
    lines[]    {"id", "type" (LINE_TYPES), "line" [[a, b], ...] (centre line, fitted: p3d.curvefit), optional
                "width_m" (default the type's), "colour", "evidence", "confidence"}: flush linear stone features the
                generator cuts out of the regions under them and lays with their texture along the line (a sett
                line in asphalt, a light band across slab paving, a drainage channel). Earlier LINE_TYPES win where
                lines cross.
"""
from __future__ import annotations

# surface type -> what it is (genc.mat_key maps each to its material)
SURFACE_TYPES = {
    "asphalt_road": "carriageway asphalt; aggregate class from 'roughness' / 'texture' words (fine/medium/coarse/vcoarse)",
    "asphalt_patch": "a resurfaced patch of road asphalt (own colour and aggregate, sealed joints along its cut edges)",
    "asphalt_path": "fine footway / cycle-path asphalt. For mottled, worn fine aggregate use ground_material 'worn_footway'",
    "concrete": "broom-finished concrete slabs with saw cuts",
    "concrete_steps": "concrete steps (built flat, concrete look)",
    "kerb": "kerb top in the surfaces layer (built from the kerbs layer; only 'separator*' ids are kept)",
    "concrete_pavers": "interlocking concrete blocks 20 x 10 cm, stretcher bond",
    "paving": "RED crushed-brick granules (a sports / park path surface) - NOT stone flags: use stone_slabs",
    "setts": "granite setts ~14 cm, dark joints (roundabout apron: rows follow the circle)",
    "grass_pavers": "concrete grass-paver lattice",
    "grass": "lawn (green colour) or rough grass",
    "grass_border": "ragged grass / dirt border",
    "dirt_grass": "compacted soil with sparse grass",
    "dirt": "loose gravel / dirt",
    "bare_soil": "bare soil",
    "planted_bed": "planted bed: soil under shrubs, trees or flowers (no shrub volumes: bushes builds those)",
    "bushes": "clipped shrubs as volumes over mulch",
    "under_building": "never seen ground under a building footprint (flat colour)",
    # --- old town (Koper, measured on Titov trg / Verdijeva ulica: see OLDTOWN below)
    "stone_slabs": "large worn limestone / sandstone slabs in courses, varied grey-beige, mixed dark and mortar joints, "
                   "cracks (Titov trg)",
    "stone_slabs_sawn": "newer sawn grey slabs in regular courses, thin light joints, little wear (Verdijeva ulica)",
    "stone_band": "light Istrian limestone in long pieces (a wide band or border as a region; narrow bands: lines)",
    "sett_paving": "granite cubes ~10 cm in light mortar, staggered rows along course_deg",
}
# flush linear features (surfaces layer "lines"): type -> material key, default width (m), default daylight colour
LINE_TYPES = {
    "drain_channel": {"mat": "line_drain", "width": 0.45, "colour": (143, 142, 138),
                      "what": "dished limestone gutter units ~1 m long, every third with a group of transverse slots (T33)"},
    "slot_drain": {"mat": "line_slot", "width": 0.10, "colour": (72, 70, 67),
                   "what": "narrow dark slot / grooved channel between slabs (T44)"},
    "sett_line": {"mat": "line_setts", "width": 0.28, "colour": (150, 148, 142),  # round 5: setts + white mortar
                  # ~1.35x the asphalt in the WPoTfQ close up (was 117: rendered darker than the asphalt)
                  "what": "two rows of granite cubes ~10 cm in white mortar, flush in asphalt or slabs (T47)"},
    "sett_line_single": {"mat": "line_setts1", "width": 0.16, "colour": (150, 148, 142),
                         "what": "one row of granite cubes ~10 cm in white mortar (a single-row edging line)"},
    "stone_band": {"mat": "line_band", "width": 0.24, "colour": (140, 138, 132),
                   "what": "light Istrian limestone strip across slab paving, pieces 0.8-1.6 m (T43)"},
    "patch_seal": {"mat": "patch_seal", "width": 0.06, "colour": (82, 80, 78),
                   "what": "flush dark seal along a visible repair edge on a footway"},
}
# Raised structures (structures layer, structures.json "items"): built as clean solids (p3d/variant_c/structures.py),
# never draped. Their footprints are cut out of the surfaces and out of the terrain (p3d.area.Terrain cuts: the lidar
# points on their tops and edges are not ground; the ground under and round them is filled from the low ground
# around), so the regions round them lie on the street level. Heights are above that low ground, measured on the
# lidar (class 2 tops against the ground 1-2 m out); positions from the ground view / photos like every layer.
#   common: "id", "kind", "material" (STRUCTURE_MATERIALS), optional "colour" (daylight sRGB), "evidence", "confidence",
#           optional "inferred" (no panorama sees it: lidar / ortho only), optional "built_by" (another model builds it,
#           e.g. a building model's own steps: the ground only cuts the terrain there, flat under it, builds no solid)
STRUCTURE_KINDS = {
    "steps": "a flight of steps: 'outline' (plan of the whole flight, bottom nosing to top edge), 'up_deg' (direction "
             "of ascent, frame degrees from a towards b), 'risers' (count) and 'riser_m' (height each; or 'rise_m' "
             "total), optional 'nosing_m' (rounded front edge of each tread, default 0.03); the top tread is the last "
             "strip (a landing in front of a door is part of the outline)",
    "wall": "a free-standing low wall: 'line' (centre line), 'height_m', 'thickness_m', optional 'cap' (material of "
            "a coping 4-6 cm thick, e.g. limestone)",
    "retaining_wall": "a wall holding raised ground on one side: 'line', 'height_m' (above the LOW side), "
                      "'thickness_m', 'raised' ('left' / 'right' of the line's direction in the frame: that side's "
                      "ground stays as the lidar has it), optional 'cap'",
    "plinth": "a raised solid block / ledge / terrace: 'outline', 'height_m' (flat top above the low ground), "
              "'material' (its faces), 'top' ('cap': built with 'top_material' (default the material); 'surfaces': "
              "the surfaces layer's regions inside the outline are laid on the top, e.g. a paved terrace)",
    "raised_bed": "a planter with a retaining wall round it: 'outline' (outside of the wall), 'height_m' (wall top "
                  "above the low ground), 'wall_m' (wall thickness, default 0.3), 'fill_drop_m' (soil below the wall "
                  "top, default 0.08), optional 'cap'; the surfaces layer's regions inside (planted_bed, grass) are "
                  "laid at the fill level",
}
# material -> texture generator key in genc.MATS (struct_*), default daylight colour, what it is
STRUCTURE_MATERIALS = {
    "limestone": {"mat": "struct_ashlar", "colour": (176, 172, 162), "what": "dressed light limestone blocks in courses "
                  "(plinths, step risers, copings)"},
    "limestone_tread": {"mat": "struct_tread", "colour": (170, 167, 158), "what": "worn limestone treads in pieces "
                        "0.8-1.4 m (step tops)"},
    "rubble_stone": {"mat": "struct_rubble", "colour": (128, 120, 108), "what": "irregular rubble stone laid in mortar "
                     "(old retaining and garden walls, T02)"},
    "plaster": {"mat": "struct_plaster", "colour": (198, 194, 184), "what": "rendered / plastered wall, stained at "
                "the foot"},
    "concrete": {"mat": "struct_concrete", "colour": (168, 166, 160), "what": "cast concrete (newer planters, steps)"},
    "granite": {"mat": "struct_granite", "colour": (172, 172, 168), "what": "grey granite blocks"},
}
STRUCTURE_DEFAULTS = {"wall_m": 0.3, "fill_drop_m": 0.08, "nosing_m": 0.03, "cap_m": 0.05, "cut_margin_m": 0.35}

# earlier types win where outlines overlap (only smoothing slivers: the layer tiles the extent)
PRIORITY = ["setts", "sett_paving", "stone_band", "concrete_steps", "concrete", "stone_slabs_sawn", "stone_slabs", "paving",
            "concrete_pavers", "kerb", "asphalt_patch", "bushes", "grass_pavers", "bare_soil", "planted_bed", "grass_border",
            "grass", "dirt_grass", "dirt", "asphalt_path", "under_building", "asphalt_road"]
GRASSY = ("grass", "grass_border", "dirt_grass", "grass_pavers", "bare_soil")
HARD = ("asphalt_road", "asphalt_patch", "asphalt_path", "concrete", "concrete_pavers", "paving", "setts", "concrete_steps",
        "stone_slabs", "stone_slabs_sawn", "stone_band", "sett_paving")
STONE = ("stone_slabs", "stone_slabs_sawn", "stone_band", "sett_paving", "setts")
FOOTWAY_TYPES = ("asphalt_path", "concrete", "concrete_pavers", "paving", "concrete_steps", "stone_slabs", "stone_slabs_sawn",
                 "stone_band", "sett_paving")

# Old-town stone, measured (Nov 2026) on the Titov trg area job: the panorama ground view
# (out/groundview/a400700_46050_200x200/edit/groundview.jpg, 2.5 cm/px; scripts: joint profiles across and along the
# courses in three 10 x 10 m windows of the square, a 2..12 b 4..14, a -8..2 b 0..10, a 0..10 b -14..-4) and the check
# photos (out/a400700_46050_200x200_ground/checks T43_Wv5FHf, T44_I1QPLz, T33_neKEHh, T47_WPoTfQ).
#
# Colours (round 2): daylight colours RELATIVE TO ASPHALT, not raw ground-view / photo values. The ground view mixes
# panoramas of different days and exposures (it puts the T47 asphalt at 141 and other asphalt at 90-110), and the
# layers' asphalt (112) is itself scaled to 96 (genc.ASPH_SCALE), so a raw stone value comes out far too pale next
# to it (round 1: 136 rendered 1.7x the asphalt). Measured as ratios inside one sunlit photo: T23_u_Po8Q slabs
# (130, 132, 130) against the asphalt beyond them (100, 99, 98) = 1.30x; T47 setts 1.11x and mortar 1.38x its asphalt.
# genc's vertex colours carry these ratios times the asphalt's daylight colour; the check render (AgX, medium high
# contrast) and the photos' own tone curves both stretch the ratios, so they were set so the RENDERED ratio matches the
# photo's (tools.checkviews T43/T44/T47/T23 renders against their photos).
# Wear (generator rule, Nov 2026 round 5; every stone kind, new ones too): stone is never razor-sharp. Old-town slabs,
# setts, bands and channel units are worn: corners rounded (`corner_mm`, measured on close-ups: T34_5NYQOP slab corners
# ~2-3 cm, T47 setts ~1 cm, T33 channel unit joints ~1.5 cm), edges eaten back unevenly along their length (`edge_mm`: no
# straight crisp border, joints of uneven width), small chips (`spalls` per metre of edge), pits, polish, stains, and
# each stone a little off level (`tilt`: in the height / normal map, neighbouring slabs catch the light differently).
# Only newly sawn stone (stone_slabs_sawn, cement repairs) keeps crisper edges, still rounded a few mm. Solids follow
# the same rule in geometry (p3d/variant_c/structures.py: rounded step nosings, wall copings and plinth arrises).
# Textures: p3d.variant_c.tex._worn / _tilt; check close-ups against photo crops (out/<model>/stone_look/).
#
# Round 5 (Nov 2026, close-ups out/a400700_46050_200x200_ground/stone_look/: photo crop | model at 3-12 m from
# 5NYQOP, suZrCd, xsbFxC, WPoTfQ, neKEHh): the square's slabs read in the photos as one fairly even mid grey (tone sd
# of a slab area 8-13 grey levels against the model's 13-19), a little cool (R - B -5..+7), with thin joints that are
# mostly a light worn arris / mortar line with a dark hairline core, occasional cracks; the model had dark and beige
# slabs, broad dark blotches (genc TONE) and stains, black 12 mm joints and many split pieces.
OLDTOWN = {
    "stone_slabs": {
        # GV joint profiles (round 2: windows a 2..12 b 4..14, a -8..2 b 0..10, a 0..10 b -14..-4, a -10..0 b -10..0,
        # a 2..12 b -4..4, a -10..0 b 10..18, the joints' tilt fitted per window): course widths n=194 p5 0.28, p10 0.32,
        # p25 0.43, median 0.58, p75 0.75, p90 0.98, p95 1.10; lengths along n=804 p10 0.32, median 0.58, p90 1.0 (cuts and
        # cracks counted as joints: the slabs themselves run longer). Round 5 GV a -9..3 b 5..12 at full resolution:
        # courses 0.45-0.55 m, slabs 0.5-1.0 m along; T34 / T43 close-ups: whole slabs 0.6-1.4 m, few split.
        "course_m": (0.32, 0.55, 1.0),  # min, median, max
        "length_m": (0.45, 0.95, 1.7),
        "spread": 0.35,
        "wobble_mm": 8,  # corners off the course lines (hand laid; GV: course joints wander +-1-2 cm, not parallel)
        "joint_mm": 9,  # round 5: 5-10 mm in T34 close up plus the light worn arris (was 12 all dark: black bands at 10 m;
        # 7 read too faint in the close-ups)
        "joint_dark": 0.5,  # x slab tone: the dark core of open joints (T34: dark hairlines, not black bands)
        "joint_light": 1.14,  # x slab tone: mortar / dust-filled joints and worn arrises (GV 150-168, T34 white edges)
        "light_joints": 0.4,  # share of joint length that is light (T34 / T43: most joints read light at 5-10 m)
        "tone_sd": 0.035,  # per-slab tone (round 5: 0.07 rendered twice the photos' spread)
        "warm": 0.08, "cool": 0.2,  # beige / iron-stained and blue-grey slabs (T44: both, mostly grey)
        "dark": 0.02,  # weathered darker slabs (T44 xsbFxC: a few)
        "split": 0.05,  # laid as two pieces (round 5: 0.15 read as too many small pieces)
        "crack": 0.3,  # share of slabs with a crack (T34: hairline cracks in many slabs)
        "wear": 0.8,  # rounded, chipped arrises, polished tops, pits
        "patch": 0.01,  # cement-repaired slabs (light, T44), and twice as many repaired corners
        "stains": 0.2,  # dark round stains 0.15-0.5 m per m2 (T34: gum and oil spots, small)
        "stain_dark": 0.3,
        "corner_mm": 25, "edge_mm": 5, "spalls": 1.5, "tilt": 0.15,  # wear (see "Wear" above; T34 close up)
        "colour": (96, 93, 88),  # daylight, relative to asphalt (round 2 calibration: ~1.3x the rendered asphalt);
        # round 5: a little cooler and darker (close-ups rendered R - B +6 and ~10 % light against the photos at
        # (104, 98, 90); (98, 97, 91) then rendered neutral-cyan and still ~10 % light)
    },
    "stone_slabs_sawn": {
        "course_m": (0.40, 0.45, 0.50),  # GV a -4.5..-0.5 b -31..-27: 0.40-0.48 across
        "length_m": (0.55, 0.75, 0.95),  # 0.58-0.92 along
        "spread": 0.2, "wobble_mm": 2, "split": 0.02, "dark": 0.0, "warm": 0.05, "cool": 0.3, "stains": 0.05,
        "joint_mm": 5, "joint_dark": 0.8, "joint_light": 1.15, "light_joints": 0.8, "tone_sd": 0.025,
        "corner_mm": 6, "edge_mm": 1, "spalls": 0.3, "tilt": 0.06,  # newly sawn: crisper, still not razor-sharp
        "colour": (128, 128, 126),  # GV 1.17x the square's slabs (161 against 137), bluish grey: T33 (143, 144, 143)
        "crack": 0.03, "wear": 0.15, "patch": 0.0,
    },
    "stone_band": {
        "width_m": 0.24,  # GV half-maximum width 0.225 m (a 13..16 b -10..-7), T43: a strip ~ half a course wide
        "length_m": (0.8, 1.2, 1.6),
        "colour": (140, 138, 132),  # 1.18x (T43: 137 against 116) to 1.23x (GV, shaded: 120-127 against 98-103) the
        # slabs as rendered: ~1.3x their colour (the render's tone curve compresses the light end)
    },
    "sett_line": {
        "rows": 2, "sett_m": 0.10, "mortar_m": 0.03,  # T47: two staggered rows of granite cubes, sett : joint ~ 3.5 : 1
        "granite": (160, 160, 158), "mortar": (226, 223, 215),  # round 5 (WPoTfQ close up 3.5 m): setts ~150, white
        # mortar ~215-220 against asphalt 144: setts 0.7x the mortar, neutral (were blue-grey and the mortar grey)  # T47 close up: setts (155, 160, 162) = 0.80x the
        # mortar (195, 197, 193), a little cool; light salt-and-pepper granite, square with sharp arrises (round 1 at
        # 0.62x and superellipse 3-5 rendered too dark and too rounded; 0.80x rendered 0.73x: the speckle darkens)
        "corner": 8.0,  # superellipse exponent of the cube outline: corners rounded ~1 cm
        "corner_mm": 10, "edge_mm": 1.5, "spalls": 0.6, "tilt": 0.12,  # wear
        "speckle": (0.15, 0.2),  # dark and white grain shares (T47 close up: salt and pepper legible at 3-5 m)
    },
    "drain_channel": {
        "width_m": 0.45,  # GV a -8..-5 b -31..-28: half-maximum 0.425 m, light core 0.45-0.6 with its edge ramp
        "unit_m": 1.0, "slots": 7, "grate_every": 3,  # T33: light dished units, one in a few with transverse slots
        "dish_m": 0.025,  # round 5: built as geometry (genc lowers the line's centre; T33: a shallow dish, flush rims)
        "colour": (143, 142, 138),  # round 5: 1.12x the sawn slabs (T33 close up: ~1.15x in shade; was 1.2x and read as
        # a raised white kerb with its dark rim lines)  # GV (191, 192, 195) against slabs (152, 152, 154): 1.2-1.26x the sawn slabs;
        # a little warm against the render's sky cast (T33 photo drain (153, 151, 145))
    },
}
