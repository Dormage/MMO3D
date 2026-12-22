"""Small GLB post-processing: drop duplicate images (trimesh writes a shared occlusion/roughness map twice)."""
from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path


def dedupe_images(path: str | Path) -> tuple[int, int]:
    """Rewrite a GLB so identical images are stored once. Returns (images before, images after)."""
    path = Path(path)
    data = path.read_bytes()
    jlen = struct.unpack("<I", data[12:16])[0]
    j = json.loads(data[20:20 + jlen])
    bin_ = data[20 + jlen + 8:]
    views = j["bufferViews"]

    def view_bytes(i):
        v = views[i]
        o = v.get("byteOffset", 0)
        return bin_[o:o + v["byteLength"]]

    images = j.get("images", [])
    first, remap = {}, {}
    for i, im in enumerate(images):
        h = hashlib.sha1(view_bytes(im["bufferView"])).hexdigest()
        remap[i] = first.setdefault(h, i)
    keep = sorted(set(remap.values()))
    new_index = {old: k for k, old in enumerate(keep)}
    for t in j.get("textures", []):
        t["source"] = new_index[remap[t["source"]]]
    used = {images[i]["bufferView"] for i in keep}
    used |= {a["bufferView"] for a in j.get("accessors", []) if "bufferView" in a}
    dropped_views = {images[i]["bufferView"] for i in range(len(images)) if remap[i] != i} - used
    j["images"] = [images[i] for i in keep]
    # rebuild the binary chunk without the dropped views, renumbering views everywhere
    out, new_views, vmap = bytearray(), [], {}
    for i, v in enumerate(views):
        if i in dropped_views:
            continue
        b = view_bytes(i)
        while len(out) % 4:
            out.append(0)
        nv = dict(v)
        nv["byteOffset"] = len(out)
        out += b
        vmap[i] = len(new_views)
        new_views.append(nv)
    j["bufferViews"] = new_views
    for key in ("accessors", "images"):
        for item in j.get(key, []):
            if "bufferView" in item:
                item["bufferView"] = vmap[item["bufferView"]]
    while len(out) % 4:
        out.append(0)
    j["buffers"] = [{"byteLength": len(out)}]
    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    glb = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(out))
    glb += struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(out), 0x004E4942) + bytes(out)
    path.write_bytes(glb)
    return len(images), len(keep)


def dedupe_buffers(path: str | Path) -> tuple[int, int]:
    """Rewrite a GLB so identical buffer views (vertex and index data of meshes that differ only by material,
    e.g. tinted foliage copies) are stored once. Returns (views before, views after)."""
    path = Path(path)
    data = path.read_bytes()
    jlen = struct.unpack("<I", data[12:16])[0]
    j = json.loads(data[20:20 + jlen])
    bin_ = data[20 + jlen + 8:]
    views = j["bufferViews"]

    def view_bytes(i):
        v = views[i]
        o = v.get("byteOffset", 0)
        return bin_[o:o + v["byteLength"]]

    first, remap = {}, {}
    for i, v in enumerate(views):
        h = (hashlib.sha1(view_bytes(i)).hexdigest(), v.get("byteStride"), v.get("target"))
        remap[i] = first.setdefault(h, i)
    keep = sorted(set(remap.values()))
    out, new_views, vmap = bytearray(), [], {}
    for i in keep:
        b = view_bytes(i)
        while len(out) % 4:
            out.append(0)
        nv = dict(views[i])
        nv["byteOffset"] = len(out)
        out += b
        vmap[i] = len(new_views)
        new_views.append(nv)
    j["bufferViews"] = new_views
    for key in ("accessors", "images"):
        for item in j.get(key, []):
            if "bufferView" in item:
                item["bufferView"] = vmap[remap[item["bufferView"]]]
    while len(out) % 4:
        out.append(0)
    j["buffers"] = [{"byteLength": len(out)}]
    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    glb = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(out))
    glb += struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(out), 0x004E4942) + bytes(out)
    path.write_bytes(glb)
    return len(views), len(keep)


def read_json(path: str | Path) -> dict:
    """The JSON chunk of a GLB (materials, nodes and their extras)."""
    with open(path, "rb") as f:
        f.read(12)
        n, _ = struct.unpack("<I4s", f.read(8))
        return json.loads(f.read(n))


def edit_json(path: str | Path, fn) -> None:
    """Rewrite a GLB's JSON chunk in place: fn(j) changes the dict; the binary chunk is kept as it is."""
    path = Path(path)
    data = path.read_bytes()
    jlen = struct.unpack("<I", data[12:16])[0]
    j = json.loads(data[20:20 + jlen])
    rest = data[20 + jlen:]
    fn(j)
    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + len(rest)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js + rest)


def tag_semantics(path: str | Path, materials: dict | None = None, nodes: dict | None = None) -> dict:
    """Write material extras {"surface", "role", "phys"} (p3d.semantics) on every material of a GLB: the builder's
    from `materials` (name -> sem dict), else the fallback table by name; existing extras ({"paint": true}...) are
    kept. `nodes`: node name -> extras to merge (ground "use"). Returns name -> {surface, role, phys, source}."""
    from .semantics import fallback

    materials = materials or {}
    table = {}

    def fn(j):
        for m in j.get("materials", []):
            name = m.get("name", "")
            s, src = (materials[name], "builder") if materials.get(name) else (fallback(name), "fallback")
            m.setdefault("extras", {}).update(s)
            table[name] = {**s, "source": src}
        for n in j.get("nodes", []):
            ex = (nodes or {}).get(n.get("name"))
            if ex:
                n.setdefault("extras", {}).update(ex)

    edit_json(path, fn)
    return table
