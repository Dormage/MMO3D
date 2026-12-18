#!/usr/bin/env python3
"""Prepare the high-resolution Black Dragon v2 PBR texture set.

Base maps come from the CC-BY 4.0 "Shadow Dragon" asset by vinish.dev, upscaled
4x with Real-ESRGAN (tools/../_dragon_lair/upscale_textures.py) and stored under
_dragon_lair/shadow_dragon/extracted.  This script remaps them to an
obsidian / blue-violet palette and authors roughness maps.

Outputs PNG files to art/black_dragon/v2/textures.  Sizes:
  Scales    2048
  Membrane  2048
  Plates    1024
  Horn      1024
  Eye       1024
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "_dragon_lair" / "shadow_dragon" / "extracted"
OUT = ROOT / "art" / "black_dragon" / "v2" / "textures"
OUT.mkdir(parents=True, exist_ok=True)

# sepia-free colour ramps: positions are luminance t (0..1), values are sRGB
RAMPS = {
    "scales": [
        (0.00, (0.006, 0.007, 0.010)),
        (0.42, (0.035, 0.037, 0.047)),
        (0.78, (0.145, 0.135, 0.170)),
        (1.00, (0.300, 0.265, 0.315)),
    ],
    "plate": [
        (0.00, (0.004, 0.004, 0.006)),
        (0.42, (0.022, 0.024, 0.029)),
        (0.78, (0.090, 0.087, 0.105)),
        (1.00, (0.190, 0.175, 0.205)),
    ],
    "horn": [
        (0.00, (0.002, 0.002, 0.003)),
        (0.45, (0.014, 0.013, 0.017)),
        (0.80, (0.055, 0.050, 0.065)),
        (1.00, (0.160, 0.145, 0.180)),
    ],
    "membrane": [
        (0.00, (0.006, 0.003, 0.009)),
        (0.42, (0.028, 0.016, 0.033)),
        (0.78, (0.080, 0.040, 0.090)),
        (1.00, (0.170, 0.085, 0.190)),
    ],
}

# t-min / t-max used to remap the source luminance to 0..1
RANGES = {
    "scales": (0.30, 0.95),
    "plate": (0.70, 0.98),
    "horn": (0.40, 0.95),
    "membrane": (0.55, 0.95),
}

DISPLAY = {
    "scales": "Scales",
    "plate": "Plates",
    "membrane": "Membrane",
    "horn": "Horn",
    "eyeViolet": "Eye",
}

TARGETS = {
    "scales": 2048,
    "scales_normal": 2048,
    "plate": 1024,
    "plate_normal": 1024,
    "membrane": 2048,
    "membrane_normal": 2048,
    "horn": 1024,
    "horn_normal": 1024,
    "eyeViolet": 1024,
}


def read_rgb(name: str) -> np.ndarray:
    path = SRC / f"{name}_x4.png"
    if not path.exists():
        # graceful fallback if a texture was not upscaled
        path = SRC / f"{name}.jpg"
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(path)
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0


def rgb_luminance(rgb: np.ndarray) -> np.ndarray:
    return 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]


def smoothstep(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def ramp(t: np.ndarray, stops: list[tuple[float, tuple[float, float, float]]]) -> np.ndarray:
    xs = np.array([s[0] for s in stops], dtype=np.float32)
    cs = np.array([s[1] for s in stops], dtype=np.float32)
    out = np.empty(t.shape + (3,), dtype=np.float32)
    for c in range(3):
        out[..., c] = np.interp(t, xs, cs[:, c])
    return out


def periodic_noise(shape: tuple[int, int], seed: int, feature: float) -> np.ndarray:
    """Periodic, tile-safe smooth noise in [-1, 1]."""
    rng = np.random.default_rng(seed)
    white = rng.standard_normal(shape).astype(np.float32)
    f = np.fft.rfft2(white)
    fy = np.fft.fftfreq(shape[0])[:, None]
    fx = np.fft.rfftfreq(shape[1])[None, :]
    filt = np.exp(-((fx * fx + fy * fy) * (feature * feature)))
    n = np.fft.irfft2(f * filt, s=shape)
    n -= n.mean()
    n /= max(float(n.std()), 1e-6)
    return np.clip(n / 2.5, -1.0, 1.0)


def colorize(name: str, img: np.ndarray) -> np.ndarray:
    key = name.replace("_normal", "")
    lum = rgb_luminance(img)
    lo, hi = RANGES[key]
    t = np.clip((lum - lo) / (hi - lo), 0.0, 1.0)
    # Mild contrast curve keeps the scale boundary dark but gives plate centers
    # enough separation to survive the obsidian remap.
    t = smoothstep(t * 1.08 - 0.04)
    col = ramp(t, RAMPS[key])

    # Subtle large-scale blue/violet drift, wrap-safe.  This keeps the huge
    # amount of UV tiling from looking mechanically uniform.
    n1 = periodic_noise(col.shape[:2], 1101 + len(key), 2.2)
    n2 = periodic_noise(col.shape[:2], 2203 + len(key), 0.45)
    drift = (0.55 * n1 + 0.45 * n2)
    tint = np.array([0.97, 0.98, 1.06], dtype=np.float32)
    col *= 1.0 + drift[..., None] * 0.075
    col *= tint[None, None, :]

    # Very light micro variation; the source scale mottling remains dominant.
    col = np.clip(col, 0.0, 1.0)
    return col


def normal_components(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    v = rgb * 2.0 - 1.0
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    n = np.maximum(n, 1e-6)
    v = v / n
    return v[..., 0], v[..., 1], v[..., 2]


def normalize_normal(rgb: np.ndarray) -> np.ndarray:
    nx, ny, nz = normal_components(rgb)
    out = np.stack([nx, ny, nz], axis=-1) * 0.5 + 0.5
    return np.clip(out, 0.0, 1.0)


def roughness_map(name: str, base_img: np.ndarray | None, normal_img: np.ndarray) -> np.ndarray:
    key = name
    h, w = normal_img.shape[:2]
    nz = normal_components(normal_img)[2]
    if base_img is not None:
        lum = rgb_luminance(base_img)
        lo, hi = RANGES[key]
        t = np.clip((lum - lo) / (hi - lo), 0.0, 1.0)
    else:
        t = np.full((h, w), 0.5, dtype=np.float32)
    n = periodic_noise((h, w), 3307 + len(key), 0.7)

    if key == "scales":
        r = 0.55 - 0.30 * t + 0.18 * (1.0 - nz) + 0.04 * n
    elif key == "plate":
        r = 0.50 - 0.25 * t + 0.14 * (1.0 - nz) + 0.04 * n
    elif key == "horn":
        r = 0.50 - 0.22 * t + 0.12 * (1.0 - nz) + 0.04 * n
    elif key == "membrane":
        r = 0.74 - 0.15 * t + 0.08 * (1.0 - nz) + 0.05 * n
    else:
        r = np.full((h, w), 0.4, dtype=np.float32)
    return np.clip(r, 0.12, 0.92)


def save_rgb(name: str, img: np.ndarray) -> None:
    dst = OUT / name
    # PNG is lossless and appropriate for both colour and normal maps.
    cv2.imwrite(str(dst), cv2.cvtColor((np.clip(img, 0.0, 1.0) * 255.0).round().astype(np.uint8), cv2.COLOR_RGB2BGR))


def save_gray(name: str, img: np.ndarray) -> None:
    dst = OUT / name
    cv2.imwrite(str(dst), (np.clip(img, 0.0, 1.0) * 255.0).round().astype(np.uint8))


def seam_metric(img: np.ndarray) -> dict[str, float]:
    g = img if img.ndim == 2 else rgb_luminance(img)
    return {
        "h_seam": float(np.abs(g[:, 0] - g[:, -1]).mean()),
        "v_seam": float(np.abs(g[0, :] - g[-1, :]).mean()),
        "h_typ": float(np.abs(np.diff(g, axis=1)).mean()),
        "v_typ": float(np.abs(np.diff(g, axis=0)).mean()),
    }


def main() -> None:
    manifest = {
        "palette": "obsidian with blue-violet highlight drift",
        "source": "Shadow Dragon by vinish.dev (CC BY 4.0), 4x Real-ESRGAN upscale",
        "sets": {},
    }
    for key, size in TARGETS.items():
        img = read_rgb(key)
        if key.endswith("_normal"):
            img = normalize_normal(img)
            save_rgb(f"BD2_{DISPLAY[key.replace('_normal', '')]}_Normal.png", img)
        elif key == "eyeViolet":
            # Keep the iris map; slightly deepen the dark surround and lift the iris.
            lum = rgb_luminance(img)[..., None]
            img = np.clip(img * (0.55 + 0.60 * lum), 0.0, 1.0)
            save_rgb("BD2_Eye_BaseColor.png", img)
        else:
            col = colorize(key, img)
            save_rgb(f"BD2_{DISPLAY[key]}_BaseColor.png", col)
            # roughness needs its corresponding normal map
            nimg = read_rgb(key + "_normal")
            nimg = normalize_normal(nimg)
            r = roughness_map(key, img, nimg)
            save_gray(f"BD2_{DISPLAY[key]}_Roughness.png", r)
        print("WROTE", key, img.shape, flush=True)

    # Summary metrics for tiling sanity.
    for key in ["scales", "plate", "membrane", "horn"]:
        img = read_rgb(key)
        m = seam_metric(img)
        manifest["sets"][key] = {"size": TARGETS[key], "source_seams": m}
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print("DONE", OUT, flush=True)


if __name__ == "__main__":
    main()
