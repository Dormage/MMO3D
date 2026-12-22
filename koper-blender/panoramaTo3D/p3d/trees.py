"""Low-poly tree archetypes and an instanced vegetation scene (one mesh per archetype, one node per tree).

Archetypes are built at a reference size (height H0, crown radius R0, crown base CB0, all in metres, z up)
and each instance scales them to its own height, crown radius and crown base.
"""
from __future__ import annotations

import io
import zlib
from pathlib import Path

import numpy as np
import trimesh

from . import textures as tx
from .kit import srgb_to_linear
from .textures import surface_maps

H0, R0, CB0 = 7.0, 3.0, 3.0


def _cylinder(r0, r1, h, sides=8, lean=(0.0, 0.0)):
    ang = np.linspace(0, 2 * np.pi, sides + 1)
    v, uv, f = [], [], []
    for k, (r, z) in enumerate(((r0, 0.0), (r1, h))):
        off = np.array(lean) * z / max(h, 1e-6)
        for i, a in enumerate(ang):
            v.append([np.cos(a) * r + off[0], np.sin(a) * r + off[1], z])
            uv.append([i / sides, z / 2.0])
    n = sides + 1
    for i in range(sides):
        f += [[i, i + 1, n + i + 1], [i, n + i + 1, n + i]]
    return np.array(v), np.array(uv), np.array(f)


def _blob(centre, radii, subdiv=1, seed=0):
    s = trimesh.creation.icosphere(subdivisions=subdiv)
    rng = np.random.default_rng(seed)
    v = s.vertices * (1 + 0.12 * rng.normal(size=(len(s.vertices), 1)))  # lumpy outline
    v = v * np.asarray(radii) + np.asarray(centre)
    d = s.vertices
    uv = np.c_[(np.arctan2(d[:, 1], d[:, 0]) / (2 * np.pi) + 0.5) * 3, (d[:, 2] + 1) * 1.5]
    return v, uv, s.faces


def _merge(parts):
    vs, uvs, fs, off = [], [], [], 0
    for v, uv, f in parts:
        vs.append(v)
        uvs.append(uv)
        fs.append(f + off)
        off += len(v)
    return np.vstack(vs), np.vstack(uvs), np.vstack(fs)


def umbrella_pine(variant=0):
    """Stone pine (Pinus pinea): bare trunk, branches spreading up and out, a broad flat-topped dome of clumps."""
    rng = np.random.default_rng(100 + variant)
    lean = rng.normal(0, 0.25, 2)
    trunk = _cylinder(0.17, 0.09, CB0 + 1.2, lean=lean)
    parts_b = [trunk]
    top = np.array([*lean * (CB0 + 1.2) / (CB0 + 1.2), CB0])
    for k in range(4):  # main branches into the crown
        a = 2 * np.pi * (k / 4 + rng.uniform(-0.08, 0.08))
        end = np.array([np.cos(a) * R0 * 0.55, np.sin(a) * R0 * 0.55, H0 * 0.72 - CB0])
        v, uv, f = _cylinder(0.07, 0.03, np.linalg.norm(end), sides=5)
        # rotate the branch from +z to its direction and move it to the trunk top
        d = end / np.linalg.norm(end)
        axis = np.cross([0, 0, 1.0], d)
        ang = np.arccos(np.clip(d[2], -1, 1))
        R = trimesh.transformations.rotation_matrix(ang, axis)[:3, :3] if np.linalg.norm(axis) > 1e-6 else np.eye(3)
        parts_b.append((v @ R.T + [lean[0] * 0.8, lean[1] * 0.8, CB0 - 0.3], uv, f))
    crown = []
    depth = H0 - CB0
    layers = [(0.30, 6, 0.62, 0.50, 0.42), (0.62, 5, 0.45, 0.48, 0.36), (0.86, 1, 0.0, 0.45, 0.30)]  # (height in crown, clumps, ring radius, clump radius, clump half-height) as fractions
    k = 0
    for zf, n, ring, cr, ch in layers:
        for i in range(n):
            a = 2 * np.pi * (i / n + (0.5 / n if zf > 0.5 else 0.0)) + rng.uniform(-0.25, 0.25)
            c = [np.cos(a) * R0 * ring, np.sin(a) * R0 * ring, CB0 + depth * zf + rng.uniform(-0.2, 0.2)]
            crown.append(_blob(c, [R0 * cr, R0 * cr, depth * ch], seed=variant * 20 + k))
            k += 1
    return _merge(parts_b), _merge(crown)


ARCHETYPES = {"umbrella_pine": umbrella_pine}


def _pbr(name, tex, tile_m, rough, alpha_mode="OPAQUE", out_dir=None, height_maps=None, relief_name=None):
    maps = surface_maps(tex, tile_m, rough, 0.0)
    kw = {}
    if maps:
        normal, orm, height = maps
        kw = {"normalTexture": normal, "occlusionTexture": orm, "metallicRoughnessTexture": orm}
        if out_dir is not None:
            (out_dir / "textures").mkdir(exist_ok=True)
            height.save(out_dir / "textures" / f"{name}_height.png")
            height_maps[name] = {"file": f"textures/{name}_height.png", "relief_m": tex.info["relief"], "uv": "same as baseColor"}
    return trimesh.visual.material.PBRMaterial(name=name, baseColorTexture=tex, baseColorFactor=[1.0, 1.0, 1.0, 1.0],  # floats: trimesh reads ints as 0-255
                                               metallicFactor=1.0 if maps else 0.0, roughnessFactor=1.0 if maps else rough,
                                               alphaMode=alpha_mode, doubleSided=True, **kw)


def _leaf_material(kind):
    from .treegen import leaf_atlas

    return trimesh.visual.material.PBRMaterial(name=f"leaves_{kind}", baseColorTexture=leaf_atlas(kind), baseColorFactor=[1.0, 1.0, 1.0, 1.0],
                                               metallicFactor=0.0, roughnessFactor=0.75, alphaMode="MASK", alphaCutoff=0.5,
                                               doubleSided=True)


def _mesh(v, uv, f, mat, normals=None):
    """z-up arrays -> a trimesh in glTF axes (y up), with the given (or smooth) vertex normals."""
    to_gl = lambda a: np.c_[a[:, 0], a[:, 2], -a[:, 1]]
    m = trimesh.Trimesh(to_gl(v), f, vertex_normals=None if normals is None else to_gl(normals), process=False)
    m.visual = trimesh.visual.TextureVisuals(uv=uv, material=mat)
    _ = m.vertex_normals  # normals go into the file (no NORMAL attribute renders black in some viewers)
    return m


class Library:
    """Materials and archetype meshes, made once and shared by every instance."""

    def __init__(self, out_dir=None):
        self.out_dir, self.height_maps, self.mats, self.meshes = out_dir, {}, {}, {}

    def bark(self, kind):
        if kind not in self.mats:
            from .treegen import bark_texture

            tex = bark_texture(kind) if kind != "legacy" else tx.bark()
            self.mats[kind] = _pbr(f"bark_{kind}" if kind != "legacy" else "bark", tex, (0.6, 1.0), 0.9, out_dir=self.out_dir,
                                   height_maps=self.height_maps)
        return self.mats[kind]

    def leaves(self, kind):
        if f"leaves_{kind}" not in self.mats:
            self.mats[f"leaves_{kind}"] = _leaf_material(kind)
        return self.mats[f"leaves_{kind}"]

    def archetype(self, arch, variant, foliage_rgb=None, foliage_name=None):
        """{part: trimesh} and the reference size (H, R) of one archetype variant."""
        key = (arch, variant, foliage_name)
        if key in self.meshes:
            return self.meshes[key]
        if arch in ARCHETYPES:  # legacy blob crowns
            (vb, uvb, fb), (vc, uvc, fc) = ARCHETYPES[arch](variant)
            name = f"foliage_{foliage_name}"
            if name not in self.mats:
                self.mats[name] = _pbr(name, tx.foliage(foliage_rgb, seed=sum(map(ord, foliage_name))), (1.2, 1.2), 0.85,
                                       out_dir=self.out_dir, height_maps=self.height_maps)
            parts = {"trunk": _mesh(vb, uvb, fb, self.bark("legacy")), "crown": _mesh(vc, uvc, fc, self.mats[name])}
            res = (parts, (H0, R0))
        else:
            from .treegen import make

            t = make(arch, variant)
            vb, uvb, fb, nb = t["bark"]
            vl, uvl, fl, nl = t["leaves"]
            parts = {"bark": _mesh(vb, uvb, fb, self.bark(t["bark_kind"]), nb),
                     "leaves": _mesh(vl, uvl, fl, self.leaves(t["foliage"]), nl)}
            res = (parts, t["ref"][:2])
        self.meshes[key] = res
        return res


    def leaves_tinted(self, kind, tint):
        """Foliage material with a colour factor (same atlas image: stored once)."""
        base = self.leaves(kind)
        if tint is None or tuple(tint) == (1.0, 1.0, 1.0):
            return base
        name = f"leaves_{kind}_" + "_".join(f"{t:.2f}" for t in tint)
        if name not in self.mats:
            self.mats[name] = trimesh.visual.material.PBRMaterial(
                name=name, baseColorTexture=base.baseColorTexture, baseColorFactor=[*map(float, tint), 1.0], metallicFactor=0.0,
                roughnessFactor=0.75, alphaMode="MASK", alphaCutoff=0.5, doubleSided=True)
        return self.mats[name]

    def mass(self, kind, tint=None):
        """Opaque leafy-mass material (hedges, clipped shrubs, beds)."""
        name = f"mass_{kind}"
        if name not in self.mats:
            from .plantgen import MASS_TILE_M, mass_texture

            self.mats[name] = _pbr(name, mass_texture(kind), (MASS_TILE_M, MASS_TILE_M), 0.85, out_dir=self.out_dir,
                                   height_maps=self.height_maps)
            self.mats[name].doubleSided = False
        if tint is None or tuple(tint) == (1.0, 1.0, 1.0):
            return self.mats[name]
        tname = name + "_" + "_".join(f"{t:.2f}" for t in tint)
        if tname not in self.mats:
            m = self.mats[name]
            self.mats[tname] = trimesh.visual.material.PBRMaterial(
                name=tname, baseColorTexture=m.baseColorTexture, baseColorFactor=[*map(float, tint), 1.0], normalTexture=m.normalTexture,
                occlusionTexture=m.occlusionTexture, metallicRoughnessTexture=m.metallicRoughnessTexture, metallicFactor=1.0,
                roughnessFactor=1.0, doubleSided=False)
        return self.mats[tname]

    def _part_material(self, mat, tint):
        kind, tex = mat
        if kind == "bark":
            return self.bark(tex)
        if kind == "mass":
            return self.mass(tex, tint)
        return self.leaves_tinted(tex, tint)

    def plant(self, key, params):
        """{part: (mesh arrays, material spec)} and the reference dimensions of a p3d.plantgen mesh (cached by key)."""
        if key not in self.meshes:
            from .plantgen import make

            t = make(params)
            self.meshes[key] = (t["parts"], t["materials"], t["ref"])
        return self.meshes[key]

    def plant_meshes(self, key, params, tint=None):
        """{part: trimesh} for a plantgen mesh with its foliage tinted (geometry is shared in the GLB by dedupe_buffers)."""
        mk = (key, None if tint is None else tuple(tint))
        if mk not in self.meshes:
            parts, mats, ref = self.plant(key, params)
            self.meshes[mk] = ({p: _mesh(*a[:3], self._part_material(mats[p], tint if mats[p][0] != "bark" else None), a[3])
                                for p, a in parts.items() if len(a[2])}, ref)
        return self.meshes[mk]


TINTS = ((0.92, 0.95, 0.88), (1.0, 1.0, 1.0), (1.07, 1.06, 1.0))  # small foliage colour jitter between neighbours


def _hash(s):
    return zlib.crc32(s.encode())


def _angdiff(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


def assign_variants(items):
    """Pick variant, rotation and tint for items that leave them open (None), so that neighbours closer than
    two crown widths that use the same mesh family get different variants and well-separated rotations, and
    neighbours get different foliage tints. Deterministic (spatial order, id hashes for ties).

    item: {"id", "xy", "w" (crown diameter), "family", "nvar", "variant", "rot", "rot_free", "rot_choices", "tint"}."""
    done = []
    for it in sorted(items, key=lambda t: (round(float(t["xy"][0]), 2), round(float(t["xy"][1]), 2), t["id"])):
        h = _hash(it["id"])
        nb = []
        for j in done:
            d = float(np.hypot(*(np.asarray(it["xy"]) - j["xy"])))
            if d < 2 * max(it["w"], j["w"]):
                nb.append((d, j))
        same = [(d, j) for d, j in nb if j["family"] == it["family"]]
        if it["variant"] is None:
            score = [sum(1 / (1 + d) for d, j in same if j["variant"] == v) for v in range(it["nvar"])]
            order = [(h + k) % it["nvar"] for k in range(it["nvar"])]
            it["variant"] = min(order, key=lambda v: score[v])
        if it["rot"] is None:
            cands = list(it["rot_choices"]) if not it["rot_free"] else [float((h % 15) + 15 * k) for k in range(24)]
            cands = cands[h % len(cands):] + cands[:h % len(cands)]
            if same:
                def sep(c):
                    return min(_angdiff(c, j["rot"]) + (90.0 if j["variant"] != it["variant"] else 0.0) for _, j in same)
                it["rot"] = max(cands, key=sep)
            else:
                it["rot"] = cands[0]
        if it.get("tint") is None:
            score = [sum(1 / (1 + d) for d, j in nb if j.get("tint") == k) for k in range(len(TINTS))]
            order = [(h + k) % len(TINTS) for k in range(len(TINTS))]
            it["tint"] = min(order, key=lambda k: score[k])
        done.append(it)
    return items


def apply_tree_anchors(vegetation, area, anchors):
    """Match reviewed soil openings by stable ID before exporting any tree nodes."""
    applied = {}
    for item in getattr(vegetation, "items", []):
        if item.get("kind") not in ("legacy", "plant"):
            continue
        rec = item["rec"]
        anchor = anchors.get(item["id"])
        if not anchor or rec.get("kind", "tree") != "tree":
            continue
        if anchor.get("conflict"):
            raise ValueError(f"Conflicting ground openings for {item['id']}. Review the tree ID.")
        xy = np.asarray(anchor["survey"], dtype=float) - np.asarray(area.origin[:2])
        if not np.all(np.isfinite(xy)) or xy.shape != (2,):
            raise ValueError(f"Invalid ground opening for {item['id']}")
        height = float(area.terrain(xy[None])[0])
        burial = rec["ground_z"] - item["z"]
        item.update(xy=xy, z=height - burial)
        rec.update(x=float(xy[0]), y=float(xy[1]), ground_z=height, source="Reviewed ground opening")
        applied[item["id"]] = [*xy.tolist(), height]
    return applied


class Vegetation:
    """Instanced trees, shrubs and hedges. export() writes the GLB with one mesh per archetype / plant variant.

    add(): a p3d.treegen form or a legacy blob archetype (ARCHETYPES) scaled to height and crown radius.
    add_tree() / add_shrub(): a p3d.plantgen TreeParams / ShrubParams (trunk length, crown base and width x/y,
        shape, lean...). Mesh reuse follows plantgen.plan(); positions ab in the model frame, angles (crown_axis,
        lean_dir) in the area's local frame, degrees counter-clockwise from east.
    add_hedge(): a continuous leafy mass along a line / ring or over a polygon (frame coordinates), following the
        terrain.
    variant / rotation_deg None (default): chosen at export so that neighbours using the same mesh differ
    (assign_variants); foliage gets a small tint per plant, different between neighbours."""

    def __init__(self, frame, terrain):
        self.frame, self.T = frame, terrain
        self.items: list[dict] = []
        self.trees: list[dict] = []
        self.height_maps: dict[str, dict] = {}
        self.foliage_colours: dict[str, tuple] = {}

    def _xyz(self, ab, sink):
        xy = self.frame.to_world(np.array([*ab, 0.0]))[:2]
        g = float(self.T(xy[None])[0])
        return xy, g, g - sink

    def add(self, tree_id, ab, height, crown_radius, crown_base, archetype="umbrella_pine", variant=None, foliage="pine",
            rotation_deg=None, **info):
        xy, g, z = self._xyz(ab, 0.1)
        rec = {"id": tree_id, "x": round(float(xy[0]), 2), "y": round(float(xy[1]), 2), "ground_z": round(g, 2),
               "height_m": height, "crown_radius_m": crown_radius, "crown_base_m": crown_base, "archetype": archetype, **info}
        self.items.append({"kind": "legacy", "id": tree_id, "xy": xy, "z": z, "h": height, "r": crown_radius, "cb": crown_base,
                           "arch": archetype, "variant": variant, "foliage": foliage, "rot": rotation_deg, "w": 2 * crown_radius,
                           "family": archetype, "nvar": 3, "rot_free": True, "rot_choices": (),
                           "tint": None if archetype not in ARCHETYPES else 1, "rec": rec})
        self.trees.append(rec)

    def _add_plant(self, kind, pid, ab, params, variant, rotation_deg, sink, info):
        from dataclasses import asdict

        from .plantgen import plan, resolve

        pl = plan(params)
        r = resolve(params)
        xy, g, z = self._xyz(ab, sink)
        rec = {"id": pid, "kind": kind, "x": round(float(xy[0]), 2), "y": round(float(xy[1]), 2), "ground_z": round(g, 2),
               "preset": r.preset, "archetype": r.preset, "height_m": round(r.H, 2)}
        if kind == "tree":
            rec.update({"crown_base_m": round(r.CB, 2), "clear_trunk_m": round(r.T, 2), "crown_radius_m": round((r.wx + r.wy) / 4, 2)})
        rec.update({"crown_width_m": [round(r.wx, 2), round(r.wy, 2)], "params": {k: v for k, v in asdict(params).items() if v is not None},
                    "mesh": pl.family, **r.tags, **info})
        colour = tuple(round(float(c) / 0.05) * 0.05 for c in r.colour) if r.colour is not None else None
        self.items.append({"kind": "plant", "id": pid, "xy": xy, "z": z, "plan": pl, "variant": variant, "rot": rotation_deg,
                           "w": max(r.wx, r.wy), "family": pl.family, "nvar": pl.nvar, "rot_free": pl.rot_free,
                           "rot_choices": pl.rot_choices, "tint": None, "colour": colour, "rec": rec})
        self.trees.append(rec)

    def add_tree(self, tree_id, ab, params, variant=None, rotation_deg=None, **info):
        """A p3d.plantgen.TreeParams tree at frame position ab (info goes to trees.json: species, source, note...)."""
        self._add_plant("tree", tree_id, ab, params, variant, rotation_deg, 0.1, info)

    def add_shrub(self, shrub_id, ab, params, variant=None, rotation_deg=None, **info):
        """A p3d.plantgen.ShrubParams shrub at frame position ab."""
        self._add_plant("shrub", shrub_id, ab, params, variant, rotation_deg, 0.05, info)

    def add_hedge(self, hedge_id, line_ab, height, width=0.8, top="flat", clipped=True, closed=False, fill=False, foliage="laurel",
                  seed=0, colour=None, **info):
        """A hedge along a frame polyline (closed: a ring), or a filled bed of bushes over a frame polygon (fill)."""
        xy = np.array([self.frame.to_world(np.array([*q[:2], 0.0]))[:2] for q in line_ab])
        rec = {"id": hedge_id, "kind": "bed" if fill else "hedge", "line": np.round(xy, 2).tolist(), "closed": bool(closed or fill),
               "height_m": height, "width_m": None if fill else width, "top": top, "clipped": clipped, "foliage": foliage, **info}
        self.items.append({"kind": "hedge", "id": hedge_id, "xy_line": xy, "args": dict(height=height, width=width, top=top, clipped=clipped,
                                                                                        closed=closed, fill=fill, foliage=foliage, seed=seed),
                           "colour": colour, "rec": rec})
        self.trees.append(rec)

    def export(self, path):
        path = Path(path)
        lib = Library(path.parent)
        scene = trimesh.Scene()
        tris = 0
        assign_variants([it for it in self.items if it["kind"] in ("legacy", "plant")])
        nodes, trunk_r = {}, {}

        def put(name, geom_name, m, M):
            nonlocal tris
            # prototype geometry only, no node of its own: instances reference it (a hidden zero-scale node breaks
            # viewers, whose matrix decomposition gives NaN)
            scene.geometry[geom_name] = m
            scene.graph.update(frame_to=name, geometry=geom_name, matrix=M)
            tris += len(m.faces)
            iid = name.rsplit("_", 1)[0]
            nodes.setdefault(iid, []).append(name)
            if name.endswith("_bark"):  # trunk radius at the foot (lowest metre, all stems), for collision
                v = trimesh.transform_points(m.vertices, M)
                low = v[:, 1] < v[:, 1].min() + 1.0
                if low.any():
                    trunk_r[iid] = float(np.hypot(v[low, 0] - M[0, 3], v[low, 2] - M[2, 3]).max())

        def matrix(rot, s, xy, z):
            M = np.eye(4)
            M[:3, :3] = trimesh.transformations.rotation_matrix(np.radians(rot), [0, 1, 0])[:3, :3] @ np.diag([s[0], s[2], s[1]])
            M[:3, 3] = [xy[0], z, -xy[1]]
            return M

        for it in self.items:
            rec = it["rec"]
            if it["kind"] == "hedge":
                from .plantgen import make_hedge

                t = make_hedge(it["xy_line"], ground=lambda q: self.T(q), **it["args"])
                tint = it["colour"]
                for part, a in t["parts"].items():
                    if not len(a[2]):
                        continue
                    m = _mesh(*a[:3], lib._part_material(t["materials"][part], tint), a[3])
                    put(f"{it['id']}_{part}", f"{it['id']}_{part}", m, np.eye(4))
                rec["triangles"] = int(sum(len(a[2]) for a in t["parts"].values()))
                rec["footprint_m2"] = t.get("footprint_m2")
                continue
            tint = TINTS[it["tint"]]
            if it["kind"] == "legacy":
                parts, (h0, r0) = lib.archetype(it["arch"], it["variant"], self.foliage_colours.get(it["foliage"]), it["foliage"])
                gname = f"{it['arch']}_{it['variant']}" + (f"_{it['foliage']}" if it["arch"] in ARCHETYPES else "")
                if it["arch"] not in ARCHETYPES and tint != (1.0, 1.0, 1.0):
                    lm = parts["leaves"].copy()
                    lm.visual = trimesh.visual.TextureVisuals(uv=parts["leaves"].visual.uv, material=lib.leaves_tinted(
                        parts["leaves"].visual.material.name.removeprefix("leaves_"), tint))
                    parts = {**parts, "leaves": lm}
                M = matrix(it["rot"], (it["r"] / r0, it["r"] / r0, it["h"] / h0), it["xy"], it["z"])
                for part, m in parts.items():
                    g = f"{gname}_{part}" + (f"_t{it['tint']}" if part == "leaves" and it["tint"] != 1 else "")
                    put(f"{it['id']}_{part}", g, m, M)
            else:
                pl = it["plan"]
                if it["colour"] is not None:
                    tint = tuple(round(a * b, 2) for a, b in zip(tint, it["colour"]))
                key = f"{pl.family}/v{it['variant']}"
                meshes, ref = lib.plant_meshes(key, pl.params_for(it["variant"]), tint)
                d = pl.dims
                s = (d["wx"] / ref["wx"], d["wy"] / ref["wy"], d["height"] / ref["height"])
                M = matrix(it["rot"], s, it["xy"], it["z"])
                gbase = _safe(key) + "_" + "_".join(f"{t:.2f}" for t in tint).replace(".", "")
                for part, m in meshes.items():
                    put(f"{it['id']}_{part}", f"{_safe(key)}_{part}" if part == "bark" else f"{gbase}_{part}", m, M)
                rec["mesh_scale"] = [round(float(x), 3) for x in s]
            rec.update({"variant": int(it["variant"]), "rotation_deg": round(float(it["rot"]), 1), "tint": list(tint)})
        self.height_maps = lib.height_maps
        scene.export(path)
        from .glb import dedupe_buffers, dedupe_images, tag_semantics

        dedupe_images(path)
        dedupe_buffers(path)
        self.material_table = tag_semantics(path, {m.name: material_semantics(m.name) for m in lib.mats.values()})
        self.instances = [self._instance(it["rec"], nodes.get(it["rec"]["id"], []), trunk_r.get(it["rec"]["id"])) for it in self.items]
        self.orientation = self._orientation(scene)
        return tris

    def _instance(self, rec, nodes, trunk_r):
        """instances.json entry of a tree, shrub, hedge or bed (positions in the model's local frame)."""
        e = {"id": rec["id"], "kind": rec.get("kind", "tree"), "species": rec.get("species"), "name": rec.get("name"), "nodes": nodes}
        for k in ("preset", "form", "leaf", "species_confidence", "part_of", "source"):
            if rec.get(k) is not None:
                e[k] = rec[k]
        H = rec.get("height_m")
        if "line" in rec:  # hedge / bed: an outline on the ground
            c = np.mean(np.asarray(rec["line"], float)[:-1 if rec.get("closed") else None], 0)
            e.update({"position_m": [*np.round(c, 2).tolist(), round(float(self.T(c[None])[0]), 2)],
                      "yaw_deg": 0.0, "line_m": rec["line"], "closed": rec.get("closed"),
                      "size": {"height_m": H, "width_m": rec.get("width_m"), "footprint_m2": rec.get("footprint_m2")},
                      "collision": {"shape": "none", "note": "outline in line_m; a dense mass, an engine may block it"},
                      "interactive": False})
            return e
        wx, wy = (rec.get("crown_width_m") or [2 * rec.get("crown_radius_m", 1.0)] * 2)[:2]
        e.update({"position_m": [rec["x"], rec["y"], rec["ground_z"]], "yaw_deg": rec.get("rotation_deg", 0.0),
                  "size": {"height_m": H, "radius_m": round(max(wx, wy) / 2, 2)},
                  "crown": {"width_m": [wx, wy], "base_m": rec.get("crown_base_m"), "radius_m": rec.get("crown_radius_m")},
                  "interactive": False})
        if rec.get("kind", "tree") == "tree" or rec.get("kind") is None:
            e["trunk"] = {"clear_m": rec.get("clear_trunk_m"), "radius_m": round(trunk_r, 3) if trunk_r else None}
            e["collision"] = {"shape": "cylinder", "radius_m": round(max(trunk_r or 0.15, 0.08), 3),
                              "height_m": rec.get("crown_base_m") or rec.get("clear_trunk_m") or H}
        else:  # a shrub: its body
            e["collision"] = {"shape": "cylinder", "radius_m": round(min(wx, wy) / 2 * 0.8, 2), "height_m": H}
        return e

    @staticmethod
    def _orientation(scene):
        """Faces of trunks and leafy masses (closed pieces) whose front looks inwards (p3d.orient)."""
        from .orient import inward_solid

        out = {"checked": 0, "inward": 0, "by_material": {}}
        for g in scene.geometry.values():
            name = getattr(getattr(g.visual, "material", None), "name", "") or ""
            if not name.startswith(("bark", "mass_")):
                continue
            bad = inward_solid(g.vertices, g.faces)
            b = out["by_material"].setdefault(name, {"checked": 0, "inward": 0})
            b["checked"] += len(bad)
            b["inward"] += int(bad.sum())
            out["checked"] += len(bad)
            out["inward"] += int(bad.sum())
        return out


def material_semantics(name):
    """What a vegetation material is (p3d.semantics): bark, leaf cards, leafy masses."""
    from .semantics import sem

    if name.startswith("bark"):
        return sem("bark", "object", "wood")
    if name.startswith("mass_"):
        return sem("foliage_mass", "object", "foliage")
    return sem("leaves", "object", "foliage")  # leaves_* and legacy foliage_*


def _safe(key):
    import re

    return re.sub(r"[^A-Za-z0-9_]+", "_", key)[:60] + f"_{zlib.crc32(key.encode()) % 100000:05d}"
