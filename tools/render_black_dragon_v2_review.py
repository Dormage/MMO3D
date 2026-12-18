#!/usr/bin/env python3
"""Render the two presentation stills for the Black Dragon v2 review asset."""
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
BLEND = ROOT / "art" / "black_dragon" / "v2" / "BlackDragon_v2.blend"
OUT = ROOT / "art" / "black_dragon" / "v2" / "renders"

bpy.ops.wm.open_mainfile(filepath=str(BLEND))
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
try:
    scene.eevee.use_raytracing = False
except Exception:
    pass
try:
    scene.eevee.taa_render_samples = 64
except Exception:
    pass
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.resolution_percentage = 100
scene.frame_set(0)
OUT.mkdir(parents=True, exist_ok=True)

for label, camera, filename in (
    ("FULL", "BD2_Review_Camera", "BD2_review_full.png"),
    ("HEAD", "BD2_Review_Head_Camera", "BD2_review_head.png"),
):
    scene.camera = bpy.data.objects[camera]
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1200
    scene.render.filepath = str(OUT / filename)
    bpy.ops.render.render(write_still=True)
    print(f"{label}_DONE {scene.render.filepath}", flush=True)
