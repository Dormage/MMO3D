"""Run after changing navigation grids. Bake one compact 2D chart per region."""
import base64
import io
import json
import struct
import sys
from pathlib import Path
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]


def chart(path):
    data = path.read_bytes()
    magic, length = struct.unpack_from(">II", data)
    assert magic == 0x4E415631 and data[8:8+length].decode() == path.stem
    step, services = struct.unpack_from(">I12xI", data, 8+length)
    offset = 28+length+16*services
    count, = struct.unpack_from(">I", data, offset)
    assert len(data) >= offset+4+28*count
    cells = memoryview(data)[offset+4:offset+4+28*count]
    def points():
        return struct.iter_unpack(">iii16x", cells)
    left = min(x for x, _, _ in points()) - 2
    top = min(y for _, y, _ in points()) - 2
    width = max(x for x, _, _ in points()) - left + 3
    height = max(y for _, y, _ in points()) - top + 3
    land = Image.new("L", (width, height))
    pixels = land.load()
    for x, y, z in points():
        pixels[x-left, y-top] = max(pixels[x-left, y-top], max(1, min(5, 3+z//2500)))
    # Muted relief and a narrow parchment edge along walls and shores.
    image = Image.new("P", land.size)
    image.putpalette([20,28,34, 50,57,51, 61,66,54, 75,78,61, 88,87,66, 104,98,73, 139,119,79])
    image.putdata([6 if value and not inner else value
                   for value, inner in zip(land.tobytes(),land.filter(ImageFilter.MinFilter(3)).tobytes())])
    buffer = io.BytesIO()
    image.save(buffer, "PNG", optimize=True)
    return dict(x=left, y=top, step=step, png=base64.b64encode(buffer.getvalue()).decode())


if __name__ == "__main__":
    registry = ROOT / "data/minimaps.json"
    charts = json.loads(registry.read_text()) if registry.exists() else {}
    stale = []
    for path in sorted((ROOT / "backend_v2/maps").glob("*.nav")):
        # build_dragon_lair_minimap.py owns the illustrated lair and review entries.
        if path.stem == "dragon_lair" and path.stem in charts:
            continue
        generated = chart(path)
        entry = charts.setdefault(path.stem, {})
        if any(entry.get(k) != v for k, v in generated.items()):
            stale.append(path.stem)
            entry.update(generated)
    if "--check" in sys.argv:
        if stale:
            sys.exit("Stale minimaps: " + ", ".join(stale))
    elif stale:
        registry.write_text(json.dumps(charts, indent=2) + "\n")
        print("Updated minimaps:", ", ".join(stale))
