"""A bold sans font on this machine (Mac or the Linux compute host), for generated sign faces and road text."""
from __future__ import annotations

from pathlib import Path

BOLD_CANDIDATES = (
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
)


def bold_font() -> str:
    for c in BOLD_CANDIDATES:
        if Path(c).exists():
            return c
    raise FileNotFoundError("no bold sans font found; add one to p3d/fonts.py BOLD_CANDIDATES")
