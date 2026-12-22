"""Conservation details fitted to the surfaces of an existing Koper recipe.

All dimensions in metres. Only fitted planes and authored openings determine
where a detail belongs. Materials, tool marks and profiles are estimates.
"""

from collections import defaultdict
from functools import lru_cache
from zlib import crc32

import numpy as np

from p3d import architecture, facade_materials, orient, zfight
from p3d import finishes as materials
from p3d import textures as tx
from p3d.kit import Wall


@lru_cache(maxsize=8)
def render_grain(level, seed):
    # Positive V points up. Periodic sampling keeps all mip seams continuous.
    n = (640, 320, 192, 96)[level]
    tile = 1.16
    grit = tx._periodic_noise(n, 0.34, seed)
    trowel = tx._periodic_noise(n, 1.78, seed + 7)
    pits = np.clip((-grit - 1.42) * 1.3, 0, 1)
    h = (0.21 * grit + 0.29 * trowel - 0.45 * pits) * 0.00115
    x = (np.roll(h, 1, 1) - np.roll(h, -1, 1)) * n / (2 * tile)
    y = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * n / (2 * tile)
    a = np.stack([x, y, np.ones_like(h)], axis=2)
    a /= np.linalg.norm(a, axis=2, keepdims=True)
    return tx._img(127.5 * (1 + a), jpeg=False), tile, 0.0032


def finishes(B, tags, seed):
    for slot, item in tags.items():
        if not B.f.get(slot) or slot not in B.materials:
            continue
        spec = B.materials[slot]
        tex = spec.get("texture")
        key = item["key"]
        if (
            spec.get("alpha", 1) < 1
            or spec["uv"] != "tile"
            or (tex is not None and tex.mode != "RGB")
        ):
            continue
        plaster = (
            key == "plaster" or key.startswith("plaster.")
        ) and key != "plaster.interior"
        stone = key in ("stone", "stone_wall", "stone_ashlar") or key.startswith(
            "stone."
        )
        wood = key.startswith("wood.")
        if not (plaster or stone or wood) or B.lod == 3:
            continue
        n = (288, 192, 128)[B.lod]
        salt = seed + sum(map(ord, slot))
        if plaster and tex is None:
            tex = facade_materials.render_plaster(spec["rgb"], n=n, seed=salt)
            spec["texture"] = tex
            if tuple(spec["tile"]) == (1, 1):
                spec["tile"] = (5.0, 5.0)
        if tex is None:
            v = tx._periodic_noise(n, 1.55, salt)
            grain = tx._periodic_noise(n, 0.42, salt + 1)
            if wood:
                x = np.arange(n)[None, :] / n
                v = 0.58 * v + 0.56 * np.sin(2 * np.pi * 27 * x + 0.94 * v)
            value = 1 + (0.044 if wood else 0.026) * v + 0.014 * grain
            holes = np.clip((-grain - 1.57) * 1.36, 0, 1)
            if stone:
                value -= 0.086 * holes
            h = 0.28 * v + 0.18 * grain - 0.74 * holes
            tex = tx._img(
                value[..., None] * np.array(spec["rgb"]),
                height=h,
                relief=0.0048 if stone else 0.0018,
            )
            spec["texture"] = tex
        if plaster and "height" in tex.info and not spec.get("detail_normal"):
            spec["rough"] = max(0.9, spec["rough"])
            B.detail_normal(slot, *render_grain(B.lod, seed % 6 + 520))


def edges(B, tags, features):
    """Use shared convex seams only. Ignore coplanar triangulation and valleys."""
    seams = defaultdict(list)
    for slot, item in tags.items():
        if item["key"] != "roof.clay_tile" or not B.f.get(slot):
            continue
        for tri in np.array(B.v[slot])[np.array(B.f[slot])]:
            n = np.cross(tri[1] - tri[0], tri[2] - tri[0])
            d = np.linalg.norm(n)
            if d < 0.24 or n[2] < 0.68 * d or n[2] > 0.9999 * d:
                continue
            for j in range(3):
                p, q, r = tri[j - 1], tri[j], tri[j - 2]
                if np.linalg.norm(q - p) < 1.12:
                    continue
                seams[tuple(sorted([tuple(p.round(3)), tuple(q.round(3))]))].append(
                    (p, q, r, n / d, slot)
                )
    for parts in seams.values():
        p, q, r, n, slot = parts[0]
        if len(parts) == 2 and "ridges" in features:
            if any(
                min(
                    np.linalg.norm(p - a) + np.linalg.norm(q - b),
                    np.linalg.norm(q - a) + np.linalg.norm(p - b),
                )
                < 0.32
                for a, b in B.ridge_segments
            ):
                continue
            u, v, t, h, _ = parts[1]
            if n @ h > 0.978 or n @ (t - p) > -0.04 or h @ (r - p) > -0.04:
                continue
            x, y = B.frame.to_frame(np.array([p, q]) - [0, 0, 0.034])
            architecture.ridge(B, slot, x, y, radius=0.091, pitch=0.357)
            yield slot
        if (
            "eaves" not in features
            or len(parts) != 1
            or abs(q[2] - p[2]) > 0.06
            or r[2] < p[2] + 0.12
        ):
            continue
        along = q - p
        length = np.linalg.norm(along)
        along /= length
        out = np.cross(along, [0, 0, 1])
        out /= np.linalg.norm(out)
        if out @ (r - p) > 0:
            out *= -1
        if n @ out < 0.125:
            continue
        # The exposed return under the first course, and the raised pan ends.
        u, v = p + 0.017 * out, q + 0.017 * out
        down = np.array([0, 0, -0.055])
        B.poly3_out(slot, [u, v, v + down, u + down], out)
        B.poly3_out(slot, [p, q, v, u], [0, 0, 1])
        if B.lod != 0:
            yield slot
            continue
        pitch = 0.214
        span = length - 0.09
        for t in np.arange(0.137, span, pitch):
            base = p + along * t + out * 0.045
            a = np.linspace(0, np.pi, 7)
            offsets = np.cos(a[:, None]) * along + np.sin(a[:, None]) * [0, 0, 1]
            lip = base + 0.074 * offsets
            back = lip - 0.202 * out + [0, 0, 0.202 * (n @ out) / n[2]]
            inner = base + 0.057 * offsets
            for j in range(6):
                B.poly3_out(
                    slot,
                    [lip[j], lip[j + 1], back[j + 1], back[j]],
                    offsets[j] + offsets[j + 1],
                )
                B.poly3_out(slot, [inner[j], inner[j + 1], lip[j + 1], lip[j]], out)
        yield slot


def fittings(B, tags):
    """Rebate strips, beading and fastening plates on the actual joinery faces."""
    for slot, item in tags.items():
        if not B.f.get(slot):
            continue
        key = item["key"]
        if not (
            key.startswith("frame.")
            or slot
            in (
                "pipe",
                "drain",
                "shutter",
                "joinery",
                "frame_white",
                "frame",
                "door",
                "door_brown",
                "gate",
            )
        ):
            continue
        v = np.asarray(B.v[slot])
        faces = np.asarray(B.f[slot])
        # All Wall.rect faces have their own four vertices. Ignore curved and split geometry.
        idx = np.where(
            (faces[:, 1] == faces[:, 0] + 1)
            & (faces[:, 2] == faces[:, 0] + 2)
            & (faces[:, 0] + 3 < len(v))
        )[0]
        used = set()
        for i in idx:
            j = faces[i, 0]
            if i + 1 >= len(faces) or tuple(faces[i + 1]) != (j, j + 2, j + 3):
                continue
            p, q, r, t = v[j : j + 4]
            d = q - p
            h = t - p
            L = np.linalg.norm(d)
            if (
                abs(d[2]) > 0.0001
                or np.linalg.norm(h[:2]) > 0.0001
                or h[2] < 0.36
                or L < 0.034
                or L > 1.8
            ):
                continue
            if np.linalg.norm(q + h - r) > 0.0001:
                continue
            z, Z = p[2], t[2]
            f = tuple(np.round([*p, z, Z, L], 3))
            if f in used:
                continue
            used.add(f)
            w = Wall(B, *B.frame.to_frame(np.array([p, q]))[:, :2])
            if L < 0.152:
                if slot in ("pipe", "drain") and Z - z > 1.25:
                    for m in np.arange(z + 0.27, Z - 0.14, 1.72):
                        architecture.profiled(
                            w,
                            slot,
                            -0.009,
                            L + 0.009,
                            m,
                            m + 0.046,
                            -0.016,
                            0.005,
                            0.003,
                            "LRtu",
                        )
                        yield slot
                elif (
                    0.041 <= L <= 0.095
                    and Z - z < 3.6
                    and (slot.startswith("frame") or key.startswith("frame."))
                ):
                    w.box(slot, 0.006, 0.017, z + 0.012, Z - 0.012, -0.009, 0, "fLRtu")
                    if B.lod == 0 and L > 0.048 and Z - z > 0.8:
                        a = z + min(0.98, 0.48 * (Z - z))
                        architecture.profiled(
                            w,
                            slot,
                            L * 0.52,
                            L * 0.52 + 0.022,
                            a - 0.051,
                            a + 0.051,
                            -0.017,
                            0,
                            0.002,
                            "LRtu",
                        )
                        w.box(
                            slot,
                            L * 0.52 + 0.004,
                            L * 0.52 + 0.017,
                            a - 0.014,
                            a + 0.014,
                            -0.041,
                            -0.015,
                            "fLRtu",
                        )
                    yield slot
            elif (
                L > 0.235
                and 0.6 < Z - z < 3.42
                and (
                    slot
                    in (
                        "shutter",
                        "joinery",
                        "gate",
                        "door_brown",
                        "door",
                        "oak",
                        "wood",
                    )
                    or key == "wood.door"
                )
            ):
                for x in (0.064, L - 0.064):
                    architecture.profiled(
                        w,
                        slot,
                        x - 0.021,
                        x + 0.021,
                        z + 0.021,
                        Z - 0.021,
                        -0.015,
                        0,
                        0.003,
                        "LRtu",
                    )
                if B.lod == 0:
                    for m in (z + 0.136, Z - 0.136):
                        architecture.profiled(
                            w,
                            slot,
                            0.09,
                            L - 0.09,
                            m - 0.028,
                            m + 0.028,
                            -0.017,
                            0,
                            0.004,
                            "LRtu",
                        )
                yield slot


FEATURES = frozenset(("eaves", "ridges", "fittings"))


def apply(builder, recipe):
    """Enrich a completed building only once. Never cut into an authored face."""
    if hasattr(builder, "detail_report"):
        return builder.detail_report
    result = {"mode": "automatic", "added_triangles": 0, "omitted_groups": 0}
    builder.detail_report = result
    # Earlier reviewed recipes already include their own refine and seam passes.
    callback = getattr(recipe, "postprocess_geometry", None)
    if getattr(callback, "__module__", "") == "models.seams" and hasattr(
        recipe, "_refine"
    ):
        result["mode"] = "recipe"
        return result
    features = set(getattr(recipe, "DETAIL_FEATURES", FEATURES))
    if features - FEATURES:
        raise ValueError(f"Unknown DETAIL_FEATURES: {features - FEATURES}")
    tags = {
        name: item["koper"]
        for name, item in materials.slots(
            builder, getattr(recipe, "MATERIAL_TAGS", {})
        ).items()
    }
    finishes(builder, tags, crc32(str(recipe.ID).encode()))
    if builder.lod > 1:
        return result
    # Keep optional trim in indivisible groups. Drop a whole fitting or roof
    # course when it would flicker or be wound into an adjacent piece.
    groups = defaultdict(list)
    starts = builder.stats()
    for generate in (
        edges(builder, tags, features),
        fittings(builder, tags) if "fittings" in features else (),
    ):
        for slot in generate:
            end = len(builder.f[slot])
            if end > starts[slot]:
                groups[slot].append((starts[slot], end))
                starts[slot] = end
    if not groups:
        return result
    clashes = {j for pair in zfight.find_overlaps(builder) for j in pair["tris"]}
    suspect = {}
    orient.inward_builder(builder, skip=("render_room",), face_indices=suspect)
    offset = 0
    for slot, faces in builder.f.items():
        drops = set()
        bad = set(suspect.get(slot, ()))
        for start, end in groups.get(slot, ()):
            if any(j in bad or j + offset in clashes for j in range(start, end)):
                drops.update(range(start, end))
                result["omitted_groups"] += 1
            else:
                result["added_triangles"] += end - start
        if drops:
            builder.f[slot] = [face for i, face in enumerate(faces) if i not in drops]
        offset += len(faces)
    return result


def repair_winding(builder):
    """Keep a winding correction only when an independent recheck improves it.

    No vertex positions, opening records or UVs change. Intentional inward
    surfaces behind panes are excluded from both checks.
    """
    skip = ("render_room",)
    suspect = {}
    initial = orient.inward_builder(builder, skip=skip, face_indices=suspect)
    if not initial["inward"]:
        return initial

    def reverse_faces():
        for slot, indices in suspect.items():
            for i in indices:
                builder.f[slot][i] = tuple(reversed(builder.f[slot][i]))

    reverse_faces()
    checked = orient.inward_builder(builder, skip=skip)
    if checked["inward"] >= initial["inward"]:
        reverse_faces()
        return initial
    builder.detail_report["reoriented"] = initial["inward"]
    return checked
