"""Load one job folder: lidar, outline, panoramas and their refined poses.

Everything is in the job's local frame: X east, Y north, Z up, metres from job["origin_e_n_h"].
"""
from __future__ import annotations

import glob
import json
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import laspy
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None


@dataclass
class Pano:
    pano_id: str
    centre: np.ndarray  # (3,) camera centre, local frame
    R: np.ndarray  # (3,3) cam_from_world; camera x right, y down, z forward (image centre)
    path: Path
    warp: list | None = None  # smooth image correction (WARP_N coefficients, degrees), see apply_warp

    def image(self) -> np.ndarray:
        return np.asarray(Image.open(self.path).convert("RGB"))

    def project(self, pts: np.ndarray, size: tuple[int, int]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """World points -> equirectangular pixel (u, v) and range, for an image of size (W, H)."""
        W, H = size
        p = (pts - self.centre) @ self.R.T
        rng = np.linalg.norm(p, axis=-1)
        lon = np.arctan2(p[..., 0], p[..., 2])
        lat = np.arcsin(np.clip(-p[..., 1] / np.maximum(rng, 1e-9), -1, 1))
        u, v = (lon / (2 * np.pi) + 0.5) * W, (0.5 - lat / np.pi) * H
        if self.warp is not None:
            u, v = apply_warp(u, v, W, H, self.warp)
        return u, v, rng


# The smooth warp of a panorama: what a rigid pose cannot fix inside one panorama (the stitching of its cameras, lens
# and rolling-shutter errors), as a correction of the image position, smooth over the panorama:
#   d lon, d lat (degrees) = sum over f(lon) in [1, cos, sin, cos 2, sin 2, cos 3, sin 3] and g(lat) in [1, (lat+30)/30]
# 14 coefficients for d lon and 14 for d lat (fitted by tools.groundedit --warp, stored with the poses).
WARP_N = 28


def warp_basis(lon, lat):
    """(..., 14) basis values for longitude / latitude in radians."""
    gl = (np.degrees(lat) + 30.0) / 30.0
    f = [np.ones_like(lon), np.cos(lon), np.sin(lon), np.cos(2 * lon), np.sin(2 * lon), np.cos(3 * lon), np.sin(3 * lon)]
    return np.stack([fi * g for fi in f for g in (np.ones_like(lon), gl)], -1)


def apply_warp(u, v, W, H, coef):
    """Pixel positions (u, v) in a W x H panorama -> where the photo really shows them (warp coefficients)."""
    coef = np.asarray(coef, float)
    lon = (u / W - 0.5) * 2 * np.pi
    lat = (0.5 - v / H) * np.pi
    B = warp_basis(lon, lat)
    return u + (B @ coef[:14]) / 360.0 * W, v - (B @ coef[14:]) / 180.0 * H


def area_poses() -> dict[str, dict]:
    """The best poses known for each panorama, from the areas' pose files (models/data/poses/<area>.json, fitted to the
    lidar by tools.posefit / tools.groundedit), in ETRS/D96 east-north-height (centre_enh), keyed by pano id."""
    root = Path(__file__).resolve().parents[1]
    out = {}
    for f in sorted((root / "models" / "data" / "poses").glob("*.json")):
        meta = root / "areas" / f.stem / "area.json"
        if not meta.exists():
            continue
        origin = np.array(json.loads(meta.read_text())["origin_e_n_h"], float)
        for pid, v in json.loads(f.read_text()).items():
            if "centre" in v and v.get("fit", {}).get("kept") == "fit":
                out[pid] = {"centre_enh": np.asarray(v["centre"], float) + origin, "cam_from_world": v["cam_from_world"],
                            "warp": v.get("warp")}
    return out


def _blank(path: Path) -> bool:
    """True for a panorama that came down as an all-black image (failed download): it would poison mosaics.

    A panorama with a sidecar <id>_medium.json was assembled on purpose from only the tiles that see the
    building (docs/integration.md); it is mostly black by design and is not blank.
    """
    if path.with_suffix(".json").exists():
        return False
    im = Image.open(path)
    im.draft("RGB", (256, 128))  # fast JPEG downscale while decoding
    return float(np.asarray(im.convert("L")).mean()) < 4.0


class Job:
    def __init__(self, folder: str | Path, area_poses: bool = True, poses: dict | None = None):
        self.dir = Path(folder)
        self.use_area_poses = area_poses  # False: keep the job's own refined poses (a model sets AREA_POSES = False)
        # optional poses fitted for one model (a model sets POSES): {pano id: {centre, cam_from_world[, warp]}} in the
        # job's frame; they replace any other pose and may add job panoramas that have no refined pose;
        # {pano id: {"skip": true}} leaves a panorama out
        self.override_poses = poses or {}
        self.job = json.loads((self.dir / "job.json").read_text())
        self.alignment = json.loads((self.dir / "alignment.json").read_text())
        self.origin = np.array(self.job["origin_e_n_h"], float)
        ol = json.loads((self.dir / "lidar" / "outline.geojson").read_text())
        self.outline = np.array(ol["features"][0]["geometry"]["coordinates"][0], float) - self.origin[:2]

    @cached_property
    def panos(self) -> dict[str, Pano]:
        """The job's panoramas; where an area pose file has a lidar-fitted pose for one (area_poses), that pose
        (moved into the job's origin) and its warp replace the job's refined pose."""
        better = area_poses() if self.use_area_poses else {}
        out = {}
        for pid, p in self.alignment["refined_poses"].items():
            path = self.dir / "panoramas" / f"{pid}_medium.jpg"
            if path.exists() and not _blank(path):
                if pid in better and (p.get("fit") or {}).get("source") != "studio-calibration":
                    b = better[pid]
                    out[pid] = Pano(pid, b["centre_enh"] - self.origin, np.array(b["cam_from_world"], float), path, b["warp"])
                else:
                    out[pid] = Pano(pid, np.array(p["centre"], float), np.array(p["cam_from_world"], float), path, p.get("warp"))
        for pid, p in self.override_poses.items():
            path = self.dir / "panoramas" / f"{pid}_medium.jpg"
            if p.get("skip"):  # {"skip": true}: leave this panorama out (no trustworthy pose)
                out.pop(pid, None)
            elif path.exists() and not _blank(path):
                out[pid] = Pano(pid, np.array(p["centre"], float), np.array(p["cam_from_world"], float), path, p.get("warp"))
        return out

    @cached_property
    def ortho(self) -> tuple[np.ndarray, dict] | None:
        """Orthophoto crop (ortho/ortho.jpg + ortho.json) as (RGB array, meta), or None if the job has none.

        meta: pixel_m and top_left_e_n (EPSG:3794); see world_to_ortho_px for the mapping.
        """
        p = self.dir / "ortho" / "ortho.json"
        if not p.exists():
            return None
        meta = json.loads(p.read_text())
        return np.asarray(Image.open(self.dir / "ortho" / "ortho.jpg").convert("RGB")), meta

    def world_to_ortho_px(self, xy: np.ndarray, shift_xy=(0.0, 0.0)) -> tuple[np.ndarray, np.ndarray]:
        """Local x, y (metres) -> orthophoto column, row (pixel centres at .5). shift_xy moves the photo."""
        meta = self.ortho[1]
        e = xy[..., 0] + self.origin[0] - shift_xy[0]
        n = xy[..., 1] + self.origin[1] - shift_xy[1]
        return (e - meta["top_left_e_n"][0]) / meta["pixel_m"], (meta["top_left_e_n"][1] - n) / meta["pixel_m"]

    @cached_property
    def lidar(self) -> dict[str, np.ndarray]:
        las = laspy.read(glob.glob(str(self.dir / "lidar" / "*.laz"))[0])
        xyz = np.vstack([las.x, las.y, las.z]).T - self.origin
        rgb = np.vstack([las.red, las.green, las.blue]).T.astype(np.float32) / 65535.0
        return {"xyz": xyz, "cls": np.asarray(las.classification), "rgb": rgb, "nir": np.asarray(las.nir).astype(np.float32) / 65535.0}
