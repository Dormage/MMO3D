"""Ground of the nw-street area, version D: version C's generator (p3d/variant_c/genc.py) on layers read from the
panoramas instead of the lidar.

  kerbs.json, surfaces.json  models/data/layers_d/: traced from the panorama ground view (tools.groundedit render:
                             camera poses fitted to the lidar intensity and to each other, smooth warps, terrain
                             straightened along kerbs, cars / camera car / ground occlusion masked, front views
                             preferred) and its labels (SegFormer-B5 per panorama view, voted over the best views):
                             kerbs where road meets pavement or green (tools.kerbseg --replace, snapped onto the kerb
                             stone in the photo by tools.kerbimage, raised / flush and height from the lidar; the old
                             lidar kerbs kept only where both sides look the same but the lidar steps), surfaces where
                             the labels put them with the old layer's kind of surface (tools.surfseg).
  markings.json              models/data/layers_d/: the paint traced in the ground view (tools.markseg), the old
                             markings only where no camera is near.
  furniture, vegetation      models/data/layers/ as for version C.

Rebuild the layers after a new ground view render with:
  M=nw_street_ground_d; uv run python -m tools.kerbseg $M --replace && uv run python -m tools.kerbimage $M --apply \
    && uv run python -m tools.kerbjoin $M --apply && uv run python -m tools.surfseg $M \
    && uv run python -m tools.markseg $M && uv run python -m tools.arrowfit $M
  (layer folders from this file: LAYERS written, SHARED the base layers; tools.common.layer_dirs)
  (arrowfit: lane arrows as one stencil fitted to all of them, not hand-traced outlines)
"""
from __future__ import annotations

import json

import numpy as np
from pathlib import Path

from models.nw_street_ground import AREA, EXTENT, FRAME, VIEWS as _VIEWS  # noqa: F401  (same frame and extent)

VIEWS = _VIEWS + [  # Street View links the user checks
    "https://www.google.com/maps/@45.5438561,13.7343576,3a,75y,77.27h,74.35t/data=!3m7!1e1!3m5!1shcAUAQrq4JLAkQmFVxbsRw!2e0",
    "https://www.google.com/maps/@45.5439929,13.7343538,4a,37.6y,97.38h,77.44t/data=!3m7!1e1!3m5!1sZLVYZE8Ob679HgD0aHWfXA!2e0",
]

ID = "koper-office-nw-street-d"
KIND = "ground"
ROOT = Path(__file__).resolve().parent.parent
LAYERS = ROOT / "models" / "data" / "layers_d"  # kerbs, surfaces, markings
SHARED = ROOT / "models" / "data" / "layers"  # furniture, vegetation
INFERRED = ["kerbs between two surfaces the segmentation calls the same: the lidar layer's, where the lidar steps",
            "surfaces far from every camera (over 14 m): the previous layer"]
REPORT = {}


def layers(vegetation=False):
    names = ("kerbs", "surfaces", "markings", "furniture") + (("vegetation",) if vegetation else ())
    # each layer from layers_d when the D pass has written it, else the shared one
    return {k: json.loads(((LAYERS if (LAYERS / f"{k}.json").exists() else SHARED) / f"{k}.json").read_text()) for k in names}


ASPHALT = {"strength": 1.25}


# The ground view itself (Street View derived: local only), for engines that paint the ground with it
# (tools.ueexport -> ue/build_scene.py, class ground_photo in ue/material_map.json): image, its frame grid
GROUND_PHOTO = {"image": "out/groundview/nw-street/edit/groundview.jpg", "a0": EXTENT[0] - 5, "b0": EXTENT[2] - 5, "px": 0.025}


def backing(G, terrain, step=0.75, below=0.03, low=1.5):
    """One continuous sheet under all surfaces: the surfaces are separate pieces whose borders do not share vertices,
    so hairline cracks open between them (the sky showed through in Unreal). The sheet follows the lowest ground within
    `low` m (so it stays under the road beside a kerb), `below` m down; seen only through those cracks."""
    from scipy.ndimage import minimum_filter

    from p3d.semantics import sem

    A0, A1, B0, B1 = EXTENT
    a = np.arange(A0, A1 + 1e-9, step)
    b = np.arange(B0, B1 + 1e-9, step)
    aa, bb = np.meshgrid(a, b)
    xy = FRAME.to_world(np.c_[aa.ravel(), bb.ravel(), np.zeros(aa.size)])[:, :2]
    fine = 0.25
    k = int(round(low / fine)) | 1
    z = minimum_filter(terrain.z, size=k)
    T = terrain.__class__.__new__(terrain.__class__)
    T.__dict__.update(terrain.__dict__)
    T.z = z
    from p3d.variant_c.genc import backing_depth

    zz = T(xy) - backing_depth(G, np.c_[aa.ravel(), bb.ravel()], below)
    G.material("ground_backing", (118, 118, 112), rough=0.95, sem=sem("ground_backing", "base", "asphalt"))
    mat = "ground_backing"
    base = len(G.v[mat])
    V = np.c_[xy, zz]
    G.v[mat].extend(V.tolist())
    G.uv[mat].extend(np.zeros((len(V), 2)).tolist())
    G.uvw[mat].extend(xy.tolist())
    H, W = aa.shape
    idx = np.arange(H * W).reshape(H, W) + base
    q00, q01, q10, q11 = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel()
    tris = np.r_[np.c_[q00, q01, q11], np.c_[q00, q11, q10]]
    # face up in the world (the frame is mirrored: b runs to the right of a)
    t0 = V[tris[:, 0] - base]; t1 = V[tris[:, 1] - base]; t2 = V[tris[:, 2] - base]
    up = np.cross(t1 - t0, t2 - t0)[:, 2] > 0
    tris[~up] = tris[~up][:, [0, 2, 1]]
    G.f[mat].extend(map(tuple, tris.tolist()))
    return len(tris)


def build(terrain):
    from p3d.variant_c.genc import generate

    G = generate(FRAME, terrain, EXTENT, layers(vegetation=True), cache=ROOT / "out" / "nw_street_ground_d" / "texcache",
                 report=REPORT, asphalt=ASPHALT)
    REPORT["backing_triangles"] = backing(G, terrain)
    print("build report:", json.dumps(REPORT, default=str)[:4000])
    return G
