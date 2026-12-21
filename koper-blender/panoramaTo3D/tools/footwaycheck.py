"""Compare each sidewalk with the same patch in nearby calibrated panoramas."""

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
import trimesh
from p3d.area import Area
from p3d.variant_c.genc import region_material
from PIL import Image, ImageDraw
from shapely import LineString, Point, Polygon, STRtree, box, get_parts
from shapely.ops import polylabel

from tools.software_preview import preview, scene_meshes

W, H = 300, 210
TYPES = {
    "asphalt_path",
    "concrete",
    "paving",
    "concrete_pavers",
    "setts",
    "sett_paving",
    "stone_slabs",
    "stone_slabs_sawn",
}


def sample_patch(region, area):
    shape = Polygon(region["outline"], region.get("holes", [])).buffer(0)
    if shape.is_empty:
        return None
    if shape.geom_type == "MultiPolygon":
        shape = max(shape.geoms, key=lambda s: s.area)
    centre = polylabel(shape, tolerance=0.05)
    x, y = centre.x, -centre.y
    width = np.clip(centre.distance(shape.boundary) * 3, 1.4, 4.2)
    return centred_patch(x, y, width, area)


def transition_points(data, area):
    """Prioritise changes of finish, then mitres and stops inside the tile."""
    extent = box(area.lo[0], -area.hi[1], area.hi[0], -area.lo[1])
    regions = [
        r
        for r in data["regions"]
        if r.get("type") in TYPES | {"stone_band"} and r.get("use") != "under_building"
    ]
    shapes = [Polygon(r["outline"], r.get("holes") or []).buffer(0) for r in regions]
    index = STRtree(shapes)
    choices = []
    for i, shape in enumerate(shapes):
        for j in index.query(shape):
            if j <= i:
                continue
            a, b = regions[i], regions[j]
            if all(
                a.get(k) == b.get(k)
                for k in (
                    "type",
                    "ground_material",
                    "colour",
                    "course_deg",
                    "groove_mm",
                    "slab_m",
                )
            ):
                continue
            common = shape.boundary.intersection(shapes[j].boundary).intersection(
                extent
            )
            part = max(get_parts(common), key=lambda p: p.length, default=None)
            if part is not None and part.length >= 0.4:
                choices.append(
                    (
                        0 if region_material(a) != region_material(b) else 2,
                        -part.length,
                        f"{a['id']} / {b['id']}",
                        part.interpolate(0.5, normalized=True),
                    )
                )
    for line in data.get("lines", []):
        if line.get("type") != "stone_band" or len(line["line"]) < 2:
            continue
        path = LineString(line["line"]).simplify(0.025)
        for point in get_parts(path.boundary):
            choices.append((1, 0, "Stop " + line["id"], point))
        coords = np.array(path.coords)
        for i in range(1, len(coords) - 1):
            u, v = coords[i] - coords[i - 1], coords[i + 1] - coords[i]
            if u @ v < 0.98 * np.linalg.norm(u) * np.linalg.norm(v):
                choices.append((1, -1, "Bend " + line["id"], Point(coords[i])))
    picked = []
    interior = extent.buffer(-0.05)
    for _, _, name, p in sorted(choices, key=lambda c: c[:3]):
        if interior.contains(p) and all(p.distance(q) > 1.5 for q in picked):
            picked.append(p)
            yield name, p.x, -p.y
            if len(picked) == 8:
                break


def centred_patch(x, y, width, area):
    j, i = np.indices((H, W))
    xy = np.stack(
        [x + (i + 0.5 - W / 2) * width / W, y - (j + 0.5 - H / 2) * width / W], axis=-1
    )
    return np.dstack((xy, area.terrain(xy))), {
        "eye": [x, y, 50],
        "target": [x, y, 0],
        "ortho_scale": width,
        "size": [W, H],
    }


def project(pano, xyz, img):
    h, w = img.shape[:2]
    u, v, _ = pano.project(xyz, (w, h))
    patch = cv2.remap(
        img,
        (u - 0.5).astype("f"),
        (v - 0.5).astype("f"),
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_WRAP,
    )
    valid = patch.max(axis=2) > 5
    if valid.mean() > 0.75 and valid[H // 2, W // 2]:
        return Image.fromarray(patch)


def check(repo, key, out):
    base = repo / "out" / key
    area = Area(repo / json.loads((base / "manifest.json").read_text())["job"])
    poses = area.dir / "ground-check.json"
    checks = json.loads(poses.read_text()) if poses.exists() else {}
    ids = checks.get("render", area.panos.keys())
    cameras = [
        area.panos[k]
        for k in ids
        if k in area.panos and k not in checks.get("excluded", {})
    ]
    layers = repo / "models" / "data" / key / "surfaces.json"
    data = json.loads(layers.read_text())
    regions = data["regions"]
    glb = base / (key + ".glb")
    meshes = scene_meshes(trimesh.load_scene(glb, process=False))
    out.mkdir(parents=True, exist_ok=True)
    file = out / "footway-review.json"
    previous = json.loads(file.read_text()) if file.exists() else {}
    fingerprint = hashlib.sha256(layers.read_bytes() + glb.read_bytes()).hexdigest()
    old = (
        previous.get("regions", {})
        if previous.get("fingerprint") == fingerprint
        else {}
    )
    rows = {}
    samples = {}

    def add_sample(key_id, xyz, shot):
        def distance(p):
            return np.linalg.norm(p.centre[:2] - shot["target"][:2])

        nearby = sorted((p for p in cameras if 1.25 < distance(p) <= 20), key=distance)
        samples[key_id] = (xyz, preview(meshes, shot), nearby, [])

    for region in regions:
        if region["type"] not in TYPES and region.get("use") not in (
            "sidewalk",
            "footway",
        ):
            continue
        if region["id"].startswith("pit_ring"):
            continue
        sample = sample_patch(region, area)
        if not sample:
            continue
        xyz, shot = sample
        key_id = region["id"]
        rows[key_id] = {
            "material": region_material(region),
            "centre": shot["target"][:2],
            "views": [],
            "observed": "unknown",
            "note": "",
            "usable_views": 0,
        }
        add_sample(key_id, xyz, shot)
    transitions = {}
    if area.meta.get("studio_ground"):
        for i, (name, x, y) in enumerate(transition_points(data, area), 1):
            label = f"Edge {i}"
            transitions[label] = {"material": name, "centre": [x, y], "views": []}
            add_sample(label, *centred_patch(x, y, 3.6, area))
    sheet_rows = {**rows, **transitions}
    # Decode each large panorama at most once. Keep only the best two usable crops.
    for pano in cameras:
        img = None
        for xyz, _, nearby, crops in samples.values():
            if pano not in nearby:
                continue
            rank = nearby.index(pano)
            if len(crops) == 2 and rank > crops[-1][0]:
                continue
            if img is None:
                img = pano.image()
            patch = project(pano, xyz, img)
            if patch:
                crops.append((rank, pano.pano_id, patch))
                crops.sort()
                del crops[2:]
        del img
    sheet = Image.new("RGB", (W * 3, (H + 26) * max(1, len(sheet_rows))), "#19202d")
    draw = ImageDraw.Draw(sheet)
    for i, (name, row) in enumerate(sheet_rows.items()):
        y = i * (H + 26)
        _, model, _, crops = samples[name]
        sheet.paste(model, (0, y + 26))
        draw.text((6, y + 5), name + " / " + row["material"], fill="white")
        for j, (_, pid, photo) in enumerate(crops, 1):
            sheet.paste(photo, (j * W, y + 26))
            draw.text((j * W + 6, y + 5), pid, fill="white")
            row["views"].append(pid)
        if name in old and old[name]["views"] == row["views"]:
            for k in ("observed", "note", "usable_views"):
                row[k] = old[name].get(k, row[k])
    sheet.save(out / "footway-review.jpg", quality=93)
    file.write_text(
        json.dumps(
            {"fingerprint": fingerprint, "regions": rows, "transitions": transitions},
            indent=2,
        )
    )
    print(file, len(rows), "footway regions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key")
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    check(args.repo, args.key, args.out or args.repo / "out" / args.key)
