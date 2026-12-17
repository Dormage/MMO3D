"""Run after changing navigation grids. Bake one compact 2D chart per region."""
import base64
import io
import json
import struct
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
    charts = {p.stem: chart(p) for p in sorted((ROOT/"server/maps").glob("*.nav"))}
    (ROOT/"data/minimaps.json").write_text(json.dumps(charts, indent=2)+"\n")
