"""A presentation render of the area from a Street View link: physical sky with sun and high clouds, path tracing.

    uv run python -m tools.beauty "<Street View URL>" [--models nw_street_ground_c nw_street_vegetation_c koper_office ...]
                                  [--size 3840 2160] [--samples 512] [--name NAME]

The camera stands where the panorama was taken (corrected pose), looking along the link's heading and tilt; the
link's zoom (the "y" value, vertical field of view in degrees) sets the lens. Each model's GLB is imported into
Blender directly (materials, alpha leaves and normal maps as exported) and placed by its manifest origin.
Sky: Nishita (physical) with the sun of the September morning photos (south-east, 38 deg up), a thin layer of
streaky cirrus at 6 km, a large far ground beyond the model, Cycles path tracing with denoising, AgX.
Writes out/beauty/<name>.png (+ .jpg). Heavy: run it on the compute host (scripts/remote.sh run ...).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess

import numpy as np

from p3d.area import Area
from tools.common import ROOT, blender
from tools.lookat import parse_view

AREA_MODELS = ["nw_street_ground_d", "nw_street_vegetation_c", "koper_office", "b100200000309443550"]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("view")
    ap.add_argument("--models", nargs="*", default=AREA_MODELS)
    ap.add_argument("--area", default="areas/nw-street")
    ap.add_argument("--size", nargs=2, type=int, default=[3840, 2160])
    ap.add_argument("--samples", type=int, default=512)
    ap.add_argument("--vfov", type=float, help="vertical field of view (default: the link's zoom)")
    ap.add_argument("--name")
    ap.add_argument("--set", nargs="*", default=[], metavar="KEY=VALUE",
                    help="lighting overrides passed to the Blender job (sky_strength, sun_energy, exposure, look, cloud_strength)")
    a = ap.parse_args(argv)
    area = Area(ROOT / a.area)
    pano, heading, pitch = parse_view(a.view)
    m = re.search(r",([\d.]+)y,", a.view)
    vfov = a.vfov or (float(m.group(1)) if m else 75.0)
    p = area.panos[pano]
    h, t = np.radians(heading), np.radians(pitch)
    eye = np.asarray(p.centre, float)
    target = eye + 30 * np.array([np.sin(h) * np.cos(t), np.cos(h) * np.cos(t), np.sin(t)])
    models = []
    for name in a.models:
        man = json.loads((ROOT / "out" / name / "manifest.json").read_text())
        off = np.asarray(man["origin_e_n_h"], float) - area.origin
        models.append({"glb": str(ROOT / "out" / name / man["glb"]), "offset": off.tolist(), "kind": man.get("kind", "")})
    out = ROOT / "out" / "beauty"
    out.mkdir(parents=True, exist_ok=True)
    name = a.name or f"{pano[:6]}_{heading:.0f}"
    job = {"models": models, "eye": eye.tolist(), "target": target.tolist(), "vfov": vfov, "size": a.size,
           "samples": a.samples, "out": str(out / f"{name}.png")}
    for kv in a.set:
        k, v = kv.split("=", 1)
        job[k] = v
    (out / f"{name}.json").write_text(json.dumps(job, indent=1))
    res = subprocess.run([blender(), "-b", "-P", str(ROOT / "tools" / "blender_beauty.py"), "--", str(out / f"{name}.json")],
                         capture_output=True, text=True)
    print(res.stdout[-1500:])
    if res.returncode or not (out / f"{name}.png").exists():
        print(res.stderr[-3000:])
        raise SystemExit("render failed")
    from PIL import Image
    Image.open(out / f"{name}.png").convert("RGB").save(out / f"{name}.jpg", quality=93)
    print(out / f"{name}.jpg")


if __name__ == "__main__":
    main()
