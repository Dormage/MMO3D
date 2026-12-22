"""Where on the ground each comment from the comparison page points: the clicked pixel cast onto the terrain.

    uv run python -m tools.commentpoints [--model nw_street_ground]

Reads out/ground_compare/comments.json (the user's pins: view, x, y as fractions of the image) and the cameras
of the check views (out/ground_compare/views/<version>/shots.json), and writes
out/ground_compare/comments_located.json: every comment with "ab" (the ground point under the pin, model frame),
"camera_ab", "range_m" and a "topic" guess (kerb, surface, grass, marking, furniture, path, vegetation, other).
Replies carry the text of the note they answer. A pin on a top-down tile maps straight to (a, b).
"""
from __future__ import annotations

import argparse
import importlib
import json
import re

import numpy as np

from p3d.area import Area
from tools.common import ROOT

OUT = ROOT / "out" / "ground_compare"
TOPICS = [
    ("marking", r"marking|paint|line|zebra|45|diagonal|angle of road"),
    ("furniture", r"\bsigns?\b|\blights?\b|lightpole|lamp|pole|manhole|mahole|service|hydrant|bollard|chain|trash|\bbin|doggy|\bposts?\b"),
    ("kerb", r"kerb|curb"),
    ("grass", r"grass|dirt"),
    ("path", r"path|cycle|cyle|bike|footpath|concrete|tiles|border"),
    ("surface", r"asphal|patch|crack|texture|colou?r|rough"),
    ("vegetation", r"bush|tree|hedge"),
]


def topic(text):
    t = text.lower()
    return [k for k, rx in TOPICS if re.search(rx, t)] or ["other"]


def cast(eye, target, fov, size, x, y, T, F):
    W, H = size
    fwd = np.asarray(target, float) - eye
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, [0, 0, 1.0])
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    f = (W / 2) / np.tan(np.radians(fov) / 2)
    ray = fwd * f + right * (x * W - W / 2) - up * (y * H - H / 2)
    ray /= np.linalg.norm(ray)
    for s in np.arange(0.5, 120, 0.05):
        q = eye + s * ray
        if q[2] <= T(q[None, :2])[0]:
            return F.to_frame(q)[:2], s
    return None, None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="nw_street_ground")
    a = ap.parse_args(argv)
    mod = importlib.import_module(f"models.{a.model}")
    area = Area(ROOT / mod.AREA)
    F, T = mod.FRAME, area.terrain
    A0, A1, B0, B1 = mod.EXTENT
    shots = {}
    for v in sorted((OUT / "views").iterdir()):
        if (v / "shots.json").exists():
            for s in json.loads((v / "shots.json").read_text()):
                shots.setdefault(s["name"], s)
    comments = json.loads((OUT / "comments.json").read_text())
    autos = {}
    if (OUT / "auto_comments.json").exists():
        autos = {c["cid"]: c for c in json.loads((OUT / "auto_comments.json").read_text()) if "cid" in c}
    byid = {c["cid"]: c for c in comments}
    out = []
    for c in comments:
        e = dict(c)
        e["topic"] = topic(c["text"])
        if c.get("reply_to"):
            parent = byid.get(c["reply_to"]) or autos.get(c["reply_to"]) or {}
            e["answers"] = {"author": parent.get("author"), "text": parent.get("text")}
            e["topic"] = sorted(set(e["topic"] + topic(parent.get("text", "") or "")) - {"other"}) or ["other"]
        v = c["view"]
        if v.startswith("top_"):
            name = v[4:]
            j, i = int(name[1]), int(name[2])
            ta, tb = A0 + 25 * i, B0 + 25 * j
            a0, b0 = max(ta - 3, A0), max(tb - 3, B0)
            a1, b1 = min(ta + 28, A1), min(tb + 28, B1)
            if c.get("x") is not None:
                e["ab"] = [round(a0 + c["x"] * (a1 - a0), 1), round(b0 + c["y"] * (b1 - b0), 1)]
        elif v in shots:
            s = shots[v]
            eye = np.asarray(s["eye"], float)
            e["camera_ab"] = F.to_frame(eye)[:2].round(1).tolist()
            x, y = (c["x"], c["y"]) if c.get("x") is not None else (0.5, 0.6)
            ab, rng = cast(eye, s["target"], s["fov_deg"], s["size"], x, y, T, F)
            if ab is not None:
                e["ab"] = ab.round(1).tolist()
                e["range_m"] = round(float(rng), 1)
            if c.get("x") is None:
                e["ab_note"] = "no pin: point in the middle of the view"
        out.append(e)
    (OUT / "comments_located.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    from collections import Counter
    print(len(out), "comments;", sum("ab" in e for e in out), "located;", Counter(t for e in out for t in e["topic"]))


if __name__ == "__main__":
    main()
