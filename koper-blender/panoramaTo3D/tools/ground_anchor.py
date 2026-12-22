"""Triangulate the same furniture base in two or more checked panorama images.

    python -m tools.ground_anchor captures/JOB PID U V PID U V [...]

U and V are pixel coordinates in the actual staged panorama, before any crop.
"""

import argparse
import json
from itertools import combinations
from pathlib import Path

import numpy as np
from PIL import Image

from p3d.area import Area
from p3d.data import apply_warp


def ray(camera, pixel, size):
    w, h = size
    u, v = pixel
    if not (0 <= u < w and 0 <= v < h):
        raise ValueError("Pixel outside the panorama.")
    if camera.warp is not None:
        for _ in range(6):
            a, b = apply_warp(np.asarray(u), np.asarray(v), w, h, camera.warp)
            u += pixel[0] - a
            v += pixel[1] - b
    lon = (u / w - 0.5) * 2 * np.pi
    lat = (0.5 - v / h) * np.pi
    return (
        np.array([np.sin(lon) * np.cos(lat), -np.sin(lat), np.cos(lon) * np.cos(lat)])
        @ camera.R
    )


def triangulate(centres, directions, terrain):
    # Minimise perpendicular distances to the sight lines in the local ENH frame.
    if (
        len(centres) < 2
        or max(np.linalg.norm(np.cross(a, b)) for a, b in combinations(directions, 2))
        < 0.15
    ):
        raise ValueError("Choose cameras with more angular separation.")
    axes = np.array(directions)
    planes = np.eye(3) - axes[:, :, None] * axes[:, None, :]
    point = np.linalg.solve(planes.sum(axis=0), np.einsum("ijk,ik->j", planes, centres))
    z = float(terrain(point[None, :2])[0])
    if not np.isfinite(z) or abs(point[2] - z) > 0.20:
        raise ValueError("The observations disagree with the LiDAR terrain.")
    point[2] = z
    diff = point - centres
    distance = np.sum(axes * diff, axis=1)
    errors = np.linalg.norm(np.cross(axes, diff), axis=1)
    if np.any(distance <= 0) or np.any(distance > 20) or errors.max() > 0.15:
        raise ValueError("Rays disagree, point behind camera or too far away.")
    return point, errors


def measure(job, observations):
    area = Area(job)
    checks = json.loads((job / "camera_checks.json").read_text())["cameras"]
    centres, directions, ids = [], [], set()
    for pid, u, v in observations:
        if (
            pid in ids
            or pid not in area.panos
            or not checks.get(pid, {}).get("verified")
        ):
            raise ValueError("Use distinct checked cameras from camera_checks.json.")
        ids.add(pid)
        camera = area.panos[pid]
        xy = float(u), float(v)
        with Image.open(camera.path) as im:
            directions.append(ray(camera, xy, im.size))
            if np.max(im.getpixel(tuple(map(int, xy)))) < 5:
                raise ValueError("Missing or black image tile.")
        centres.append(camera.centre)
    point, errors = triangulate(np.array(centres), directions, area.terrain)
    return dict(
        local_enh=point.tolist(),
        survey_enh=(point + area.origin).tolist(),
        max_error_cm=round(float(errors.max()) * 100, 1),
        cameras=sorted(ids),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("observations", nargs="+")
    args = parser.parse_args()
    print(
        json.dumps(
            measure(args.job, list(zip(*[iter(args.observations)] * 3, strict=True))),
            indent=2,
        )
    )
