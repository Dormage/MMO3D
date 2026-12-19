"""Check the model batch before moving it into the playable world."""
import json
from pathlib import Path
import struct

folder = Path(__file__).parents[2] / "assets/models/famnit"
keys = "jernej aleksandar niki domen blaz branko andrej iztok matjaz klen nino peter".split()
missing = []
for key in keys:
    path = folder / (key + ".glb")
    if not path.exists():
        missing.append(key)
        continue
    raw = path.read_bytes()
    magic, version, length, size, kind = struct.unpack_from("<4sIII4s", raw)
    assert (magic, version, length, kind) == (b"glTF", 2, len(raw), b"JSON"), key
    model = json.loads(raw[20:20+size])
    assert not model.get("animations"), key
    primitives = [p for m in model["meshes"] for p in m["primitives"]]
    assert primitives and all("COLOR_0" in p["attributes"] for p in primitives), key
    assert len({p["material"] for p in primitives}) == 1, key
    count = sum(model["accessors"][p["indices"]]["count"] for p in primitives)//3
    print(key, count, "triangles", "review geometry" if count > 15000 else "")
if missing:
    raise SystemExit("Awaiting exports for " + ", ".join(missing))
