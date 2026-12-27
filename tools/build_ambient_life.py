"""Bake visual habitats from the shipped walk grids. Never alters gameplay data."""
import json
import random
import struct
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
# A repeated entry weights the local population. Birds forage in pairs.
BIOMES = {
    "town": ("dove", "rat", "dove"),
    "island": ("kite", "butterfly", "kite"),
    "graveyard": ("raven", "rat", "ghost"),
    "wetlands": ("azure", "azure", "dove"),
    "desert": ("skink", "skink", "kite"),
    "ruins2": ("raven", "ash", "rat"),
    "pines": ("jay", "butterfly", "butterfly"),
    "sobioor": ("bat", "skink", "ash"),
    "dragon_lair": ("bat", "ash"),
    "cave2": ("bat", "ghost"),
}


def read_grid(region):
    data = (ROOT / f"backend_v2/maps/{region}.nav").read_bytes()
    off = 12 + len(region)
    _, _, _, obstacles = struct.unpack_from(">4i", data, off)
    off += 16 + obstacles * 16
    count, = struct.unpack_from(">i", data, off)
    return np.frombuffer(data, ">i4", count * 7, off + 4).reshape(-1, 7)


def track(grid, start, axis, steps):
    """Clear straight line on both sides, so a startled animal can flee either way."""
    for side in (0, 1):
        idx = start
        for _ in range(steps):
            idx = grid[idx, 3 + axis * 2 + side]
            if idx < 0 or abs(grid[idx, 2] - grid[start, 2]) > 45:
                return False
    return True


def habitats(region):
    grid = read_grid(region)
    rng = random.Random(region)
    sites = []
    portals = json.loads((ROOT / "data/road_portals.json").read_text())["portals"]
    gates = [p["position"] for p in portals.values() if p["region"] == region]
    if region == "pines":
        gates.append([21, 0, -6])  # ritual circle

    def spaced(x, z, radius):
        return all((x - a)**2 + (z - b)**2 >= radius**2 for _, a, _, b, _ in sites)

    if region == "town":
        for x, z in [(-2.6, 2.4), (3.4, 1.5), (-14.4, 13.2), (9.3, 12.9), (-4.2, -6.4)]:
            sites.append(["butterfly", x, 0, z, 0])
        for name, x, y, z, *_ in json.loads((ROOT / "assets/worlds/town/greenmarch.json").read_text()):
            if (name.startswith(("Bloom", "Wildflower", "Cherry")) and
                    50 < max(abs(x), abs(z)) < 124 and spaced(x, z, 25)):
                sites.append(["butterfly", x, y, z, 0])
    if region == "cave2":
        for x, y, z, _ in json.loads((ROOT / "assets/worlds/cave2/lights.json").read_text()):
            if spaced(x, z, 29):
                sites.append(["ghost", x, round(y * .52, 2), z, 0])

    if region == "ruins2":
        gates.append([26, 0, -6])  # fallen timber in the courtyard
    if region in ("cave2", "dragon_lair"):
        gates.append([0, 0, 0])  # keep the central sigil clear

    for idx in rng.sample(range(len(grid)), 4000):
        cx, cz, height = map(int, grid[idx, :3])
        x, z = cx * .5 + .25, cz * .5 + .25
        if any((x - a)**2 + (z - b)**2 < 7**2 for a, _, b in gates):
            continue
        if not spaced(x, z, 12 if region == "dragon_lair" else 17):
            continue
        choices = BIOMES[region]
        if region == "desert" and abs(x) < 52 and -52 < z < 55:
            choices = ("rat", "dove")
        kind = rng.choice(choices)
        axis = rng.randrange(2)
        if kind in ("rat", "skink"):
            if not track(grid, idx, axis, 6):
                continue
        elif kind in ("jay", "dove", "kite", "raven"):
            if not track(grid, idx, axis, 2) or not track(grid, idx, 1-axis, 1):
                continue
        elif min(grid[idx, 3:]) < 0:
            continue
        sites.append([kind, x, height * .001, z, axis])
    return [[k, a, round(y, 3), b, d] for k, a, y, b, d in sites]


if __name__ == "__main__":
    with (ROOT / "data/ambient_life.json").open("w") as out:
        out.write("{\n")
        for index, name in enumerate(BIOMES):
            rows = habitats(name)
            print(name, len(rows), sorted(set(row[0] for row in rows)))
            if index:
                out.write(",\n")
            out.write(f'"{name}":[\n' + ",\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "]")
        out.write("\n}\n")
