#!/usr/bin/env python3
"""Render the elemental brood review stills.

Usage:
  blender -b --factory-startup -P tools/render_black_dragon_brood_review.py -- [--preview]
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
BLEND = ROOT / "art" / "black_dragon" / "brood" / "BlackDragonBrood.blend"
OUT = ROOT / "art" / "black_dragon" / "brood" / "renders"

SHOTS = [
    ("group", "Brood_Group_Camera", 1600, 900, "Brood_review_group.png"),
    ("frost", "Brood_Frost_Camera", 1600, 1200, "Brood_review_frost.png"),
    ("fire", "Brood_Fire_Camera", 1600, 1200, "Brood_review_fire.png"),
    ("thunder", "Brood_Thunder_Camera", 1600, 1200, "Brood_review_thunder.png"),
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--only", default="", help="comma-separated shot keys")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])

    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    scene = bpy.data.scenes["Elemental Brood Review"]
    bpy.context.window.scene = scene
    scene.frame_set(0)
    scene.render.engine = "BLENDER_EEVEE"
    try:
        scene.eevee.taa_render_samples = 16 if args.preview else 64
    except Exception:
        pass
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.render.resolution_percentage = 100
    OUT.mkdir(parents=True, exist_ok=True)

    wanted = {s.strip() for s in args.only.split(",") if s.strip()}
    baby_meshes = {
        "frost": bpy.data.objects.get("Baby Dragon Frost"),
        "fire": bpy.data.objects.get("Baby Dragon Fire"),
        "thunder": bpy.data.objects.get("Baby Dragon Thunder"),
    }
    for key, camera_name, width, height, filename in SHOTS:
        if wanted and key not in wanted:
            continue
        camera = bpy.data.objects.get(camera_name)
        if camera is None:
            print("MISSING_CAMERA", camera_name, flush=True)
            continue
        # Individual shots isolate one whelp; the group shot restores all.
        for shot_key, obj in baby_meshes.items():
            if obj is not None:
                obj.hide_render = key != "group" and shot_key != key
        scene.camera = camera
        if args.preview:
            scale = 0.5 if key != "group" else 0.5
            width = max(2, int(width * scale))
            height = max(2, int(height * scale))
            filename = filename.replace("Brood_review_", "Brood_preview_")
        scene.render.resolution_x = width
        scene.render.resolution_y = height
        scene.render.filepath = str(OUT / filename)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print("RENDERED", key, scene.render.filepath, "seconds", round(time.time() - t0, 1), flush=True)

    print("RENDER_OK", OUT, flush=True)


if __name__ == "__main__":
    main()
