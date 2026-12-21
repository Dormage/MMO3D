"""Numerical G1 for Studio tiles. Run once in a fresh process with a shared survey grid."""

from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
import argparse
import hashlib
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from tools import groundedit as ge
from p3d.frame import Frame
from p3d.area import Area
import cv2
import numpy as np


def stats(samples, minimum):
    reliable = [d for d, resp, *_ in samples if resp >= ge.RELIABLE_RESP]
    med, p90 = np.percentile(reliable, [50, 90]).tolist() if reliable else (None, None)
    enough = len(reliable) >= max(minimum, ge.RELIABLE_SHARE * len(samples))
    passed = enough and med <= 12 and p90 <= 35
    return dict(
        total=len(samples), reliable=len(reliable), median_cm=med, p90_cm=p90, enough=enough, passed=passed
    )


def adaptive_support(local, origin):
    """Small patches can repeat the same strip or the same camera error."""
    reliable = [s for s in local if s[1] >= ge.RELIABLE_RESP]
    cells = {
        (math.floor((x - origin[0]) / 5), math.floor((y - origin[1]) / 5))
        for d, _, x, y, pair in reliable
        if d <= 12
    }
    pairs = {s[-1] for s in reliable}
    independent = any(set(a).isdisjoint(b) for a, b in combinations(pairs, 2))
    # No single pair should carry the agreement decision.
    stable = independent and all(stats([s for s in local if s[-1] != pair], 5)["passed"] for pair in pairs)
    return dict(
        cells=len(cells),
        pairs=len(pairs),
        independent=independent,
        stable=stable,
        passed=len(cells) >= 6 and stable,
    )


def consistent(scope):
    return scope["median_cm"] is None or (scope["median_cm"] <= 12 and scope["p90_cm"] <= 35)


def signature(E, pid):
    p = E.panos[pid]
    image = p.path.resolve()
    stat = image.stat()
    key = [
        pid,
        p.centre.tolist(),
        p.R.tolist(),
        p.warp,
        E.meta.get(pid),
        E.windows[pid],
        str(image),
        stat.st_size,
        stat.st_mtime_ns,
    ]
    digest = hashlib.sha256(json.dumps(key, sort_keys=True).encode())
    sidecar = image.with_suffix(".json")
    if sidecar.exists():
        digest.update(sidecar.read_bytes())
    return digest.hexdigest()[:32]


class SurveyCheck:
    def __init__(self, E, cache, tile):
        self.E = E
        self.cache = cache
        self.tile = tile
        self.keys = {pid: signature(E, pid) for pid in E.windows}
        self.proj = {}
        self.samples = {}
        self.report = dict(projected=0, reused=0, pairs_reused=0)

    def project(self, pid):
        path = self.cache / (self.keys[pid] + ".npz")
        if path.exists():
            with np.load(path) as data:
                return data["gray"].astype(np.float32), data["valid"], True
        rgba, r = self.E.project(pid, self.E.pose_of({}, pid))
        gray = cv2.cvtColor(rgba[..., :3], cv2.COLOR_RGB2GRAY)
        valid = (rgba[..., 3] > 0) & (r < 14)
        if signature(self.E, pid) != self.keys[pid]:
            raise RuntimeError("Panorama changed during G1. Retry with the updated capture.")
        tmp = path.with_suffix(".tmp.npz")
        np.savez(tmp, gray=gray, valid=valid)
        tmp.replace(path)
        return gray.astype(np.float32), valid, False

    def measure(self, ids, patch_m=3.0):
        E = self.E
        k = round(patch_m / E.G.px)
        win = cv2.createHanningWindow((k, k), cv2.CV_32F)
        samples_by_pair = self.samples.setdefault(patch_m, {})
        pairs = [
            (a, b)
            for a, b in combinations(sorted(ids), 2)
            if math.dist(E.panos[a].centre[:2], E.panos[b].centre[:2]) <= 25
        ]
        todo = {}
        for a, b in pairs:
            if (a, b) in samples_by_pair:
                continue
            path = self.cache / (self.keys[a] + "-" + self.keys[b] + f"-{k}.json")
            if path.exists():
                samples_by_pair[a, b] = json.loads(path.read_text())
                self.report["pairs_reused"] += 1
            else:
                todo[a, b] = path
        missing = sorted({pid for pair in todo for pid in pair} - self.proj.keys())
        if missing:
            print(f"G1 · {len(missing)} camera projections to load or compute · 14 m radius")
            if any(not (self.cache / (self.keys[p] + ".npz")).exists() for p in missing):
                ge.objects(E.area)
                E.bmask()
                E.terrain()
            with ThreadPoolExecutor(max_workers=3) as pool:
                for pid, (gray, valid, hit) in zip(missing, pool.map(self.project, missing)):
                    self.proj[pid] = gray, valid
                    self.report["reused" if hit else "projected"] += 1
        for (a, b), path in todo.items():
            samples = [
                (math.hypot(*shift) * 100, resp, x, -y)
                for shift, resp, (x, y) in ge.pair_samples(E, a, b, self.proj, win, patch_m / 2)
                if math.isfinite(resp) and all(map(math.isfinite, shift))
            ]
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(samples))
            tmp.replace(path)
            samples_by_pair[a, b] = samples
        x, y, X, Y = self.tile
        survey = [
            (*s, pair)
            for pair in pairs
            for s in samples_by_pair[pair]
            if x - 35 <= s[2] < X + 35 and y - 35 <= s[3] < Y + 35
        ]
        local = [s for s in survey if x <= s[2] < X and y <= s[3] < Y]
        if patch_m == 1.5:
            support = adaptive_support(local, (x, y))
            tile = stats(local, 10)
            tile["support"] = support
            tile["passed"] &= support["passed"]
        else:
            tile = stats(local, 1)
        return tile, stats(survey, ge.RELIABLE_MIN)

    def check(self, verified):
        x, y, X, Y = self.tile
        invalid = {}
        for row in ge.height_report(self.E, {}):
            if row["step"] > ge.FOOT_SHARE:
                invalid[row["pid"]] = "step"
            elif not math.isfinite(row["dev"]) or abs(row["dev"]) > ge.RIG_TOL:
                invalid[row["pid"]] = "height"
        usable = set(self.keys) - invalid.keys()

        def distance(pid):
            e, n = self.E.panos[pid].centre[:2]
            return math.hypot(max(0, x - e, e - X), max(0, y - n, n - Y))

        local = {pid for pid in usable if distance(pid) < 14}
        context = {pid for pid in usable if distance(pid) <= 35}
        print(
            f"G1 · {len(local)} local cameras · {len(local & verified)} verified · {len(invalid)} excluded for height or steps"
        )
        self.report.update(
            excluded=invalid, local_cameras=len(local), verified=len(local & verified), excluded_count=len(invalid)
        )
        # Decide the sets by distance and prior calibration, never drop high-residual pairs.
        selected = set()
        self.report["patch_m"] = 3.0
        for candidates in (verified & context, context):
            near = local & candidates
            if len(near) < 2:
                continue
            selected = near
            tile, survey = self.measure(near)
            nearby_agrees = consistent(tile) and consistent(survey)
            if tile["passed"] and not survey["enough"] and near != candidates:
                print("G1 · Local overlap needs more survey samples, checking surrounding cameras")
                selected = candidates
                tile, survey = self.measure(selected)
            if candidates <= verified:
                self.report["verified_only"] = dict(tile=tile, survey=survey)
                # Refine sampling only for a shortage of verified observations.
                # Never mix scales or use the smaller grid to dismiss disagreement.
                if (
                    len(near) >= 4
                    and nearby_agrees
                    and survey["reliable"] < ge.RELIABLE_MIN
                    and consistent(tile)
                    and consistent(survey)
                ):
                    print("G1 · Checking 1.5 m patches with independent verified cameras")
                    fine, wide = self.measure(candidates, patch_m=1.5)
                    self.report["adaptive"] = dict(tile=fine, survey=wide)
                    if fine["passed"] and wide["passed"]:
                        tile, survey, selected = fine, wide, candidates
                        self.report["patch_m"] = 1.5
                        break
            if tile["enough"] and (not tile["passed"] or survey["enough"]):
                break
        if not selected:
            tile, survey = stats([], 1), stats([], ge.RELIABLE_MIN)
        if not tile["enough"]:
            reason = (
                "Insufficient reliable overlap inside this tile. Add overlapping nearby views and recalibrate."
            )
        elif not tile["passed"]:
            reason = "Local views disagree. Review camera positions and rig heights, then recalibrate."
        elif not survey["enough"]:
            reason = "Insufficient survey overlap. Add overlapping panoramas and recalibrate."
        elif not survey["passed"]:
            reason = "Survey views disagree. Review camera positions and rig heights, then recalibrate."
        else:
            reason = ""
        # Context observations can substantiate the survey, but cannot paint this tile.
        self.report.update(
            tile=tile,
            survey=survey,
            selected=sorted(selected),
            render=sorted(selected & local),
            context_cameras=len(selected - local),
            passed=not reason,
            reason=reason,
        )
        return self.report


def stage_report(job, panos, report, *, force_g1=False):
    """Preserve the measured verdict, even when the operator elects to proceed."""
    forced = force_g1 and not report["passed"] and len(report["render"]) >= 2
    if forced:
        report = dict(report, forced=True)
    (job / "ground-check.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    if report["passed"] or forced:
        out = ge.ROOT / "out" / "groundview" / job.name
        out.mkdir(parents=True, exist_ok=True)
        control = dict(
            panos={pid: {"on": pid in report["render"]} for pid in panos},
            strokes=[],
            default_max_r=14,
            terrain=ge.DEFAULT_TERRAIN,
        )
        (out / "control.json").write_text(json.dumps(control, indent=2))


def main(job, root, *, force_g1=False):
    source, area = Area(job), Area(root)
    shift = source.origin - area.origin
    area.panos = {
        pid: ge.Pano(pid, np.round(p.centre + shift, 8), p.R, p.path, p.warp) for pid, p in source.panos.items()
    }
    lo, hi = source.lo + shift[:2], source.hi + shift[:2]
    mod = SimpleNamespace(
        AREA=job,
        FRAME=Frame([0, 0], [1, 0]),
        LAYERS=job / "layers",
        EXTENT=(area.lo[0], area.hi[0], -area.hi[1], -area.lo[1]),
    )
    checks = job / "camera_checks.json"
    rows = json.loads(checks.read_text())["cameras"] if checks.exists() else {}
    verified = {pid for pid, v in rows.items() if v["verified"] and v["height_ok"]}
    with TemporaryDirectory(dir=root) as tmp:
        E = ge.Editor(mod, px=0.05, far=14, context=15, survey=area, out=Path(tmp))
        # Share smoothed terrain only. Per-pose visibility is included in the projection cache.
        E.cache = Path(tmp)
        check = SurveyCheck(E, root, [*lo, *hi])
        report = check.check(verified)
        if any(signature(E, pid) != check.keys[pid] for pid in report["selected"]):
            raise RuntimeError("Ground images changed during validation. Retry this tile.")
    stage_report(job, area.panos, report, force_g1=force_g1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("--force-g1", action="store_true", help="Stage usable local views even if numerical alignment failed")
    main(**vars(parser.parse_args()))
