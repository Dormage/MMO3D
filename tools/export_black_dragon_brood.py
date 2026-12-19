#!/usr/bin/env python3
"""Export the three elemental whelps as standalone Godot game GLBs.

The review blend keeps all three renders, cameras and studio geometry.  Each
game export is the whelp's rig and mesh only: the display-scale parent is
removed and its 0.5x scale is placed on the armature root, so Godot can move
and rotate the returned scene without touching the studio.

Run headless from the project root:
    blender -b --factory-startup --python-exit-code 1 \\
        -P tools/export_black_dragon_brood.py

Outputs:
    assets/models/monsters/black_dragon_brood_frost.glb
    assets/models/monsters/black_dragon_brood_fire.glb
    assets/models/monsters/black_dragon_brood_thunder.glb
    art/black_dragon/brood/game_export_manifest.json
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[1]
BLEND = ROOT / "art" / "black_dragon" / "brood" / "BlackDragonBrood.blend"
OUT_DIR = ROOT / "assets" / "models" / "monsters"
MANIFEST = ROOT / "art" / "black_dragon" / "brood" / "game_export_manifest.json"
ELEMENTS = ("Frost", "Fire", "Thunder")
BABY_SCALE = 0.5
SCENE_NAME = "Elemental Brood Review"


def deselect_everything() -> None:
    for scene in bpy.data.scenes:
        for ob in scene.objects:
            ob.select_set(False)


def parse_glb(path: Path) -> dict:
    with path.open("rb") as handle:
        magic, _version, _length = struct.unpack("<4sII", handle.read(12))
        if magic != b"glTF":
            raise RuntimeError(f"{path} is not a GLB")
        chunk_len, _chunk_type = struct.unpack("<II", handle.read(8))
        doc = json.loads(handle.read(chunk_len))
    tris = 0
    for mesh in doc.get("meshes", []):
        for primitive in mesh.get("primitives", []):
            index_accessor = doc["accessors"][primitive["indices"]] if "indices" in primitive else None
            if index_accessor is not None:
                tris += index_accessor["count"] // 3
    roots = []
    for node_index in doc.get("scenes", [{}])[0].get("nodes", []):
        node = doc["nodes"][node_index]
        roots.append({
            "name": node.get("name"),
            "scale": node.get("scale"),
            "mesh": node.get("mesh"),
        })
    return {
        "file": str(path.relative_to(ROOT)),
        "bytes": path.stat().st_size,
        "nodes": len(doc.get("nodes", [])),
        "meshes": len(doc.get("meshes", [])),
        "materials": len(doc.get("materials", [])),
        "images": len(doc.get("images", [])),
        "skins": len(doc.get("skins", [])),
        "tris": tris,
        "animations": [a.get("name") for a in doc.get("animations", [])],
        "roots": roots,
    }


def export_variant(element: str) -> dict:
    arm = bpy.data.objects[f"Baby Dragon {element} Rig"]
    mesh = bpy.data.objects[f"Baby Dragon {element}"]

    # Drop the studio display empty and put its 0.5x scale directly on the
    # armature.  Keep the mesh parented to the armature so the skeleton stays
    # intact; the exporter flattens the rest of the display hierarchy.
    arm.parent = None
    arm.matrix_world = Matrix.Translation(Vector((0.0, 0.0, 0.0))) @ Matrix.Diagonal(
        (BABY_SCALE, BABY_SCALE, BABY_SCALE, 1.0))

    deselect_everything()
    arm.select_set(True)
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = arm

    out = OUT_DIR / f"black_dragon_brood_{element.lower()}.glb"
    result = bpy.ops.export_scene.gltf(
        filepath=str(out),
        use_selection=True,
        use_active_scene=True,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_tangents=False,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_anim_single_armature=False,
        export_skins=True,
        export_morph=True,
        export_influence_nb=4,
        export_def_bones=True,
        export_leaf_bone=False,
        export_extras=True,
        export_cameras=False,
        export_lights=False,
    )
    if result != {"FINISHED"}:
        raise RuntimeError(f"{element} export returned {result}")
    summary = parse_glb(out)
    expected = {f"Baby{element}_{name}": None for name in ("Attack", "Breath", "Fly", "Idle", "Land", "Roar", "Takeoff", "Walk")}
    if sorted(summary["animations"]) != sorted(expected):
        raise RuntimeError(f"{element}: unexpected clips {summary['animations']}")
    if summary["skins"] != 1 or summary["meshes"] != 1:
        raise RuntimeError(f"{element}: expected one skin/mesh, got {summary['skins']}/{summary['meshes']}")
    if summary["tris"] != 89142:
        raise RuntimeError(f"{element}: expected 89142 tris, got {summary['tris']}")
    roots = summary["roots"]
    if len(roots) != 1 or roots[0].get("name") != f"Baby Dragon {element} Rig":
        raise RuntimeError(f"{element}: unexpected root nodes {roots}")
    root_scale = roots[0].get("scale") or [1.0, 1.0, 1.0]
    if any(abs(float(v) - BABY_SCALE) > 1e-4 for v in root_scale):
        raise RuntimeError(f"{element}: root scale is {root_scale}, expected {BABY_SCALE}")
    return summary


def main() -> None:
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    scene = bpy.data.scenes[SCENE_NAME]
    bpy.context.window.scene = scene
    bpy.context.view_layer.update()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    entries = []
    for element in ELEMENTS:
        summary = export_variant(element)
        entries.append({"element": element, **summary})
        print(f"BROOD_GAME_EXPORT {element} {json.dumps(summary)}", flush=True)

    # Include the source asset revision in the manifest.
    manifest = {
        "source_blend": str(BLEND.relative_to(ROOT)),
        "display_scale": BABY_SCALE,
        "exports": entries,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"BROOD_GAME_MANIFEST {MANIFEST.relative_to(ROOT)}", flush=True)


if __name__ == "__main__":
    main()
