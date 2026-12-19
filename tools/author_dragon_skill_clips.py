#!/usr/bin/env python3
"""Add derived Breath and flight-transition takes to the review .blend files.

Run after tools/build_black_dragon_v2.py / tools/build_black_dragon_brood.py or use
it to update the existing files in place.  The game export scripts then pick up
the new takes automatically.
"""
from __future__ import annotations

import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dragon_skill_clips import assign_idle, ensure_breath_action, ensure_flight_actions  # noqa: E402

V2 = ROOT / "art" / "black_dragon" / "v2" / "BlackDragon_v2.blend"
BROOD = ROOT / "art" / "black_dragon" / "brood" / "BlackDragonBrood.blend"
ELEMENTS = ("Frost", "Fire", "Thunder")


def main() -> None:
    bpy.ops.wm.open_mainfile(filepath=str(V2))
    arm = bpy.data.objects["Black Dragon v2 Rig"]
    assign_idle(arm, "BD2_Idle")
    ensure_breath_action(arm, "BD2_Attack", "BD2_Breath")
    ensure_flight_actions(arm, "BD2_Idle", "BD2_Fly", "BD2_Takeoff", "BD2_Land")
    assign_idle(arm, "BD2_Idle")
    bpy.ops.wm.save_as_mainfile(filepath=str(V2), check_existing=False)
    print("V2_BREATH_SAVED", V2, flush=True)

    bpy.ops.wm.open_mainfile(filepath=str(BROOD))
    for element in ELEMENTS:
        arm = bpy.data.objects[f"Baby Dragon {element} Rig"]
        assign_idle(arm, f"Baby{element}_Idle")
        ensure_breath_action(arm, f"Baby{element}_Attack", f"Baby{element}_Breath")
        ensure_flight_actions(
            arm, f"Baby{element}_Idle", f"Baby{element}_Fly",
            f"Baby{element}_Takeoff", f"Baby{element}_Land",
        )
        assign_idle(arm, f"Baby{element}_Idle")
    bpy.ops.wm.save_as_mainfile(filepath=str(BROOD), check_existing=False)
    print("BROOD_BREATH_SAVED", BROOD, flush=True)


if __name__ == "__main__":
    main()
