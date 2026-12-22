"""Generate reproducible LOD0 survey-frame review cameras and lighting checks.

Run after tools.build with a model output directory. With --prepare only write shots.json.
"""

import argparse
import json
from pathlib import Path

import numpy as np


def shots(folder):
    manifest = json.loads((folder / "manifest.json").read_text())
    openings = json.loads((folder / "openings.json").read_text())
    lo, hi = np.array(manifest["bbox_local_xyz"])
    centre = (lo + hi) / 2
    span = np.linalg.norm(hi - lo)
    views = []

    def add(name, eye, target, fov=55, light="day"):
        views.append(
            {
                "name": name,
                "eye": eye.tolist(),
                "target": target.tolist(),
                "fov_deg": fov,
                "size": [960, 640],
                "lighting": light,
            }
        )

    normal = np.array([0.0, -1.0, 0.0])
    for name, kinds in [
        ("window", ("window",)),
        ("entrance", ("door", "shopfront", "arch")),
        ("balcony", ("loggia", "balcony")),
    ]:
        for op in openings:
            if op.get("kind") not in kinds or not op.get("p0") or not op.get("p1"):
                continue
            left, right = np.asarray([op["p0"], op["p1"]], dtype=float)
            along = (right - left) * [1, 1, 0]
            width = np.linalg.norm(along)
            if width < 0.1:
                continue
            along /= width
            out = np.cross(along, [0, 0, 1])
            target = (left + right) / 2
            distance = max(3.2, 1.8 * abs(right[2] - left[2]), 1.4 * width)
            add(name, target + out * distance + along * distance * 0.35, target)
            if name == "window":
                normal = out
            break
    eye = centre + normal * span * 0.94
    eye[2] = lo[2] + 2.0
    add("roof", centre + [0.12 * span, -0.25 * span, span], centre, 62)
    for lighting in ["day", "morning", "overcast", "golden", "night", "clay"]:
        add("street_" + lighting, eye, centre, 64, lighting)
    return views


def geometry_sheet(folder):
    """Always provide a quick visual check, even on workers without Blender."""
    import trimesh
    from PIL import Image, ImageDraw

    from tools.software_preview import preview, scene_meshes

    meshes = scene_meshes(trimesh.load_scene(folder / "lod0.glb"))
    views = [s for s in shots(folder) if s["lighting"] == "day"]
    street = views[-1]
    eye = np.array(street["eye"])
    centre = np.array(street["target"])
    rear = centre - (eye - centre)
    rear[2] += np.linalg.norm(eye - centre) * 0.22
    views.insert(0, {**street, "name": "rear", "eye": rear})
    views.insert(0, views.pop())
    if len(views) % 2:
        offset = eye - centre
        side = np.cross(offset, [0.0, 0.0, 1.0])
        corner = centre + 0.82 * offset + 0.76 * side
        corner[2] = centre[2] + 0.45 * np.linalg.norm(offset)
        views.append({**street, "name": "corner", "eye": corner})
    tile = (444, 296)
    sheet = Image.new(
        "RGB", (tile[0] * 2, (tile[1] + 24) * ((len(views) + 1) // 2)), "#20282f"
    )
    draw = ImageDraw.Draw(sheet)
    for index, shot in enumerate(views):
        x, y = index % 2 * tile[0], index // 2 * (tile[1] + 24)
        draw.text(
            (x + 6, y + 5), shot["name"].replace("_day", "").title(), fill="white"
        )
        sheet.paste(preview(meshes, {**shot, "size": tile}), (x, y + 24))
    sheet.save(folder / "geometry-review.jpg", quality=92)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    folder = args.folder.resolve()
    out = folder / "review"
    out.mkdir(exist_ok=True)
    job = out / "shots.json"
    job.write_text(json.dumps(shots(folder), indent=2))
    if not args.prepare:
        from tools.common import metal_unavailable, render_shots

        if metal_unavailable():
            # Software preview has no lighting model. Only render distinct viewpoints.
            unique = [s for s in shots(folder) if s["lighting"] == "day"]
            job = out / "software.json"
            job.write_text(json.dumps(unique, indent=2))
            out = out / "software"
            out.mkdir(exist_ok=True)
        print(render_shots(folder / "lod0.glb", job, out, parts=1))


if __name__ == "__main__":
    main()
