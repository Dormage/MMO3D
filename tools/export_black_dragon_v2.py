#!/usr/bin/env python3
"""Export the adult Black Dragon v2 as the standalone Godot game GLB.

The review blend keeps its display-scale parent, studio, cameras and source
scene.  This export is the rig and mesh only, with the 2.5x review scale placed
on the armature root so Godot can move the returned scene directly.

Run headless from the project root:
    blender -b --factory-startup --python-exit-code 1 \\
        -P tools/export_black_dragon_v2.py
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[1]
BLEND = ROOT / "art" / "black_dragon" / "v2" / "BlackDragon_v2.blend"
OUT = ROOT / "assets" / "models" / "monsters" / "black_dragon_v2.glb"
MANIFEST = ROOT / "art" / "black_dragon" / "v2" / "game_export_manifest.json"
DISPLAY_SCALE = 2.5
CLIPS = ("Attack", "Breath", "Fly", "Idle", "Land", "Roar", "Takeoff", "Walk")


def parse_glb(path: Path) -> dict:
    with path.open("rb") as handle:
        magic, _version, _length = struct.unpack("<4sII", handle.read(12))
        if magic != b"glTF":
            raise RuntimeError(f"{path} is not a GLB")
        chunk_len, chunk_type = struct.unpack("<II", handle.read(8))
        if chunk_type != 0x4E4F534A:
            raise RuntimeError(f"{path}: first chunk is not JSON")
        doc = json.loads(handle.read(chunk_len))
    tris = 0
    for mesh in doc.get("meshes", []):
        for primitive in mesh.get("primitives", []):
            index_accessor = doc["accessors"][primitive["indices"]] if "indices" in primitive else None
            if index_accessor is not None:
                tris += index_accessor["count"] // 3
    roots = [
        {
            "name": doc["nodes"][i].get("name"),
            "scale": doc["nodes"][i].get("scale"),
            "mesh": doc["nodes"][i].get("mesh"),
        }
        for i in doc.get("scenes", [{}])[0].get("nodes", [])
    ]
    return {
        "file": str(path.relative_to(ROOT)),
        "bytes": path.stat().st_size,
        "nodes": len(doc.get("nodes", [])),
        "meshes": len(doc.get("meshes", [])),
        "materials": len(doc.get("materials", [])),
        "images": len(doc.get("images", [])),
        "skins": len(doc.get("skins", [])),
        "tris": tris,
        "animations": sorted(a.get("name") for a in doc.get("animations", [])),
        "roots": roots,
    }


def main() -> None:
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    arm = bpy.data.objects["Black Dragon v2 Rig"]
    mesh = bpy.data.objects["Black Dragon v2"]

    # Remove the review display empty and put its scale on the armature root.
    arm.parent = None
    arm.matrix_world = Matrix.Translation(Vector((0.0, 0.0, 0.0))) @ Matrix.Diagonal(
        (DISPLAY_SCALE, DISPLAY_SCALE, DISPLAY_SCALE, 1.0))

    for scene in bpy.data.scenes:
        for ob in scene.objects:
            ob.select_set(False)
    arm.select_set(True)
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = arm

    OUT.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.export_scene.gltf(
        filepath=str(OUT),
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
        raise RuntimeError(f"adult v2 export returned {result}")

    summary = parse_glb(OUT)
    expected = [f"BD2_{name}" for name in CLIPS]
    if summary["animations"] != sorted(expected):
        raise RuntimeError(f"unexpected clips {summary['animations']}; expected {expected}")
    if summary["skins"] != 1 or summary["meshes"] != 1:
        raise RuntimeError(f"expected one skin/mesh, got {summary['skins']}/{summary['meshes']}")
    if summary["tris"] != 89142:
        raise RuntimeError(f"expected 89142 tris, got {summary['tris']}")
    roots = summary["roots"]
    if len(roots) != 1 or roots[0].get("name") != "Black Dragon v2 Rig":
        raise RuntimeError(f"unexpected root nodes {roots}")
    scale = roots[0].get("scale") or [1.0, 1.0, 1.0]
    if any(abs(float(v) - DISPLAY_SCALE) > 1e-4 for v in scale):
        raise RuntimeError(f"root scale is {scale}, expected {DISPLAY_SCALE}")

    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps({
        "source_blend": str(BLEND.relative_to(ROOT)),
        "display_scale": DISPLAY_SCALE,
        "export": summary,
    }, indent=2) + "\n")
    print("ADULT_V2_GAME_EXPORT", json.dumps(summary), flush=True)
    print("ADULT_V2_MANIFEST", str(MANIFEST.relative_to(ROOT)), flush=True)


if __name__ == "__main__":
    main()
