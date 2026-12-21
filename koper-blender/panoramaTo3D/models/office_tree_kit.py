"""Tree archetype kit for the Koper office map (3dkp region koper-office): the forms seen in the panoramas.

Survey: `uv run python -m tools.treegallery ../3dkp/data/out/koper-office/viewer ../3dkp/data/raw/streetview/koper-office
--out out/office_trees/gallery --max-dist 25` (484 lidar trees, 297 seen by a panorama within 25 m, 15 sheets).
What the sheets show, by form (gallery numbers are the examples below):

- stone pine (Pinus pinea): the most common tree; young ones on lawns and roundabouts, mature rows along the
  construction-site fence; bare often curved trunk, flat-topped dome of needle pads, sky between them.
- cedar (Cedrus deodara / atlantica): rows along the Mercator car park and the service road; leader to the top,
  tiered horizontal limbs with drooping tips, blue-green. 3dkp's lidar flags many of them "deciduous" (thin in March).
- plane (Platanus x hispanica): car-park rows by the office blocks; round-oval open crowns, light green turning
  yellow, pale mottled trunks.
- holm oak (Quercus ilex): the boulevard in front of the offices; dense dark grey-green round crowns, low.
- Italian cypress: single columns by the institute and the office entrance.
- small street trees: young round-headed trees in the shopping-centre car parks (olive-like, grey-green).
- irregular pine (Pinus nigra / halepensis): institute lawns; crooked trunk, dense irregular clumps from low down.
- multi-stem shrub-trees: hawthorn-like and young maples in verges and beds.
Also seen: a magnolia (sheet 0), olives, oleander/laurel shrubs, and false trees (sign gantries, flag poles,
lamp posts: #14, #15, #17, #54, #56, #58, #102-#105) that the vegetation model must reject.
"""
GALLERY = "out/office_trees/gallery"

KIT = [
    {"form": "stone_pine", "variants": 3, "h": 9.0, "r": 4.6, "examples": [3, 261, 268, 19]},
    {"form": "stone_pine_young", "variants": 3, "h": 7.0, "r": 3.0, "examples": [16, 18, 165, 269]},
    {"form": "cedar", "variants": 3, "h": 12.0, "r": 3.6, "examples": [12, 70, 264, 13]},
    {"form": "plane", "variants": 3, "h": 8.5, "r": 3.0, "examples": [49, 61, 45, 50]},
    {"form": "holm_oak", "variants": 3, "h": 10.0, "r": 3.6, "examples": [113, 116, 161, 119]},
    {"form": "cypress", "variants": 3, "h": 14.0, "r": 1.0, "examples": [1, 231]},
    {"form": "street_small", "variants": 3, "h": 5.5, "r": 1.7, "examples": [173, 174, 179]},
    {"form": "irregular_pine", "variants": 3, "h": 9.5, "r": 3.2, "examples": [225, 223, 230]},
    {"form": "shrub_tree", "variants": 3, "h": 4.5, "r": 2.0, "examples": [170, 238, 169]},
]
