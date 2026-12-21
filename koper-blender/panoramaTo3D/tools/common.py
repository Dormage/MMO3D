"""Shared helpers for the command-line tools: load a model module, its job and output folder."""
from __future__ import annotations

import importlib
import os
import shutil
import sys
from pathlib import Path

import numpy as np

from p3d.building_points import building_mask
from p3d.data import Job

ROOT = Path(__file__).resolve().parent.parent


class Model:
    """A building described in models/<name>.py (JOB, FRAME, SHEETS, build)."""

    def __init__(self, name: str):
        self.name = name
        self.mod = importlib.import_module(f"models.{name}")
        job = Path(self.mod.JOB)
        self.job = Job(job if job.is_absolute() else ROOT / job, area_poses=getattr(self.mod, "AREA_POSES", True),
                       poses=getattr(self.mod, "POSES", None))
        self.frame = self.mod.FRAME
        self.sheets: dict = getattr(self.mod, "SHEETS", {})
        self.out = ROOT / "out" / name
        self.out.mkdir(parents=True, exist_ok=True)

    def frame_points(self):
        L = self.job.lidar
        return self.frame.to_frame(L["xyz"]), L["cls"]


LEGACY_LAYERS = ROOT / "models" / "data" / "layers"  # nw-street's shared layers (ground models A-C; base of D)


def ground_model(name: str):
    """The module models/<name>.py of a ground model."""
    return importlib.import_module(f"models.{name}")


def layer_dirs(mod, write: bool = False) -> tuple[Path, Path]:
    """(own, base) layer folders of a ground model (module or name), from the model file:

    own   its LAYERS: the model's kerbs / surfaces / markings (furniture ...); what the tracing passes (kerbseg,
          surfseg, markseg, kerbimage, kerbfind --add, kerbjoin, arrowfit) write and the editors draw;
    base  its BASE_LAYERS, else SHARED, else <own>/base: the previous layer the tracing passes take the KIND of kerb /
          surface from, the old markings kept far from cameras, the lidar kerbs posefit fits to.

    nw-street's models A-C (areas/nw-street) have no LAYERS: own and base are models/data/layers, read only
    (write=True refuses: pass nw_street_ground_d). Any other model without LAYERS is an error, so a tool run for a
    new area can never read or write nw-street's layers by default."""
    if isinstance(mod, str):
        mod = ground_model(mod)
    own = getattr(mod, "LAYERS", None)
    if own is None:
        if Path(str(getattr(mod, "AREA", ""))).name == "nw-street" and not write:
            return LEGACY_LAYERS, LEGACY_LAYERS
        raise SystemExit(f"{mod.__name__} has no LAYERS (its own layer folder, models/data/<area>/): set it in the model "
                         "file" + (" (nw-street: use nw_street_ground_d)" if write else ""))
    own = Path(own)
    base = getattr(mod, "BASE_LAYERS", None) or getattr(mod, "SHARED", None) or own / "base"
    return own, Path(base)


def layer_file(mod, name: str, prefer: str = "own") -> Path:
    """models' layer `name`.json: from the preferred folder ("own" / "base") if it is there, else the other one."""
    own, base = layer_dirs(mod)
    first, second = (own, base) if prefer == "own" else (base, own)
    f = first / f"{name}.json"
    return f if f.exists() else second / f"{name}.json"


def ground_and_top(job: Job) -> tuple[float, float]:
    """Median ground height near the outline and the top of the building points (99.5th percentile)."""
    L = job.lidar
    xyz, cls = L["xyz"], L["cls"]
    lo, hi = job.outline.min(0) - 10, job.outline.max(0) + 10
    near = (xyz[:, 0] > lo[0]) & (xyz[:, 0] < hi[0]) & (xyz[:, 1] > lo[1]) & (xyz[:, 1] < hi[1])
    g = xyz[near & (cls == 2), 2]
    b = xyz[near & building_mask(xyz + job.origin, cls), 2]
    ground = float(np.median(g)) if len(g) else float(np.percentile(xyz[near, 2], 2))
    top = float(np.percentile(b, 99.5)) if len(b) else float(np.percentile(xyz[near, 2], 99.5))
    return ground, top


def metal_unavailable() -> bool:
    """Blender 4.4 on macOS probes Metal at startup, even for headless CPU renders."""
    if sys.platform != "darwin":
        return False
    import ctypes

    metal = ctypes.CDLL("/System/Library/Frameworks/Metal.framework/Metal")
    metal.MTLCreateSystemDefaultDevice.restype = ctypes.c_void_p
    return not metal.MTLCreateSystemDefaultDevice()


def blender() -> str:
    if metal_unavailable():
        raise SystemExit("No macOS Metal device visible. Blender cannot start here, even with P3D_DEVICE=CPU. "
                         "Use tools.render or tools.renderarea for a software preview.")
    for c in (os.environ.get("BLENDER"), "/Applications/Blender.app/Contents/MacOS/Blender", shutil.which("blender")):
        if c and Path(c).exists():
            return c
    raise SystemExit("Blender not found: set BLENDER=/path/to/blender")


def split_wide(im, path_stem: Path, width=1000, overlap=100) -> list[Path]:
    """Save an image as <stem>.jpg and, if wide, also as overlapping crops <stem>_1.jpg, _2.jpg ... for reading."""
    paths = [path_stem.with_suffix(".jpg")]
    im.save(paths[0], quality=92)
    w, h = im.size
    if w > width * 1.15:
        x, k = 0, 1
        while x < w - overlap:
            p = path_stem.parent / f"{path_stem.name}_{k}.jpg"
            im.crop((x, 0, min(w, x + width), h)).save(p, quality=92)
            paths.append(p)
            x += width - overlap
            k += 1
    return paths


def jobs() -> int:
    """Parallel workers for CPU-heavy loops and renders: P3D_JOBS, default 1 (set it high on the compute host)."""
    return max(1, int(os.environ.get("P3D_JOBS", "1")))


def render_shots(glb, shots_json, outdir, extra=(), parts=None) -> str:
    """Render the shots of shots_json with tools/blender_render.py in `parts` Blender processes side by side
    (default P3D_RENDER_JOBS, else jobs(); on CPU each gets an equal share of the threads; on one GPU a few
    processes keep it busy while the others load the scene). Returns the joined stdout."""
    import subprocess

    if metal_unavailable():
        from tools.software_preview import render
        print("Metal unavailable. Using software previews for geometry and base colour only.", flush=True)
        return render(glb, shots_json, outdir)
    n = parts or int(os.environ.get("P3D_RENDER_JOBS", 0)) or jobs()
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ)
    if n > 1:
        env.setdefault("P3D_THREADS", str(max(1, (os.cpu_count() or n) // n)))
    cmd = [blender(), "-b", "-P", str(root / "tools" / "blender_render.py"), "--", str(glb), str(shots_json), str(outdir), *extra]
    procs = [subprocess.Popen(cmd + (["--part", f"{i}/{n}"] if n > 1 else []), stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, env=env) for i in range(n)]
    return "".join(p.communicate()[0] for p in procs)

