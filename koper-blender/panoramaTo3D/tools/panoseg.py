"""What each panorama pixel shows, by a semantic segmentation network: road, sidewalk, terrain, car, person, pole, ...

    uv run python -m tools.panoseg <area folder, e.g. areas/nw-street> [--only PID ...] [--preview] [--mask-tiles]

So that the ground projections (tools.groundedit) can treat everything that stands on the ground and is not in the
lidar (cars, vans, people, bikes, billboards, sign posts) as an obstruction, like the lidar objects.
The panorama is cut into 8 perspective views looking 30 deg down (90 deg field of view, 45 deg apart) and one
looking straight down; each is segmented with SegFormer-B5 (B2 with --net b2) trained on Cityscapes (ONNX, run by OpenCV;
~/.cache/panoramaTo3D/segformer-b2-cityscapes.onnx, NVIDIA research licence: personal, non-commercial use) and the
labels are put back on the lower part of the panorama (each pixel from the view it is most central in).
Writes out/groundview/<area>/seg/<pano_id>.png: 2048 x 1024 label image (Cityscapes ids, 255 = above the band),
and with --preview <pano_id>_preview.jpg (labels over the panorama). Street View derived: local only.
Partial panoramas (sidecar panoramas/<pano_id>_medium.json with "grid" and "tiles_present") are black outside their
tiles: those pixels (and a 2 px rim) are labelled an obstruction ("car") as they are segmented, so the ground
projections, pose fits and the ground view never use the black; --mask-tiles does it for labels already written.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from tools.common import ROOT

MODELS = {"b2": "segformer-b2-cityscapes.onnx", "b5": "segformer-b5-cityscapes.onnx"}  # b5: the largest, ~3 s a view
MODEL = Path.home() / ".cache" / "panoramaTo3D" / MODELS["b5"]
LABELS = ["road", "sidewalk", "building", "wall", "fence", "pole", "traffic light", "traffic sign", "vegetation",
          "terrain", "sky", "person", "rider", "car", "truck", "bus", "train", "motorcycle", "bicycle"]
# what stands on the ground and hides it (vegetation is left to the lidar: low ground cover is often called vegetation)
OBSTRUCTION = {"building", "wall", "fence", "pole", "traffic light", "traffic sign", "person", "rider", "car", "truck",
               "bus", "train", "motorcycle", "bicycle"}
PALETTE = np.array([[128, 64, 128], [244, 35, 232], [70, 70, 70], [102, 102, 156], [190, 153, 153], [153, 153, 153],
                    [250, 170, 30], [220, 220, 0], [107, 142, 35], [152, 251, 152], [70, 130, 180], [220, 20, 60],
                    [255, 0, 0], [0, 0, 142], [0, 0, 70], [0, 60, 100], [0, 80, 100], [0, 0, 230], [119, 11, 32]],
                   np.uint8)
W, H = 2048, 1024  # label image
TOP = 0.42  # labels from 0.42 H down (about 14 deg above the horizon) to the bottom
VIEWS = [(yaw, -30.0, 90.0) for yaw in range(0, 360, 45)] + [(0.0, -90.0, 100.0)]
SIZE = 1024
MEAN, STD = np.array([0.485, 0.456, 0.406]), np.array([0.229, 0.224, 0.225])


def _basis(yaw, pitch):
    """Camera-frame axes of a view (pano camera frame: x right, y down, z forward = image centre)."""
    y, p = np.radians(yaw), np.radians(pitch)
    f = np.array([np.sin(y) * np.cos(p), -np.sin(p), np.cos(y) * np.cos(p)])
    r = np.array([np.cos(y), 0.0, -np.sin(y)])
    d = np.cross(f, r)
    if abs(pitch) > 89:  # straight down: keep "up" in the view pointing forward
        f, r, d = np.array([0, 1.0, 0]), np.array([1.0, 0, 0]), np.array([0, 0, -1.0])
        d = np.cross(f, r)
    return f, r, d


def _equirect_px(D, w, h):
    lon = np.arctan2(D[..., 0], D[..., 2])
    lat = np.arcsin(np.clip(-D[..., 1] / np.linalg.norm(D, axis=-1), -1, 1))
    return (lon / (2 * np.pi) + 0.5) * w - 0.5, (0.5 - lat / np.pi) * h - 0.5


def segment_pano(net, img):
    h, w = img.shape[:2]
    rows = np.arange(int(TOP * H), H)
    vv, uu = np.meshgrid(rows, np.arange(W), indexing="ij")
    lon = ((uu + 0.5) / W - 0.5) * 2 * np.pi
    lat = (0.5 - (vv + 0.5) / H) * np.pi
    Dq = np.stack([np.cos(lat) * np.sin(lon), -np.sin(lat), np.cos(lat) * np.cos(lon)], -1)
    best = np.full(Dq.shape[:2], -2.0)
    lab = np.full(Dq.shape[:2], 255, np.uint8)
    for yaw, pitch, fov in VIEWS:
        f, r, d = _basis(yaw, pitch)
        t = np.tan(np.radians(fov) / 2)
        g = (np.arange(SIZE) + 0.5) / SIZE * 2 - 1
        X, Y = np.meshgrid(g * t, g * t)
        D = f + X[..., None] * r + Y[..., None] * d
        mu, mv = _equirect_px(D, w, h)
        view = cv2.remap(img, mu.astype(np.float32), mv.astype(np.float32), cv2.INTER_AREA if w > 4 * SIZE else cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_WRAP)
        x = ((view.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1)[None].astype(np.float32)
        net.setInput(x)
        logits = net.forward()[0]  # (19, SIZE/4, SIZE/4)
        logits = np.stack([cv2.resize(c, (SIZE, SIZE), interpolation=cv2.INTER_LINEAR) for c in logits])
        vl = logits.argmax(0).astype(np.uint8)
        # back onto the label image: where this view is the most central one
        zf = Dq @ f
        cen = zf / np.linalg.norm(Dq, axis=-1)
        px = (Dq @ r) / np.maximum(zf, 1e-6) / t
        py = (Dq @ d) / np.maximum(zf, 1e-6) / t
        inside = (zf > 0) & (np.abs(px) < 1) & (np.abs(py) < 1) & (cen > best)
        ci = np.clip(((px + 1) / 2 * SIZE).astype(int), 0, SIZE - 1)
        ri = np.clip(((py + 1) / 2 * SIZE).astype(int), 0, SIZE - 1)
        lab[inside] = vl[ri[inside], ci[inside]]
        best[inside] = cen[inside]
    out = np.full((H, W), 255, np.uint8)
    out[rows[0]:] = lab
    return out


def obstruction_mask(lab, grow_px=2):
    """True where the label image shows something standing on the ground (OBSTRUCTION), grown a little."""
    ids = [LABELS.index(n) for n in OBSTRUCTION]
    m = np.isin(lab, ids).astype(np.uint8)
    if grow_px:
        m = cv2.dilate(m, np.ones((2 * grow_px + 1, 2 * grow_px + 1), np.uint8))
    return m > 0


def mask_tiles(lab, sidecar):
    """Label the pixels outside a partial panorama's tiles as an obstruction (Cityscapes "car"); lab (H, W) is changed
    in place and returned. sidecar: the panorama's <id>_medium.json ({"grid": [cols, rows], "tiles_present": [[c, r]]})."""
    meta = json.loads(Path(sidecar).read_text())
    if "grid" not in meta or "tiles_present" not in meta:
        return lab
    Hh, Ww = lab.shape
    gx, gy = meta["grid"]
    have = np.zeros((gy, gx), bool)
    for c, r in meta["tiles_present"]:
        have[r, c] = True
    miss = ~have[np.ix_(np.arange(Hh) * gy // Hh, np.arange(Ww) * gx // Ww)]
    miss = cv2.dilate(miss.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0  # JPEG and resampling bleed the black in
    lab[miss & (lab != 255)] = LABELS.index("car")
    return lab


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("area")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--redo", action="store_true")
    ap.add_argument("--net", default="b5", choices=sorted(MODELS))
    ap.add_argument("--mask-tiles", action="store_true", help="only mask partial panoramas' missing tiles in existing labels")
    a = ap.parse_args(argv)
    area = ROOT / a.area
    out = ROOT / "out" / "groundview" / area.name / "seg"
    out.mkdir(parents=True, exist_ok=True)
    if a.mask_tiles:
        n = 0
        for side in sorted((area / "panoramas").glob("*_medium.json")):
            pid = json.loads(side.read_text()).get("pano_id") or side.name[:-len("_medium.json")]
            f = out / f"{pid}.png"
            if f.exists():
                Image.fromarray(mask_tiles(np.asarray(Image.open(f)).copy(), side)).save(f)
                n += 1
        print(f"{n} partial panoramas masked")
        return
    net = cv2.dnn.readNetFromONNX(str(MODEL.parent / MODELS[a.net]))
    pids = [m["pano_id"] for m in json.loads((area / "panoramas.json").read_text())]
    if a.only:
        pids = [p for p in pids if any(p.startswith(o) for o in a.only)]
    for i, pid in enumerate(pids):
        f = out / f"{pid}.png"
        path = next(iter(sorted((area / "panoramas").glob(f"{pid}*.jpg"))), None)
        if path is None or (f.exists() and not a.redo and not a.preview):
            continue
        img = np.asarray(Image.open(path).convert("RGB"))
        lab = segment_pano(net, img) if a.redo or not f.exists() else np.asarray(Image.open(f)).copy()
        side = path.with_name(f"{pid}_medium.json")
        if side.exists():
            lab = mask_tiles(lab, side)
        Image.fromarray(lab).save(f)
        if a.preview:
            small = cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA)
            col = PALETTE[np.minimum(lab, 18)]
            ov = np.where((lab == 255)[..., None], small, (0.45 * small + 0.55 * col).astype(np.uint8))
            ov[obstruction_mask(lab) & ~obstruction_mask(lab, 0)] = (255, 255, 0)
            Image.fromarray(ov[int(TOP * H) - 40:]).save(out / f"{pid}_preview.jpg", quality=88)
        print(f"{i + 1}/{len(pids)} {pid}", flush=True)


if __name__ == "__main__":
    main()
