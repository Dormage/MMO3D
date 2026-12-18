#!/usr/bin/env python3
"""Prepare elemental texture sets for the Black Dragon brood.

The three whelps reuse the exact Shadow Dragon geometry, rig and UVs.  Their
base maps start from the finished adult v2 obsidian maps and receive an
elemental highlight grade, so the body stays black while frost/fire/thunder
accents read on the scale ridges.  Optional element-coloured scale and membrane
emission maps are also authored from the shared normal maps for future VFX
tuning; the review materials use the base/roughness maps and coloured emissive
strips instead.

Nothing here overwrites the adult v2 maps.  Outputs go to
art/black_dragon/brood/textures.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "_dragon_lair" / "shadow_dragon" / "extracted"
ADULT = ROOT / "art" / "black_dragon" / "v2" / "textures"
OUT = ROOT / "art" / "black_dragon" / "brood" / "textures"
OUT.mkdir(parents=True, exist_ok=True)
RENDERS = ROOT / "art" / "black_dragon" / "brood" / "renders"
RENDERS.mkdir(parents=True, exist_ok=True)

# Same source-luminance windows as the adult build.
RANGES = {
    "scales": (0.30, 0.95),
    "plate": (0.70, 0.98),
    "horn": (0.40, 0.95),
    "membrane": (0.55, 0.95),
}

TARGETS = {
    "scales": 2048,
    "plate": 1024,
    "membrane": 2048,
    "horn": 1024,
    "eyeViolet": 1024,
}

DISPLAY = {
    "scales": "Scales",
    "plate": "Plates",
    "membrane": "Membrane",
    "horn": "Horn",
}

# Positions are source luminance t (0..1); values are sRGB.
# The mid-range stays very dark: the black-dragon read comes from the
# silhouette and the black/obsidian base, with elemental colour on the scale
# highlights and in the emissive seams.
# The base maps start from the finished adult v2 obsidian maps and receive an
# elemental grade.  Shadows stay close to black; scale ridges and membrane
# highlights take the element hue.  This preserves the black-dragon read.
BASE_TINT = {
    # Only the brightest scale/plate/membrane ridges take the element hue; the
    # body stays in the adult obsidian range.  Narrow masks keep the black-dragon
    # read instead of flooding the whole creature with colour.
    "Frost": {
        "shadow": (0.97, 1.00, 1.04),
        "scales": {"highlight": (0.45, 0.90, 1.45), "lo": 0.14, "hi": 0.26},
        "membrane": {"highlight": (0.55, 0.92, 1.35), "lo": 0.03, "hi": 0.07},
        "plate": {"highlight": (0.65, 0.92, 1.25), "lo": 0.15, "hi": 0.19},
        "horn": {"highlight": (0.65, 0.95, 1.30), "lo": 0.005, "hi": 0.012},
    },
    "Fire": {
        "shadow": (1.04, 0.98, 0.92),
        "scales": {"highlight": (1.50, 0.78, 0.55), "lo": 0.14, "hi": 0.26},
        "membrane": {"highlight": (1.25, 0.85, 0.65), "lo": 0.03, "hi": 0.07},
        "plate": {"highlight": (1.25, 0.88, 0.68), "lo": 0.15, "hi": 0.19},
        "horn": {"highlight": (1.25, 0.90, 0.75), "lo": 0.005, "hi": 0.012},
    },
    "Thunder": {
        "shadow": (1.03, 1.01, 0.92),
        "scales": {"highlight": (1.40, 1.20, 0.62), "lo": 0.14, "hi": 0.26},
        "membrane": {"highlight": (1.20, 1.10, 0.72), "lo": 0.03, "hi": 0.07},
        "plate": {"highlight": (1.20, 1.12, 0.75), "lo": 0.15, "hi": 0.19},
        "horn": {"highlight": (1.20, 1.10, 0.75), "lo": 0.005, "hi": 0.012},
    },
}

EMISSION_COLORS = {
    "Frost": {
        "scales": (0.36, 0.78, 1.00),
        "membrane": (0.28, 0.66, 0.95),
    },
    "Fire": {
        "scales": (1.00, 0.32, 0.035),
        "membrane": (1.00, 0.25, 0.025),
    },
    "Thunder": {
        "scales": (1.00, 0.80, 0.22),
        "membrane": (0.85, 0.68, 0.18),
    },
}

# Roughness trim per element.  Frost scales are a little smoother (icy sheen),
# fire scales a little rougher (soot and char), thunder in between.
ROUGH_TRIM = {
    "Frost": {"scales": (0.80, 0.00), "membrane": (0.92, 0.00)},
    "Fire": {"scales": (1.06, 0.025), "membrane": (1.02, 0.010)},
    "Thunder": {"scales": (0.94, -0.010), "membrane": (0.97, 0.000)},
}

EYE_RAMPS = {
    "Frost": [
        (0.00, (0.000, 0.000, 0.004)),
        (0.04, (0.004, 0.014, 0.028)),
        (0.16, (0.055, 0.210, 0.340)),
        (0.40, (0.310, 0.690, 0.890)),
        (0.75, (0.760, 0.960, 1.000)),
        (1.00, (1.000, 1.000, 1.000)),
    ],
    "Fire": [
        (0.00, (0.004, 0.000, 0.000)),
        (0.04, (0.020, 0.005, 0.002)),
        (0.16, (0.200, 0.035, 0.005)),
        (0.40, (0.740, 0.220, 0.020)),
        (0.75, (1.000, 0.650, 0.100)),
        (1.00, (1.000, 1.000, 0.760)),
    ],
    "Thunder": [
        (0.00, (0.000, 0.000, 0.000)),
        (0.04, (0.020, 0.018, 0.005)),
        (0.16, (0.220, 0.160, 0.030)),
        (0.40, (0.760, 0.580, 0.100)),
        (0.75, (1.000, 0.850, 0.350)),
        (1.00, (1.000, 1.000, 0.850)),
    ],
}


def read_rgb(path: Path) -> np.ndarray:
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(path)
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0


def read_source(name: str) -> np.ndarray:
    return read_rgb(SRC / f"{name}_x4.png")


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


def tint_base(element: str, key: str, img: np.ndarray) -> np.ndarray:
    """Grade the finished black-dragon map toward an element hue.

    Dark body stays obsidian; only the bright scale ridges, plate edges,
    membrane veins and horn tips pick up the element colour.
    """
    cfg = BASE_TINT[element][key]
    lum = rgb_luminance(img)
    mask = smoothstep((lum - cfg["lo"]) / max(cfg["hi"] - cfg["lo"], 1e-4))
    shadow = np.array(BASE_TINT[element]["shadow"], dtype=np.float32)[None, None, :]
    highlight = np.array(cfg["highlight"], dtype=np.float32)[None, None, :]
    factor = shadow * (1.0 - mask[..., None]) + highlight * mask[..., None]
    return np.clip(img * factor, 0.0, 1.0)


def normalize_normal(rgb: np.ndarray) -> np.ndarray:
    v = rgb * 2.0 - 1.0
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    v = v / np.maximum(n, 1e-6)
    return v * 0.5 + 0.5


def edge_mask(normal_img: np.ndarray, gain: float = 3.0) -> np.ndarray:
    """Silhouette of the scale ridges / membrane veins from the normal map.

    The mask follows real sculpted form, so it lines up with the geometry and
    the normal map instead of relying on screen-space or procedural noise.
    """
    nz = normal_img[..., 2] * 2.0 - 1.0
    return np.clip(((1.0 - nz) ** 2) * gain, 0.0, 1.0)


def save_rgb(name: str, img: np.ndarray) -> None:
    dst = OUT / name
    cv2.imwrite(
        str(dst),
        cv2.cvtColor((np.clip(img, 0.0, 1.0) * 255.0).round().astype(np.uint8), cv2.COLOR_RGB2BGR),
    )


def save_gray(name: str, img: np.ndarray) -> None:
    cv2.imwrite(str(OUT / name), (np.clip(img, 0.0, 1.0) * 255.0).round().astype(np.uint8))


def write_eye(element: str) -> None:
    img = read_rgb(ADULT / "BD2_Eye_BaseColor.png")
    t = np.clip(rgb_luminance(img) / 0.55, 0.0, 1.0)
    col = ramp(t, EYE_RAMPS[element])
    save_rgb(f"BM_{element}_Eye_BaseColor.png", col)


def write_variant_roughness(element: str) -> None:
    for key in ("scales", "membrane"):
        img = cv2.imread(str(ADULT / f"BD2_{DISPLAY[key]}_Roughness.png"), cv2.IMREAD_GRAYSCALE)
        if img is None:
            raise FileNotFoundError(ADULT / f"BD2_{DISPLAY[key]}_Roughness.png")
        r = img.astype(np.float32) / 255.0
        mul, bias = ROUGH_TRIM[element][key]
        save_gray(f"BM_{element}_{DISPLAY[key]}_Roughness.png", np.clip(r * mul + bias, 0.0, 1.0))


def main() -> None:
    # Shared normal and plate/horn roughness maps are reused from the adult
    # build so the whole brood stays on one physical scale pattern.
    for mat in ("Scales", "Membrane", "Plates", "Horn"):
        shutil.copy2(ADULT / f"BD2_{mat}_Normal.png", OUT / f"BM_Shared_{mat}_Normal.png")
        if mat in ("Plates", "Horn"):
            shutil.copy2(ADULT / f"BD2_{mat}_Roughness.png", OUT / f"BM_Shared_{mat}_Roughness.png")

    elements = ("Frost", "Fire", "Thunder")
    for element in elements:
        for key in ("scales", "plate", "membrane", "horn"):
            base = tint_base(element, key, read_rgb(ADULT / f"BD2_{DISPLAY[key]}_BaseColor.png"))
            save_rgb(f"BM_{element}_{DISPLAY[key]}_BaseColor.png", base)

        for key in ("scales", "membrane"):
            normal = normalize_normal(read_source(f"{key}_normal"))
            mask = edge_mask(normal, gain=2.0)
            emission = mask[..., None] * np.array(EMISSION_COLORS[element][key], dtype=np.float32)[None, None, :]
            save_rgb(f"BM_{element}_{DISPLAY[key]}_Emission.png", emission)

        write_variant_roughness(element)
        write_eye(element)
        print("WROTE", element, flush=True)

    # A visual contact sheet is useful when tuning the palettes; it is a QA
    # artefact, not a game texture.
    sheet_rows = []
    for element in elements:
        panels = []
        for key in ("Scales", "Membrane"):
            base = read_rgb(OUT / f"BM_{element}_{key}_BaseColor.png")
            emis = read_rgb(OUT / f"BM_{element}_{key}_Emission.png")
            # 384 px crops tiled into a 768 square so the pattern is readable.
            crop = base[:1024, :1024]
            b = cv2.resize(cv2.cvtColor(crop, cv2.COLOR_RGB2BGR), (384, 384), interpolation=cv2.INTER_AREA)
            e = cv2.resize(cv2.cvtColor(emis[:1024, :1024], cv2.COLOR_RGB2BGR), (384, 384), interpolation=cv2.INTER_AREA)
            b = np.clip(b * 255.0, 0, 255).astype(np.uint8)
            e = np.clip(e * 255.0, 0, 255).astype(np.uint8)
            panels.extend([b, e])
        sheet_rows.append(np.hstack(panels))
    # Label the sheet so it is obvious which panels are optional emission maps.
    cols = ["Scales base", "Scales emission (optional)", "Membrane base", "Membrane emission (optional)"]
    left = 110
    header = np.zeros((64, left + 4 * 384, 3), dtype=np.uint8)
    for i, label in enumerate(cols):
        cv2.putText(header, label, (left + i * 384 + 8, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (235, 235, 235), 1, cv2.LINE_AA)
    labeled_rows = []
    for element, row in zip(elements, sheet_rows):
        margin = np.zeros((384, left, 3), dtype=np.uint8)
        cv2.putText(margin, element, (10, 198), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (235, 235, 235), 2, cv2.LINE_AA)
        labeled_rows.append(np.hstack([margin, row]))
    sheet = np.vstack([header] + labeled_rows)
    cv2.imwrite(str(RENDERS / "brood_texture_contact_sheet.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 92])

    manifest = {
        "source": {
            "asset": "Shadow Dragon by vinish.dev",
            "url": "https://vinish.dev/free-3d-models/",
            "license": "CC BY 4.0",
            "modifications": (
                "rescaled for baby dragons; otherworldly frost/fire/thunder palettes; "
                "added elemental scale and membrane emission maps; variant roughness"
            ),
        },
        "elements": list(elements),
        "resolution": {
            "Scales": 2048,
            "Membrane": 2048,
            "Plates": 1024,
            "Horn": 1024,
            "Eye": 1024,
        },
        "shared_maps": [
            "BM_Shared_Scales_Normal.png",
            "BM_Shared_Membrane_Normal.png",
            "BM_Shared_Plates_Normal.png",
            "BM_Shared_Horn_Normal.png",
            "BM_Shared_Plates_Roughness.png",
            "BM_Shared_Horn_Roughness.png",
        ],
        "variant_maps": {
            element: [
                f"BM_{element}_Scales_BaseColor.png",
                f"BM_{element}_Scales_Emission.png",
                f"BM_{element}_Scales_Roughness.png",
                f"BM_{element}_Membrane_BaseColor.png",
                f"BM_{element}_Membrane_Emission.png",
                f"BM_{element}_Membrane_Roughness.png",
                f"BM_{element}_Plates_BaseColor.png",
                f"BM_{element}_Horn_BaseColor.png",
                f"BM_{element}_Eye_BaseColor.png",
            ]
            for element in elements
        },
        "emission_mask": "normal-map ridge mask ((1 - nz)^2 * 2.0), aligned to sculpted scales/veins",
        "material_usage": (
            "The review materials use the base and roughness maps plus the solid emissive strips; "
            "the *_Emission maps are optional extras for future VFX tuning and are deliberately not wired "
            "into the review materials to preserve the black-dragon read."
        ),
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print("DONE", OUT, "sheet", RENDERS / "brood_texture_contact_sheet.jpg", flush=True)


if __name__ == "__main__":
    main()
