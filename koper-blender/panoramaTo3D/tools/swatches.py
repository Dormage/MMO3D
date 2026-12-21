"""Materials pass: each material's generated texture next to the photo patches it should look like.

    uv run python -m tools.swatches <model>

Reads SWATCHES = {material: [(WALL, S0, S1, Z0, Z1), ...]} from the model file (patches on the facade
sheets, coordinates as on the sheet grid). Roof patches come from the roof sheet (tools/roof.py):
("ROOF", A0, A1, B0, B1) in the building frame. For every material it writes one row into
out/<model>/swatches.jpg: the photo patches, then the generated texture at the same metric scale and
the same size, and prints the photo medians next to the material's colour.
Photos carry sun, shade and sky reflections; the generated material is a neutral version of the surface,
so aim for the middle of the photo patches, not the brightest one.
"""
from __future__ import annotations

import argparse
import json

import numpy as np
from PIL import Image, ImageDraw

from tools.common import Model

PX = 160  # swatch height in pixels

# Materials get the colour of the surface in full daylight, never the shaded colour: renderers add their own
# shadows. Shade in these photos is lit by blue skylight only; measured on this project's white render
# (sunlit [235, 222, 209] vs shaded [146, 153, 162] on the same wall) the shade-to-sun factors per channel are:
SHADE_TO_SUN = np.array([1.61, 1.45, 1.29])


def sunlit(meds, reflective=False):
    """Daylight colour from photo patches. A patch is taken as shaded when it is much darker than the brightest
    patch or has the blue cast of skylight (blue/red > 1.08); shaded patches are corrected with SHADE_TO_SUN.
    Reflective materials (glass) keep their photographed colour. Returns the median of the corrected patches."""
    meds = np.asarray(meds, float)
    if reflective:
        return np.median(meds, 0)
    lum = meds.mean(1)
    shaded = (lum < 0.75 * lum.max()) | (meds[:, 2] / np.maximum(meds[:, 0], 1) > 1.08)
    out = [m * SHADE_TO_SUN if sh else m for m, sh in zip(meds, shaded)]
    return np.clip(np.median(out, 0), 0, 255)


def texture_patch(spec, w_m, h_m, w_px, h_px):
    tex = spec.get("texture")
    if tex is None:
        return Image.new("RGB", (w_px, h_px), tuple(int(c) for c in spec["rgb"]))
    t = np.asarray(tex.convert("RGBA"), float)
    th, tw = t.shape[:2]
    xs = (np.arange(w_px) + 0.5) / w_px
    ys = (np.arange(h_px) + 0.5) / h_px
    if spec["uv"] == "fit":
        u, v = xs, ys
    elif spec["uv"] == "tile_u":
        u, v = xs * w_m / spec["tile"][0], ys
    else:
        u, v = xs * w_m / spec["tile"][0], ys * h_m / spec["tile"][1]
    px = (np.mod(u, 1.0) * tw).astype(int).clip(0, tw - 1)
    py = (np.mod(v, 1.0) * th).astype(int).clip(0, th - 1)
    out = t[py[:, None], px[None, :]]
    rgb, a = out[..., :3], out[..., 3:] / 255.0 * spec.get("alpha", 1.0)
    bg = np.array([90, 92, 96.0])  # what shows through a see-through material: a dark interior
    return Image.fromarray((rgb * a + bg * (1 - a)).astype(np.uint8))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    a = ap.parse_args(argv)
    m = Model(a.model)
    swatches = getattr(m.mod, "SWATCHES", {})
    if not swatches:
        raise SystemExit("no SWATCHES in the model file")
    B = m.mod.build()
    rows = []
    for mat, patches in swatches.items():
        spec = B.materials[mat]
        tiles, meds = [], []
        for wall, s0, s1, z0, z1 in patches:
            meta = json.loads((m.out / "sheets" / f"{wall}.json").read_text())
            im = np.asarray(Image.open(m.out / "sheets" / f"{wall}.png").convert("RGB"))
            if wall == "ROOF":  # (a0, a1, b0, b1) on the roof sheet: row = b, column = a
                t = meta["px"]
                x0, x1 = int((s0 - meta["a0"]) / t), int((s1 - meta["a0"]) / t)
                y0, y1 = int((z0 - meta["b0"]) / t), int((z1 - meta["b0"]) / t)
            else:
                t = meta["texel"]
                x0, x1 = int((s0 - meta["s0"]) / t), int((s1 - meta["s0"]) / t)
                y0, y1 = int((meta["z1"] - z1) / t), int((meta["z1"] - z0) / t)
            p = im[y0:y1, x0:x1]
            meds.append(np.median(p.reshape(-1, 3), 0))
            scale = PX / p.shape[0]
            tiles.append(Image.fromarray(p).resize((max(1, int(p.shape[1] * scale)), PX)))
        w_m, h_m = patches[0][2] - patches[0][1], patches[0][4] - patches[0][3]
        gen = texture_patch(spec, w_m, h_m, max(1, int(PX * w_m / h_m)), PX)
        width = sum(t.width for t in tiles) + gen.width + 12 * (len(tiles) + 1) + 260
        row = Image.new("RGB", (width, PX + 26), "white")
        x = 0
        for tl in tiles:
            row.paste(tl, (x, 0))
            x += tl.width + 12
        x += 12
        row.paste(gen, (x, 0))
        med = sunlit(meds, reflective="glass" in mat) if patches[0][0] != "ROOF" else np.median(np.array(meds), 0)
        d = ImageDraw.Draw(row)
        d.text((4, PX + 6), f"{mat}: photo patches (left), generated (right)", fill="black")
        d.text((x + gen.width + 10, 10), f"daylight colour {med.astype(int).tolist()}", fill="black")
        d.text((x + gen.width + 10, 30), f"material rgb {list(spec['rgb'])}", fill="black")
        d.text((x + gen.width + 10, 50), f"alpha {spec.get('alpha', 1.0)} uv {spec['uv']} tile {spec['tile']}", fill="black")
        rows.append(row)
        print(f"{mat:14s} photo medians {[v.astype(int).tolist() for v in meds]} -> daylight {med.astype(int).tolist()};  material {list(spec['rgb'])}")
    W = max(r.width for r in rows)
    sheet = Image.new("RGB", (W, sum(r.height for r in rows)), "white")
    y = 0
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height
    sheet.save(m.out / "swatches.jpg", quality=90)
    print(f"wrote {m.out / 'swatches.jpg'}")


if __name__ == "__main__":
    main()
