#!/usr/bin/env python3
"""Outline everything a character has to walk around in Palegrave.

The hand-made survey (nav_graveyard.glb) is older than the scenery. It has
holes in open ground and none where the trees and boulders stand now. This
reads the drawn scenery and writes assets/worlds/graveyard/obstacles.json:

  solid   trunks, boulders, low walls and buildings, passed at body width
  stones  gravestones, passed closely so rows of graves stay open

Run it again after changing the graveyard's scenery, then let the server
export the walk map (backend_v2 does that on start).
Usage: GODOT=/path/to/godot tools/build_graveyard_obstacles.py
Needs numpy, scipy and opencv.
"""
import json
import os
import pathlib
import subprocess
import tempfile

import cv2
import numpy as np
from scipy import ndimage

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets/worlds/graveyard/obstacles.json"
CELL = .125
SIDE = 2048
HALF = 128.
HEAD = 1.9  # Anything higher passes over a character's head.
STONE_GAP = .3  # Room kept beside a gravestone.
# Stairs, the bridge and the north steps are walked on, not around.
LANES = [(-30.5, -24., -23.5, -13.), (91., 121., -12.4, -3.6), (-2.6, 2.6, -108.4, -96.)]


def heights(corners, hit):
    """Call hit(row, column, y) for points covering every triangle."""
    longest = np.linalg.norm(corners - np.roll(corners, 1, 1), axis=2).max(1)
    steps = np.clip(np.ceil(longest / CELL).astype(int), 1, 400)
    for n in np.unique(steps):
        some = corners[steps == n]
        for a in range(n + 1):
            b = np.arange(n + 1 - a)
            weights = np.stack([np.full(len(b), a), b, n - a - b], 1) / n
            points = np.einsum("bk,tkd->tbd", weights, some).reshape(-1, 3)
            x = ((points[:, 0] + HALF) / CELL).astype(int)
            z = ((points[:, 2] + HALF) / CELL).astype(int)
            ok = (x >= 0) & (x < SIDE) & (z >= 0) & (z < SIDE)
            hit(z[ok], x[ok], points[ok, 1])


def at_least(mask, area):
    label, count = ndimage.label(mask, np.ones((3, 3)))
    size = ndimage.sum(mask, label, range(count + 1)) * CELL * CELL
    return mask & (size >= area)[label]


def outlines(mask, detail):
    found, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    shapes = []
    for shape in found:
        shape = cv2.approxPolyDP(shape, detail / CELL, True)[:, 0]
        if len(shape) >= 3:
            shapes.append([round(float(v), 2) for v in ((shape + .5) * CELL - HALF).ravel()])
    return sorted(shapes)


def main():
    godot = os.environ.get("GODOT", "godot")
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run([godot, "--headless", "--path", ROOT, "--audio-driver", "Dummy", "--script",
                        "tools/dump_graveyard_geometry.gd", "--", "--region=graveyard", "--nopop",
                        "--temporary-bag", "--out=" + folder],
                       check=True, timeout=300, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        parts = [line.split("\t") for line in
                 pathlib.Path(folder, "list.txt").read_text().splitlines()]
        read = lambda n: np.fromfile(f"{folder}/{n}.tris", np.float32).reshape(-1, 3, 3)
        ground = np.full((SIDE, SIDE), -99., np.float32)
        for n, name, surface, look in parts:
            if name == "SM_Ground" and surface == "Moor":
                heights(read(n), lambda z, x, y: np.maximum.at(ground, (z, x), y))
        masks = {}

        def mark(kind, n, low):
            mask = masks.setdefault(kind, np.zeros((SIDE, SIDE), bool))

            def hit(z, x, y):
                over = y - ground[z, x]
                ok = (over > low) & (over < HEAD)
                mask[z[ok], x[ok]] = True
            heights(read(n), hit)

        for n, name, surface, look in parts:
            if name == "SM_Buildings" and look not in ("m_ground", "m_bone", "m_canvas", "m_lampwarm"):
                mark("building", n, .45)
            elif name == "SM_Ground" and look in ("m_ashlar", "m_slate", "m_slatedark"):
                mark("wall", n, .3)
            elif name.startswith("GravePatch"):
                if look in ("m_barkthorn", "m_barkbone"):
                    mark("tree", n, .45)
                elif look == "m_rocktex":
                    mark("rock", n, .45)
                elif look in ("m_stonelight", "m_slatedark", "m_stonemoss"):
                    mark("stone", n, .6)
    centre = np.arange(SIDE) * CELL - HALF + CELL / 2
    building = ndimage.binary_fill_holes(masks["building"])
    for left, right, top, bottom in LANES:
        building[np.ix_((centre > top) & (centre < bottom), (centre > left) & (centre < right))] = False
    solid = at_least(masks["tree"], .2) | at_least(masks["rock"], 1.) | masks["wall"] | building
    stones = at_least(masks["stone"], .12) & ~solid
    radius = STONE_GAP / CELL
    reach = int(np.ceil(radius))
    y, x = np.ogrid[-reach:reach + 1, -reach:reach + 1]
    stones = ndimage.binary_dilation(stones, x * x + y * y <= radius * radius)
    data = {"solid": outlines(solid, .13), "stones": outlines(stones, .13)}
    OUT.write_text(json.dumps(data, separators=(",", ":")) + "\n")
    print({kind: len(shapes) for kind, shapes in data.items()}, OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
