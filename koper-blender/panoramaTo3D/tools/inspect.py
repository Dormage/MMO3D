"""First look at a job folder, before any model exists.

    uv run python -m tools.inspect <job folder> [--frame ox oy ux uy]

Prints the job summary, a suggested building frame, the outline and panorama coverage in that frame, and
writes out/inspect/<job>/heightmap.png (lidar heights in the frame, 5 m grid, panoramas as dots).
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from p3d.building_points import building_mask  # noqa: E402
from p3d.data import Job  # noqa: E402
from p3d.frame import Frame, suggest_frame  # noqa: E402

from tools.common import ROOT, ground_and_top  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("job")
    ap.add_argument("--frame", nargs=4, type=float, metavar=("OX", "OY", "UX", "UY"))
    args = ap.parse_args(argv)
    job = Job(args.job)
    out = ROOT / "out" / "inspect" / Path(args.job).resolve().name
    out.mkdir(parents=True, exist_ok=True)
    L = job.lidar
    frame = Frame(args.frame[:2], args.frame[2:]) if args.frame else suggest_frame(job.outline)
    ground, top = ground_and_top(job)
    dates = {p["pano_id"]: p.get("date") for p in job.job.get("panoramas", [])}
    print(f"job {job.job.get('building')} region {job.job.get('region')}: {len(job.panos)} panoramas with poses, "
          f"dates {dict(Counter(dates.get(pid) or 'unknown' for pid in job.panos))}")
    print(f"lidar {len(L['xyz'])} points, classes {dict(sorted(Counter(L['cls'].tolist()).items()))}")
    print(f"ground near the building z = {ground:.2f}, top of building points z = {top:.2f}")
    al = job.alignment.get("distance_to_lidar_after_m")
    if al:
        print(f"pose alignment: photo points to lidar median {al['median']} m, p90 {al['p90']} m")
    print(f"\nsuggested frame:  Frame({frame.o.tolist()}, {frame.u.tolist()})   (a along the longest outline edge, b inward)")
    ring = frame.to_frame(np.c_[job.outline, np.zeros(len(job.outline))])[:, :2]
    print("outline in the frame (a, b):")
    for k, (p, q) in enumerate(zip(ring[:-1], ring[1:])):
        print(f"  {k:2d}: ({p[0]:7.2f}, {p[1]:7.2f}) -> ({q[0]:7.2f}, {q[1]:7.2f})  length {np.linalg.norm(q - p):5.1f} m")
    # panorama coverage per outline edge
    C = np.array([frame.to_frame(p.centre)[:2] for p in job.panos.values()]).reshape(-1, 2)
    ctr = ring[:-1].mean(0)
    print("Candidate viewpoints per edge within 80 m. These counts include obstructed views.")
    if (ROOT / "facade_views.json").is_file():
        print("Read facade_views.json for sight lines and verify each camera against the photos.")
    for k, (p, q) in enumerate(zip(ring[:-1], ring[1:])):
        e = q - p
        Ln = np.linalg.norm(e)
        if Ln < 2:
            continue
        n = np.array([e[1], -e[0]]) / Ln
        mid = (p + q) / 2
        if np.dot(n, mid - ctr) < 0:
            n = -n
        v = C - mid
        d = v @ n
        ok = (d > 1) & (np.linalg.norm(v, axis=1) < 80) & (np.abs(v @ (e / Ln)) < Ln / 2 + d)
        print(f"  {k:2d}: {ok.sum():3d} panoramas" + (f", nearest {d[ok].min():5.1f} m" if ok.any() else "  <- not seen"))
    # height map in the frame
    P = frame.to_frame(L["xyz"])
    res = 0.25
    lo = P[:, :2].min(0)
    ij = ((P[:, :2] - lo) / res).astype(int)
    shp = ij.max(0) + 1
    dsm = np.full(shp, np.nan)
    order = np.argsort(P[:, 2])
    dsm[ij[order, 0], ij[order, 1]] = P[order, 2]
    fig, ax = plt.subplots(figsize=(20, 20 * shp[1] / shp[0] + 1))
    im = ax.imshow(dsm.T, extent=[lo[0], lo[0] + shp[0] * res, lo[1] + shp[1] * res, lo[1]], cmap="turbo",
                   vmin=ground - 0.3, vmax=top, interpolation="nearest")
    plt.colorbar(im, ax=ax, shrink=0.5, label="z (m)")
    ax.plot(ring[:, 0], ring[:, 1], "w-", lw=1.2)
    for k, (p, q) in enumerate(zip(ring[:-1], ring[1:])):
        ax.text(*(p + q) / 2, str(k), color="white", fontsize=11, weight="bold")
    ax.plot(C[:, 0], C[:, 1], "o", color="magenta", ms=4)
    ax.set_xticks(np.arange(np.floor(lo[0] / 5) * 5, lo[0] + shp[0] * res, 5))
    ax.set_yticks(np.arange(np.floor(lo[1] / 5) * 5, lo[1] + shp[1] * res, 5))
    ax.tick_params(labelsize=7)
    ax.grid(True, color="k", lw=0.3, alpha=0.5)
    ax.set_xlabel("a (m)")
    ax.set_ylabel("b (m), pointing into the building")
    ax.set_xlim(lo[0], lo[0] + shp[0] * res)
    ax.set_ylim(lo[1] + shp[1] * res, lo[1])
    plt.tight_layout()
    plt.savefig(out / "heightmap.png", dpi=70)
    bz = P[building_mask(L["xyz"] + job.origin, L["cls"]), 2]
    h, e = np.histogram(bz, bins=np.arange(np.floor(ground), np.ceil(top) + 0.5, 0.25))
    peaks = [i for i in range(1, len(h) - 1) if h[i] >= h[i - 1] and h[i] >= h[i + 1] and h[i] > 0.04 * h.max()]
    print("building-point height peaks (roof and terrace levels):", ", ".join(f"{e[i]:.2f}:{h[i]}" for i in peaks))
    print(f"\nwrote {out / 'heightmap.png'}")
    context = ROOT / "facade_context.json"
    views = ROOT / "facade_views.json"
    if job.panos and context.exists() and views.exists():
        meta = json.loads(context.read_text())
        if (str(job.job.get("building")) == str(meta["id"])
                and np.allclose(meta["origin_e_n_h"], job.origin, atol=.01, rtol=0)):
            from tools.facade_photos import write_index

            roof = meta.get("roof") or top
            data = write_index(job, json.loads(views.read_text()), ground, roof, out)
            frames = data["frames"]
            photos = {v["id"] for v in frames}
            pages = sorted({v["page"] for v in frames})
            print(f"Private facade index in {out / 'facades.json'}")
            print(f"{len(frames)} crops from {len(photos)} cameras. Review", *pages)
            print(f"{len(data['missing'])} street or upper views missing. Check alternate angles before inferring.")


if __name__ == "__main__":
    main()
