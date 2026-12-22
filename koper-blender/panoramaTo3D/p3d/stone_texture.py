"""Metric, seamless colour and relief for the campanile and historic stone trim."""

from functools import lru_cache

import numpy as np

from .variant_c.tex import _blur_wrap, stone_slabs


@lru_cache(maxsize=1)
def limestone_grain():
    """Two metres of honed limestone. Height is in metres, independent of edge wear."""
    rng = np.random.default_rng(591)

    def field(x, y):
        noise = rng.standard_normal((1024, 1024), dtype=np.float32)
        a = _blur_wrap(noise, x, y)
        return a / a.std()

    # Subtle variation in the mineral bed and scattered, shallow pinholes.
    bed = field(35, 14)
    fleck = field(2.4, 1.6)
    grain = field(0.65, 0.65)
    pores = np.clip((-fleck - 2.2 + 0.12 * bed) * 1.25, 0, 1)
    tone = 1 + 0.008 * bed + 0.007 * fleck + 0.009 * grain - 0.038 * pores
    depth = 0.000075 * bed + 0.000065 * fleck + 0.000048 * grain - 0.00024 * pores
    return tone, depth


@lru_cache(maxsize=3)
def surface(slot, base, tile_m):
    """Keep joints, chips and pits registered to the same UVs at every LOD."""
    wall = slot == "ashlar"
    size = 2048 if wall else 1024
    rng = np.random.default_rng(
        {"ashlar": 317, "stone_white": 41, "stone_band": 42}[slot]
    )
    px = size / tile_m

    def field(width_mm, height_mm):
        noise = rng.standard_normal((size, size), dtype=np.float32)
        smooth = _blur_wrap(noise, width_mm * px / 1000, height_mm * px / 1000)
        return smooth / smooth.std()

    if wall:
        blocks = stone_slabs(
            n=size,
            tile_m=tile_m,
            base=base,
            seed=73,
            course_m=(0.19, 0.29, 0.39),
            length_m=(0.31, 0.56, 0.89),
            spread=0.25,
            joint_mm=10,
            wobble_mm=4,
            light_joints=0.77,
            joint_dark=0.70,
            joint_light=1.19,
            tone_sd=0.076,
            corner_mm=19,
            edge_mm=2,
            spalls=2.2,
            tilt=0.095,
            split=0.04,
            crack=0,
            patch=0,
            stains=0,
        )
        rgb = np.asarray(blocks, dtype=np.float32)
        # Smooth the lip down to the lime between courses. Work in millimetres
        # so the grain has the same physical size on the trim and the shaft.
        height = 22 * _blur_wrap(blocks.info["height"], 0.0028 * px)
        face = np.clip(height / 10, 0, 1)
    else:
        rgb = np.asarray(base, dtype=np.float32)
        height = 0
        face = 1

    beds = field(41, 22)
    flake = field(9, 5)
    sand = field(1.3, 1.3)
    pores = np.clip((-field(2.7, 2.4) - 1.6 - 0.27 * beds) * 1.45, 0, 1)
    wear = np.clip(0.8 - 0.23 * beds, 0.35, 1.25)
    # Broken bedding planes form shallow ledges with a sharp, uneven lip.
    ledges = np.clip((beds + 0.32 * flake + 0.085 * sand + 0.7) * 3, 0, 1)
    grain = 1.35 * flake + 0.56 * sand - 3.4 * pores + 2.9 * ledges
    relief = 2.2 * beds + wear * grain
    height += (0.25 + 0.75 * face) * relief * (1 if wall else 0.68)
    tone = 1 + 0.035 * beds + 0.028 * flake + 0.024 * sand - 0.16 * pores
    tone -= 0.047 * (1 - ledges)
    rgb = np.clip(rgb * tone[..., None], 0, 255).astype(np.uint8)
    return rgb, height.astype(np.float32)
