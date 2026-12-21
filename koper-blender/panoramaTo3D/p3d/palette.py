"""A standard set of materials with generated textures, for a new building to start from.

Override colours per building after sampling the sheets with tools/colour.py; add materials as needed.
"""
from __future__ import annotations

from . import textures as tx
from .kit import Builder

WINDOW_STATES = ("blind", "blind", "blind_half", "blind", "glass_curtain", "blind", "glass")


def window_state(s0: float, floor: int, states=WINDOW_STATES) -> str:
    """Deterministic mix of window states so neighbouring windows differ. Match the mix to the photos."""
    return states[(int(s0 * 7) + floor * 5) % len(states)]


def standard_materials(B: Builder, walls: dict[str, tuple] | None = None, blind=(56, 63, 74), floor_pitch=2.8):
    """walls: material name -> rgb for each render colour, e.g. {"plaster": (224, 221, 214)}."""
    for i, (name, rgb) in enumerate((walls or {"plaster": (224, 221, 214)}).items()):
        B.material(name, rgb, texture=tx.grain(rgb, low=0.022, seed=11 + i), tile=(4, 4))
    B.material("concrete", (176, 174, 168), texture=tx.grain((176, 174, 168), low=0.05, fine=0.03, seed=30), tile=(3, 3))
    B.material("terrace", (150, 148, 143), texture=tx.paving((150, 148, 143)), tile=(2, 2))
    B.material("roof", (118, 116, 112), texture=tx.grain((118, 116, 112), low=0.02, fine=0.09, seed=31), tile=(3, 3))
    B.material("ground", (126, 128, 122), texture=tx.grain((126, 128, 122), low=0.015, fine=0.06, seed=32), tile=(5, 5))
    B.material("glass", (46, 56, 70), rough=0.12, metal=0.4, texture=tx.glass_dark(), uv="fit")
    B.material("glass_curtain", (90, 100, 115), rough=0.2, metal=0.2, texture=tx.glass_curtain(), uv="fit")
    B.material("shop_glass", (52, 64, 74), rough=0.1, metal=0.4, texture=tx.shop_glass(), uv="tile_u", tile=(2.6, 1))
    B.material("blind", blind, rough=0.7, texture=tx.blind(blind), uv="tile_u", tile=(1.0, 1))
    B.material("blind_half", blind, rough=0.5, texture=tx.blind_half(blind), uv="tile_u", tile=(1.0, 1))
    B.material("frame", (44, 47, 52), rough=0.6)
    B.material("glass_rail", (146, 158, 166), rough=0.15, texture=tx.glass_rail(), uv="tile_u", tile=(1.2, 1))
    B.material("mesh", (124, 130, 134), rough=0.6, metal=0.3, texture=tx.mesh(), uv="tile_u", tile=(1.0, 1))
    B.material("screen", (116, 122, 126), rough=0.6, metal=0.3, texture=tx.mesh(base=(120, 126, 130)), tile=(1.0, floor_pitch / 2))
    B.material("panel_grey", (176, 175, 166), rough=0.7, texture=tx.ribbed_panel(), uv="tile_u", tile=(0.9, 1))
    B.material("steel", (58, 62, 68), rough=0.5, metal=0.6)
    B.material("dark", (22, 24, 28))
