"""Portable building material slots and tangent frames for the GLB renderer."""

from __future__ import annotations

import re

import numpy as np

from .semantics import fallback

# A key describes a replaceable finish. Keep function and evidence separate.
DEFAULTS = {
    "glass": ("glass.window", "window"),
    "shop_glass": ("glass.shopfront", "shopfront"),
    "glass_curtain": ("glass.window", "window"),
    "glass_rail": ("glass.railing", "balustrade"),
    "loggia_glass": ("glass.window", "loggia"),
    "frame": ("frame.painted", "window_frame"),
    "roof_tile": ("roof.clay_tile", "roof"),
    "membrane": ("roof.membrane", "roof"),
    "streaks": ("weather.runoff", "overlay"),
    "dark": ("unknown", "shadow"),
    "tiles": ("roof.clay_tile", "roof"),
    "clay": ("roof.clay_tile", "roof"),
    "shutter": ("wood.painted", "shutter"),
    "pipe": ("metal.sheet", "downpipe"),
    "wood": ("wood.natural", "joinery"),
    "stone": ("stone", "masonry"),
    **{name: ("plaster.painted", "facade")
       for name in ("plaster", "plaster_dark", "plaster_warm", "plaster_in")},
}


def slots(builder, overrides):
    table = {}
    for name, faces in builder.f.items():
        if not faces:
            continue
        spec = builder.materials.get(name, {})
        sem = spec.get("sem") or fallback(name)
        surface = sem["surface"]
        key, component = DEFAULTS.get(
            name, (surface if surface != "other" else "unknown", name)
        )
        fields = {**builder.finishes.get(name, {}), **overrides.get(name, {})}
        unknown = set(fields) - {
            "key",
            "component",
            "finish",
            "condition",
            "evidence",
            "variant",
        }
        if unknown:
            raise ValueError(f"{name}: unsupported finish fields {unknown}")
        tag = {
            "key": key,
            "component": component,
            "finish": "unspecified",
            "condition": "unspecified",
            "evidence": "inferred" if key != "unknown" else "unknown",
        }
        tag.update(fields)
        if not re.fullmatch(r"[a-z0-9_]+(?:\.[a-z0-9_]+)*", tag["key"]):
            raise ValueError(f"{name}: invalid material key {tag['key']!r}")
        if tag["evidence"] not in ("observed", "inferred", "unknown"):
            raise ValueError(f"{name}: invalid material evidence")
        uv = spec.get("uv", "tile")
        scale = list(spec.get("tile", (1, 1)))
        if uv == "planar":
            scale = list(spec["box"][2:])
        elif uv == "tile_u":
            scale[1] = None
        elif uv == "fit":
            scale = [None, None]
        tag.update(
            slot=name,
            uv=uv,
            tile_m=scale,
            tint_srgb=list(map(int, spec.get("rgb", (200, 0, 200)))),
        )
        if name in builder.height_maps:
            tag["relief_m"] = builder.height_maps[name]["relief_m"]
            if "detail_normal" in spec:
                image, tile_m, depth_m = spec["detail_normal"]
                tag["normal_detail"] = {
                    "uv": 1,
                    "tile_m": tile_m,
                    "depth_m": depth_m,
                    "pixels": list(image.size),
                }
        table[name] = {
            **sem,
            "source": "builder" if spec.get("sem") else "fallback",
            "koper": tag,
        }
    return table


def shading(mesh, uv):
    """Flat polygon islands in glTF coordinates. Handle mirrored and collapsed UVs."""
    f = mesh.faces
    edges = mesh.vertices[f[:, 1:]] - mesh.vertices[f[:, :1]]
    uv = uv * [1, -1]  # trimesh flips V on export
    a, b = (uv[f[:, 1:]] - uv[f[:, :1]]).transpose(1, 0, 2)
    det = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    sign = np.sign(det)[:, None]
    e, g = edges.transpose(1, 0, 2)

    def accumulate(v):
        result = np.zeros_like(mesh.vertices)
        for corner in f.T:
            np.add.at(result, corner, v)
        return result

    def unit(v, default):
        length = np.linalg.norm(v, axis=1, keepdims=True)
        return np.where(length > 1e-12, v / np.maximum(length, 1e-12), default)

    n = unit(accumulate(np.cross(e, g)), [0, 1, 0])
    t = accumulate(sign * (b[:, 1:] * e - a[:, 1:] * g))
    bi = accumulate(sign * (a[:, :1] * g - b[:, :1] * e))
    axis = np.eye(3)[np.argmin(np.abs(n), axis=1)]
    t = unit(t - n * (t * n).sum(1, keepdims=True), unit(np.cross(axis, n), [1, 0, 0]))
    w = np.where((np.cross(n, t) * bi).sum(1) < 0, -1, 1)
    mesh.vertex_normals = n
    mesh.vertex_attributes["_TANGENT"] = np.c_[t, w].astype(np.float32)


def embed(doc, table, building, lod):
    """Keep distinct slots even if trimesh combined identical preview materials."""
    source = doc["materials"]
    materials = []
    for mesh in doc["meshes"]:
        name = mesh["name"]
        for prim in mesh["primitives"]:
            attrs = prim["attributes"]
            attrs["TANGENT"] = attrs.pop("_TANGENT")
            item = dict(source[prim["material"]], name=name, extras=table[name])
            if "_GRAIN_UV" in attrs:
                attrs["TEXCOORD_1"] = attrs.pop("_GRAIN_UV")
                item["normalTexture"] = {**item["normalTexture"], "texCoord": 1}
            if name == "render_pane":
                item["extensions"] = {
                    "KHR_materials_transmission": {"transmissionFactor": 0.94},
                    "KHR_materials_ior": {"ior": 1.5},
                }
                doc["extensionsUsed"] = sorted(
                    set(doc.get("extensionsUsed", [])) | set(item["extensions"])
                )
            prim["material"] = len(materials)
            materials.append(item)
    doc["materials"] = materials
    doc["asset"].setdefault("extras", {})["koper"] = {
        "schema": 1,
        "id": str(building),
        "lod": lod,
        "keys": sorted({v["koper"]["key"] for v in table.values()}),
    }
