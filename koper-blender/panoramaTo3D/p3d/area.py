"""Load an area job (docs/integration.md): lidar, orthophoto, OSM, footprints, panoramas, trees.

Local frame: x east, y north, z up, metres from area.json -> origin_e_n_h.
"""
from __future__ import annotations

import glob
import json
from functools import cached_property
from pathlib import Path

import laspy
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates

from .data import Pano

Image.MAX_IMAGE_PIXELS = None


RAISED_M = 1.5  # a feature narrower than RAISED_W (m) whose top stands this far above the local street ground ...
RAISED_LOW_M = 0.5  # ... is not ground wherever it is this far above it (its stairs and edges go with it)
RAISED_W = 6.0
FILL_SHORT_M = 6.0  # holes under triangles of ground points no longer than this are filled linearly


def raised_cells(grid, known, cell, rise=RAISED_M, width=RAISED_W, inside=None, low=RAISED_LOW_M):
    """Known ground cells of raised features narrower than `width`: connected cells standing more than `low` above a
    grey opening (square window `width` m) of the ground, where at least one stands more than `rise` above it
    (hysteresis: the peak identifies the feature, the lower threshold its extent). In the old towns these are class 2 points on wall tops, on stairs and small
    walled terraces in courtyards, on low roofs; interpolated into the streets they made ridges and peaks.
    The opening runs on the hole-filled grid, so ground hidden under a building next to a terrace still counts as
    lower ground (on the raw grid a terrace against a building looked as wide as the building). The opening of a
    plane is the plane itself, so sloping streets, kerbs and wide terraces are kept; lower bumps (class 2 on top of
    clipped hedges, 0.6-0.9 m in nw-street) are left to the vegetation."""
    from scipy.ndimage import label, maximum_filter, minimum_filter

    k = int(round(width / cell)) | 1
    full = fill_holes(grid, known, inside)
    opn = maximum_filter(minimum_filter(full, size=k, mode="nearest"), size=k, mode="nearest")
    up = known & (full - opn > min(low, rise))
    lab, n = label(up, structure=np.ones((3, 3)))
    if not n:
        return up
    peak = np.zeros(n + 1, bool)
    peak[np.unique(lab[known & (full - opn > rise)])] = True
    peak[0] = False
    return peak[lab]


def _harmonic(grid, known, free, iters):
    """Multigrid Jacobi fill of the cells that are neither known nor outside `free` (those are left out: no value
    flows through them)."""
    out = np.where(known, grid, 0.0)
    if not known.any():
        return out
    H, W = grid.shape
    if min(H, W) > 2:
        Hc, Wc = (H + 1) // 2, (W + 1) // 2
        zp, kp, fp = np.zeros((2 * Hc, 2 * Wc)), np.zeros((2 * Hc, 2 * Wc)), np.zeros((2 * Hc, 2 * Wc))
        zp[:H, :W], kp[:H, :W], fp[:H, :W] = out, known, free
        ws = kp.reshape(Hc, 2, Wc, 2).sum((1, 3))
        zs = zp.reshape(Hc, 2, Wc, 2).sum((1, 3))
        kc = ws > 0
        fc = fp.reshape(Hc, 2, Wc, 2).max((1, 3)) > 0
        zc = _harmonic(np.where(kc, zs / np.maximum(ws, 1), 0.0), kc, fc | kc, iters)
        r = (np.arange(H) + 0.5) / 2 - 0.5
        c = (np.arange(W) + 0.5) / 2 - 0.5
        up = map_coordinates(zc, np.meshgrid(r, c, indexing="ij"), order=1, mode="nearest")
    else:
        up = np.full((H, W), out[known].mean())
    out = np.where(known, out, up)
    hole = free & ~known
    w = np.pad(free.astype(float), 1)
    nw = w[:-2, 1:-1] + w[2:, 1:-1] + w[1:-1, :-2] + w[1:-1, 2:]
    hole &= nw > 0
    for _ in range(iters):  # Jacobi relaxation of the hole cells, the known ones fixed
        p = np.pad(out, 1) * w
        avg = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / np.maximum(nw, 1)
        out[hole] = avg[hole]
    return out


def _linear_short(grid, known, free, max_edge):
    """Linear (Delaunay) interpolation of the free hole cells inside triangles of known cells whose edges are all at
    most max_edge cells long; the rest stays a hole. Returns (values, filled mask)."""
    from scipy.spatial import Delaunay

    out = np.where(known, grid, 0.0)
    pts = np.argwhere(known)
    holes = np.argwhere(free & ~known)
    done = known.copy()
    if len(pts) < 3 or not len(holes):
        return out, done
    tri = Delaunay(pts)
    s = tri.find_simplex(holes)
    ok = s >= 0
    S = tri.simplices[s[ok]]
    P = pts[S].astype(float)  # (n, 3, 2)
    edge = np.max([np.hypot(*(P[:, i] - P[:, (i + 1) % 3]).T) for i in range(3)], axis=0)
    short = edge <= max_edge
    h = holes[ok][short]
    T = tri.transform[s[ok][short]]
    b = np.einsum("nij,nj->ni", T[:, :2], h - T[:, 2])
    w = np.c_[b, 1 - b.sum(1)]
    out[h[:, 0], h[:, 1]] = (w * grid[pts[S[short], 0], pts[S[short], 1]]).sum(1)
    done[h[:, 0], h[:, 1]] = True
    return out, done


def fill_holes(grid, known, inside=None, iters=40, short=None):
    """Holes of a height grid filled from the ground around them, never across a building block:
    - `inside` (building footprints): the ground outside them is filled first from outside ground only, so a street
      next to a facade keeps the street's level; then the footprints are filled from the ground around them;
    - outside, holes spanned by short triangles of ground cells (edges up to `short` cells: under cars, bushes, across
      a narrow street) are interpolated linearly; the rest by a multigrid harmonic (Laplace) fill, which takes the
      smooth blend of the ground around each hole, dominated by the nearest ground, and never leaves the range of its
      border (no peaks). (One Delaunay-linear fill of everything joined points across whole blocks: next to a
      facade the street took the level of the street behind the building, and lone raised points under a building
      made cones.)"""
    if not known.any():
        return np.zeros_like(grid, dtype=float)
    every = np.ones_like(known)
    if inside is None or not inside.any() or not (known & ~inside).any():
        inside = np.zeros_like(known)
    known_out = known & ~inside
    if short:
        g, k = _linear_short(grid, known_out, ~inside, short)
        out = _harmonic(g, k, ~inside, iters)
    else:
        out = _harmonic(grid, known_out, ~inside, iters)
    if not inside.any():
        return out
    out[known] = grid[known]
    return _harmonic(out, known | ~inside, every, iters)


class Terrain:
    """Ground height grid from the lidar ground points (median per cell). Raised narrow features (raised_cells) are
    not ground; holes are filled from the ground around them (fill_holes)."""

    def __init__(self, xyz_ground: np.ndarray, lo, hi, cell=0.25, rise=RAISED_M, width=RAISED_W, footprints=(),
                 low=RAISED_LOW_M, cuts=()):
        """cuts: [(world ring, world ring or None)] of raised structures built as solids (p3d/variant_c/structures.py:
        steps, walls, plinths, raised beds): their lidar is not ground; the cells are filled from the ground around
        them, and where a second ring is given (a retaining wall's raised side) not from the ground inside it, so the
        low side stays low up to the wall. Like building footprints, but cut out completely."""
        self.lo, self.cell = np.asarray(lo, float), cell
        self.points = xyz_ground  # raw ground points, for measuring steps more finely than the grid (p3d/snap.py)
        shape = (np.ceil((np.asarray(hi) - self.lo) / cell).astype(int) + 1)[::-1]  # rows = y, cols = x
        ij = ((xyz_ground[:, :2] - self.lo) / cell).astype(int)
        ok = (ij[:, 0] >= 0) & (ij[:, 1] >= 0) & (ij[:, 0] < shape[1]) & (ij[:, 1] < shape[0])
        ij, z = ij[ok], xyz_ground[ok, 2]
        key = ij[:, 1] * shape[1] + ij[:, 0]
        order = np.argsort(key)
        key, z = key[order], z[order]
        uk, start = np.unique(key, return_index=True)
        med = np.array([np.median(z[s:e]) for s, e in zip(start, np.r_[start[1:], len(z)])])
        grid = np.full(shape[0] * shape[1], np.nan)
        grid[uk] = med
        grid = grid.reshape(shape)
        known = np.isfinite(grid)
        inside = self._raster(footprints, shape) if len(footprints) else None
        self.inside = inside
        self.dropped = raised_cells(grid, known, cell, rise, width, inside, low=low) if rise is not None else np.zeros_like(known)
        self.known = known & ~self.dropped
        short = int(round(FILL_SHORT_M / cell))
        self.cut = None
        if len(cuts):
            cut = self._raster([c for c, _ in cuts], shape)
            nos = self._raster([n for _, n in cuts if n is not None], shape) if any(n is not None for _, n in cuts) else None
            self.cut = cut
            self.known = self.known & ~cut
            self.z = fill_holes(grid, self.known, inside, short=short)
            if nos is not None and nos.any():
                low = fill_holes(grid, self.known & ~nos, inside, short=short)
                self.z[cut] = np.minimum(self.z[cut], low[cut])
        else:
            self.z = fill_holes(grid, self.known, inside, short=short)

    def _raster(self, rings, shape):
        """Cells (centres) inside any of the rings (local x, y)."""
        from PIL import ImageDraw

        img = Image.new("1", (int(shape[1]), int(shape[0])), 0)
        d = ImageDraw.Draw(img)
        for r in rings:
            r = np.asarray(r, float)[:, :2]
            if len(r) >= 3:
                d.polygon([tuple(p) for p in ((r - self.lo) / self.cell).tolist()], fill=1)
        return np.asarray(img, bool)

    def __call__(self, xy) -> np.ndarray:
        xy = np.asarray(xy, float)
        c = (xy[..., 0] - self.lo[0]) / self.cell
        r = (xy[..., 1] - self.lo[1]) / self.cell
        return map_coordinates(self.z, [r.ravel(), c.ravel()], order=1, mode="nearest").reshape(xy.shape[:-1])


def grid_convergence(e: float, n: float) -> float:
    """Meridian convergence (radians) of EPSG:3794 (Slovenia, transverse Mercator, central meridian 15 E, false
    easting 500 km, false northing -5000 km) at a point: grid north = true north turned by this (east of the
    central meridian grid north lies east of true north)."""
    phi = np.radians((float(n) + 5e6) / 111132.95)  # latitude from the northing (good to ~0.01 deg here)
    return float(np.arctan(np.tan((float(e) - 5e5) / (6378137.0 * np.cos(phi))) * np.sin(phi)))


def google_R(m: dict) -> np.ndarray:
    """cam_from_world (rows: camera right, down, forward in the local grid frame) of a panoramas.json entry: Google's
    heading (from true north) less the grid convergence, its tilt (90 = level) and roll."""
    h = np.radians(float(m["heading"])) - grid_convergence(m["e"], m["n"])
    pt = np.radians(float(m.get("tilt", 90.0)) - 90.0)
    rl = np.radians((float(m.get("roll", 0.0)) + 180.0) % 360.0 - 180.0)
    fwd = np.array([np.sin(h) * np.cos(pt), np.cos(h) * np.cos(pt), np.sin(pt)])
    right = np.array([np.cos(h), -np.sin(h), 0.0])
    right = right * np.cos(rl) + np.cross(fwd, right) * np.sin(rl)
    return np.stack([right, np.cross(fwd, right), fwd])


def pose_file(area_dir: Path) -> Path:
    """Pose corrections fitted by tools.posefit (lidar kerbs onto the photos), kept outside the area job."""
    return Path(__file__).resolve().parents[1] / "models" / "data" / "poses" / f"{Path(area_dir).name}.json"


class Area:
    def __init__(self, folder: str | Path, corrected: bool = True):
        self.dir = Path(folder)
        self.corrected = corrected
        self.meta = json.loads((self.dir / "area.json").read_text())
        self.origin = np.array(self.meta["origin_e_n_h"], float)
        e0, n0, e1, n1 = self.meta["bbox_e_n"]
        self.lo = np.array([e0, n0]) - self.origin[:2]
        self.hi = np.array([e1, n1]) - self.origin[:2]

    @cached_property
    def lidar(self) -> dict[str, np.ndarray]:
        pts = [laspy.read(f) for f in sorted(glob.glob(str(self.dir / "lidar" / "*.laz")))]
        xyz = np.concatenate([np.vstack([p.x, p.y, p.z]).T for p in pts]) - self.origin
        out = {"xyz": xyz, "cls": np.concatenate([np.asarray(p.classification) for p in pts])}
        if self.meta.get("studio_ground"):
            out["intensity"] = np.concatenate([np.asarray(p.intensity) for p in pts])
        rgb = np.concatenate([np.vstack([p.red, p.green, p.blue]).T for p in pts]).astype(np.float32) / 65535
        nir = np.concatenate([np.asarray(p.nir) for p in pts]).astype(np.float32) / 65535
        out["rgb"], out["ndvi"] = rgb, (nir - rgb[:, 0]) / (nir + rgb[:, 0] + 1e-6)
        return out

    @cached_property
    def terrain(self) -> Terrain:
        L = self.lidar
        fp = [b["ring"] for b in self.buildings] if (self.dir / "buildings.geojson").exists() else []
        lo, hi = self.survey_window()
        return Terrain(L["xyz"][L["cls"] == 2], lo - 25, hi + 25, footprints=fp)

    def survey_window(self):
        bounds = self.meta.get("survey_bounds")
        if not bounds:
            return self.lo, self.hi
        return np.array(bounds).reshape(2, 2) - self.origin[:2]

    def terrain_raised(self, rise=RAISED_M, low=RAISED_LOW_M, width=RAISED_W, cuts=()) -> Terrain:
        """The terrain with another threshold for raised narrow features (raised_cells): an old town's plinths, planter
        and café walls with class 2 tops stand 0.5-1.1 m, under the default rise (kept low for nw-street's hedges).
        cuts: raised structures built as solids (Terrain)."""
        L = self.lidar
        fp = [b["ring"] for b in self.buildings] if (self.dir / "buildings.geojson").exists() else []
        lo, hi = self.survey_window()
        T = Terrain(L["xyz"][L["cls"] == 2], lo - 25, hi + 25, rise=rise, width=width, footprints=fp, low=low,
                    cuts=cuts)
        return T

    @cached_property
    def ortho(self):
        meta = json.loads((self.dir / "ortho" / "ortho.json").read_text())
        return np.asarray(Image.open(self.dir / "ortho" / "ortho.jpg").convert("RGB")), meta

    def ortho_px(self, xy):
        meta = self.ortho[1]
        e = xy[..., 0] + self.origin[0]
        n = xy[..., 1] + self.origin[1]
        return (e - meta["top_left_e_n"][0]) / meta["pixel_m"], (meta["top_left_e_n"][1] - n) / meta["pixel_m"]

    @cached_property
    def panos(self) -> dict[str, Pano]:
        if (self.dir / "alignment.json").exists():
            al = json.loads((self.dir / "alignment.json").read_text()).get("refined_poses", {})
        else:  # a job without refined poses: Google's poses from panoramas.json (good to a few metres)
            al = self.google_poses()
        fix = pose_file(self.dir)
        if self.corrected and fix.exists():  # poses corrected against the lidar kerbs where the fit was good
            for pid, v in json.loads(fix.read_text()).items():
                if pid in al and "centre" in v and (al[pid].get("fit") or {}).get("source") != "studio-calibration":
                    al[pid] = {**al[pid], "centre": v["centre"], "cam_from_world": v["cam_from_world"], "warp": v.get("warp")}
        out = {}
        for pid, p in al.items():
            path = next(iter(sorted((self.dir / "panoramas").glob(f"{pid}*.jpg"))), None)
            if path:
                out[pid] = Pano(pid, np.array(p["centre"], float), np.array(p["cam_from_world"], float), path,
                                p.get("warp") if self.corrected else None)
        return out

    def google_poses(self, cam_h: float = 2.5) -> dict[str, dict]:
        """Poses from panoramas.json (Google: e, n, heading clockwise from north = image centre column, tilt, roll) in
        the same form as alignment.json's refined_poses: camera centre cam_h above the lidar terrain, camera x right, y
        down, z forward (google_R: heading with the grid convergence of EPSG:3794 taken off, tilt and roll applied).
        Panoramas without a pose (tilt 0: user photospheres) are left out. The seed for tools.groundedit --fitposes
        when a job has no alignment.json (checked on nw-street: 0.12 deg median from its refined poses; heading
        only, level: 1.6 deg)."""
        out = {}
        for m in json.loads((self.dir / "panoramas.json").read_text()):
            if not m.get("tilt"):
                continue
            xy = np.array([m["e"], m["n"]], float) - self.origin[:2]
            z = float(self.terrain(xy[None])[0]) + cam_h
            out[m["pano_id"]] = {"centre": [float(xy[0]), float(xy[1]), z], "cam_from_world": google_R(m).tolist(),
                                 "date": m.get("date")}
        return out

    @cached_property
    def osm(self) -> list[dict]:
        fc = json.loads((self.dir / "osm.geojson").read_text())
        for f in fc["features"]:
            g = f["geometry"]
            sub = lambda c: (np.asarray(c, float) - self.origin[:2]).tolist()
            if g["type"] == "Point":
                g["local"] = sub(g["coordinates"])
            elif g["type"] == "LineString":
                g["local"] = sub(g["coordinates"])
            elif g["type"] == "Polygon":
                g["local"] = [sub(r) for r in g["coordinates"]]
        return fc["features"]

    @cached_property
    def buildings(self) -> list[dict]:
        fc = json.loads((self.dir / "buildings.geojson").read_text())
        out = []
        for f in fc["features"]:
            polys = f["geometry"]["coordinates"] if f["geometry"]["type"] == "MultiPolygon" else [f["geometry"]["coordinates"]]
            for p in polys:
                out.append({"id": f["properties"].get("id"), "ring": (np.asarray(p[0], float)[:, :2] - self.origin[:2])})
        return out

    @cached_property
    def trees(self) -> list[dict]:
        p = self.dir / "trees.json"
        if not p.exists():
            return []
        out = json.loads(p.read_text())
        for t in out:
            t["xy"] = [t["e"] - self.origin[0], t["n"] - self.origin[1]]
        return out
