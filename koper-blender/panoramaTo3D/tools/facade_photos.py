"""Private visual index of staged façade evidence, by edge and wall section."""

from __future__ import annotations

import json

import numpy as np
from PIL import Image, ImageDraw

from tools.render import photo_crop

WIDTH, HEIGHT, LABEL = 396, 264, 31


def _sections(edge):
    """Studio records [street, upper] visibility separately for each equal section."""
    start, end = np.array(edge["left"]), np.array(edge["right"])
    count = (
        edge.get("section_count")
        or max((len(v.get("sections", [])) for v in edge["views"]), default=0)
        or 1
    )
    for i in range(count):
        middle = start + (end - start) * ((i + 0.5) / count)
        yield i, count, middle, edge["length_m"] / count


def _rank(edge, index, middle, panos, level, used):
    ranked = []
    normal = (np.array(edge["right"]) - edge["left"])[::-1] * [1, -1]
    normal = normal / max(0.01, np.linalg.norm(normal))
    for view in edge["views"]:
        pid = view["id"]
        if pid not in panos:
            continue
        sections = view.get("sections")
        low, high = sections[index] if sections else (view["clear"], view["upper"])
        visible = low if level == "street" else high
        if not visible:
            continue
        delta = panos[pid].centre[:2] - middle
        distance = np.linalg.norm(delta)
        if distance < 0.6:
            continue
        cosine = max(0, normal @ delta / distance)
        scale = min(1.0, distance / 4) / (1 + distance / 23)
        score = visible * (0.15 + 0.85 * cosine) * scale
        if pid in used:
            score *= 0.64
        ranked.append((-score, pid, distance))
    return sorted(ranked)


def _crop(pano, middle, distance, span, ground, top, level):
    # At close range the eye-level and upper views need different pitch.
    height = max(3, top - ground)
    if level == "street":
        z = ground + min(2.4, height / 2)
        extent = max(10, span * 1.55)
    else:
        z = ground + height * 0.64
        extent = max(11, span * 1.65, height * 1.38)
    target = np.r_[middle, z]
    fov = np.degrees(2 * np.arctan2(extent / 2, np.hypot(distance, z - pano.centre[2])))
    fov = float(np.clip(fov, 16, 110))
    image = photo_crop(pano, pano.centre, target, fov, WIDTH, HEIGHT)
    # A nearby cached partial panorama can still be blank at this pitch.
    center = image[HEIGHT // 3 : 2 * HEIGHT // 3, WIDTH // 3 : 2 * WIDTH // 3]
    if np.mean(center.max(axis=2) > 5) < 0.35:
        return None
    return image, target.tolist(), fov


def write_index(job, edges, ground, top, out):
    """Never download imagery or include these inspection files in a model package."""
    dates = {p["pano_id"]: p.get("date") for p in job.job.get("panoramas", [])}
    poses = job.alignment["refined_poses"]
    frames, missing = [], []
    page = None
    for i, edge in enumerate(edges):
        for j, count, middle, span in _sections(edge):
            used = set()
            for level in ("street", "upper"):
                if level == "upper" and top - ground <= 5 and used:
                    continue
                choices = _rank(edge, j, middle, job.panos, level, used)
                for _, pid, distance in choices:
                    crop = _crop(
                        job.panos[pid], middle, distance, span, ground, top, level
                    )
                    if crop is None:
                        continue
                    image, target, fov = crop
                    used.add(pid)
                    n = len(frames)
                    if n % 9 == 0:
                        if page is not None:
                            page.save(out / frames[-1]["page"], quality=90)
                        filename = f"facade-{1 + n // 9:02}.jpg"
                        page = Image.new(
                            "RGB", (3 * WIDTH, 3 * (HEIGHT + LABEL)), (234, 237, 234)
                        )
                        draw = ImageDraw.Draw(page)
                    x, y = (n % 3) * WIDTH, ((n % 9) // 3) * (HEIGHT + LABEL)
                    approximate = (poses.get(pid, {}).get("fit") or {}).get(
                        "kept"
                    ) == "google_seed"
                    pose = "approximate" if approximate else "registered"
                    caption = (
                        f"Edge {i}    {j + 1}/{count}    {level}    {distance:.1f} m    {pose}\n"
                        f"{pid}    {dates.get(pid) or 'date unknown'}"
                    )
                    draw.multiline_text(
                        (x + 5, y + 2), caption, fill=(19, 43, 52), spacing=1
                    )
                    page.paste(Image.fromarray(image), (x, y + LABEL))
                    frames.append(
                        {
                            "page": filename,
                            "slot": n % 9 + 1,
                            "edge": i,
                            "section": j + 1,
                            "level": level,
                            "id": pid,
                            "date": dates.get(pid),
                            "pose": pose,
                            "target": target,
                            "fov": fov,
                        }
                    )
                    break
                else:
                    missing.append({"edge": i, "section": j + 1, "level": level})
    if page is not None:
        page.crop((0, 0, page.width, y + HEIGHT + LABEL)).save(
            out / filename, quality=90
        )
    report = {"frames": frames, "missing": missing}
    (out / "facades.json").write_text(json.dumps(report, indent=2))
    return report
