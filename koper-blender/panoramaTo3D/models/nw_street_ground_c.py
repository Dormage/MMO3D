"""Ground of the nw-street area, version C: built only from the v2 recognition layers (models/data/layers/*.json).

kerbs.json, surfaces.json, markings.json and furniture.json are turned into geometry by p3d/variant_c/genc.py:
kerb runs with rounded profiles and 1 m ramps, sunken edging stones; surfaces as an asphalt patchwork, paths,
pavers, ragged grass borders, bushes and 3D grass tufts; paint flat on the ground triangles 1 mm up (p3d/paint.py,
materials tagged extras {"paint": true}); street furniture from p3d/furniture.py (signs.json); asphalt in ASTRA's colours
with the grime pass (p3d/variant_c/asphalt.py; vegetation.json only places leaf litter under the crowns).
Nothing is written here that the layers do not say; the model file only names the layers and the output.
"""
from __future__ import annotations

import json
from pathlib import Path

from models.nw_street_ground import AREA, EXTENT, FRAME, VIEWS  # noqa: F401  (same frame, extent and Street View links)

ID = "koper-office-nw-street-c"
KIND = "ground"
ROOT = Path(__file__).resolve().parent.parent
LAYERS = ROOT / "models" / "data" / "layers"
INFERRED = ["west island interior (not seen up close)", "paver/gravel extent along the office facade west of a 54",
            "cycle path edge under the two pines west of the office building (continued straight)",
            "side-road centre dashes (deep shadow)", "roundabout ring patches outside the south/west sectors",
            "u-hoop spacing in the grass and median rows (furniture layer)", "third direction finger's text (blank)"]
REPORT = {}


def layers(vegetation=False):
    names = ("kerbs", "surfaces", "markings", "furniture") + (("vegetation",) if vegetation else ())
    return {k: json.loads((LAYERS / f"{k}.json").read_text()) for k in names}


# asphalt: ASTRA's warm colours (the user's pick) plus the grime pass of p3d/variant_c/asphalt.py (wheel tracks,
# gutters, mottle, sealed cracks and patch edges, stains round covers, leaf litter under the trees)
ASPHALT = {"strength": 1.25}


def build(terrain):
    from p3d.variant_c.genc import generate

    G = generate(FRAME, terrain, EXTENT, layers(vegetation=True), cache=ROOT / "out" / "nw_street_ground_c" / "texcache", report=REPORT,
                 asphalt=ASPHALT)
    print("build report:", json.dumps(REPORT, default=str)[:4000])
    return G
