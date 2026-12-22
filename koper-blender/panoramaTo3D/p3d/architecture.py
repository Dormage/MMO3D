"""Detail levels share a survey frame, wall apertures and one model recipe."""

import itertools
from contextvars import ContextVar

import numpy as np

level = ContextVar("building_lod", default=2)


def profiled(w, mat, x, X, z, Z, front, back, bevel=0.002, ends="bLRtu"):
    """Trim with a chamfer around the street-facing perimeter. Omit abutting end caps."""
    r = min(bevel, (X - x) / 3, (Z - z) / 3, (back - front) / 2) if w.b.lod == 0 else 0
    if r <= 0:
        w.box(mat, x, X, z, Z, front, back, faces="f" + ends)
        return
    w.box(mat, x, X, z, Z, front + r, back, faces=ends)
    w.rect(mat, x + r, X - r, z + r, Z - r, front)
    outer = [(x, z), (X, z), (X, Z), (x, Z)]
    inner = [(x + r, z + r), (X - r, z + r), (X - r, Z - r), (x + r, Z - r)]
    for i in range(4):
        pts = [w.pt(*p, front + r) for p in (outer[i - 1], outer[i])]
        pts += [w.pt(*p, front) for p in (inner[i], inner[i - 1])]
        w.b.poly3_out(mat, pts, w.n)


def pane(w, x, X, z, Z, depth, kind):
    """A distinct dielectric pane with a removable, explicitly inferred room recess."""
    b = w.b
    if "render_pane" not in b.materials:
        b.material(
            "render_pane", (244, 249, 250), rough=0.07, sem=("glass", "object", "glass")
        )
        b.finish("render_pane", "glass.clear", "glazing", finish="clear")
    if "render_room" not in b.materials:
        b.material("render_room", (88, 82, 74), sem=("plaster", "base", "concrete"))
        b.finish("render_room", "plaster.interior", "room_proxy")
    if "render_curtain" not in b.materials:
        b.material("render_curtain", (189, 180, 161), sem=("other", "object", None))
        b.finish("render_curtain", "fabric.curtain", "curtain")
    w.rect("render_pane", x, X, z, Z, depth)
    reach = min(0.85, 0.45 * (X - x))
    w.reveal("render_room", x, X, z, Z, depth + 0.006, depth + reach)
    w.rect("render_room", x, X, z, Z, depth + reach)
    if kind.startswith("blind"):
        stop = (z + Z) / 2 if kind == "blind_half" else z
        w.rect(
            "blind" if kind == "blind_half" and "blind" in b.materials else kind,
            x,
            X,
            stop,
            Z,
            depth + 0.045,
        )
    elif kind == "glass_curtain":
        for start in (x, x + (X - x) * 0.63):
            edges = np.linspace(start, start + (X - x) * 0.37, 13 if b.lod == 0 else 3)
            for i, (a, c) in enumerate(itertools.pairwise(edges)):
                d, e = depth + 0.10 + 0.035 * (i % 2), depth + 0.135 - 0.035 * (i % 2)
                b.poly3(
                    "render_curtain",
                    [w.pt(a, z, d), w.pt(c, z, e), w.pt(c, Z, e), w.pt(a, Z, d)],
                )


def opening(w, x, X, z, Z, at, depth, kind, count, f, transom=None, shop=False, frame_mat="frame"):
    """Return False for the original web detail or unsupported small apertures."""
    lod = w.b.lod
    if lod == 3:
        # Preserve the measured wall reveal and skip small frame detail.
        w.rect(kind, x, X, z, Z, depth)
        return True
    # Some survey recipes use a hairline frame to indicate an unframed recess.
    # A deep profile there would nearly coincide with the reveal.
    if lod == 2 or count < 1 or min((X - x) / count, Z - z) <= 2 * f or f <= 0.005:
        return False
    if kind in {
        "glass",
        "shop_glass",
        "loggia_glass",
        "glass_curtain",
        "blind",
        "blind_half",
        "blind_brown",
    }:
        pane(w, x, X, z, Z, depth, kind)
    else:
        w.rect(kind, x, X, z, Z, depth)
    front, back = depth - 0.048, depth - 0.008
    # The reveal already closes the four outer edges. Duplicate caps flicker.
    profiled(w, frame_mat, x, X, z, z + f, front, back, ends="bt")
    profiled(w, frame_mat, x, X, Z - f, Z, front, back, ends="bu")
    spans = [(x, x + f)]
    for i in range(1, count):
        s = x + (X - x) * i / count
        spans.append((s - f / 2, s + f / 2))
    spans.append((X - f, X))
    for a, c in spans:
        ends = "bR" if a == x else "bL" if c == X else "bLR"
        profiled(w, frame_mat, a, c, z + f, Z - f, front, back, ends=ends)
    if transom is not None and z + 1.5 * f < transom < Z - 1.5 * f:
        for (_, a), (c, _) in itertools.pairwise(spans):
            profiled(
                w,
                frame_mat,
                a,
                c,
                transom - f / 2,
                transom + f / 2,
                front,
                back,
                ends="btu",
            )
    if (
        lod == 0
        and not shop
        and Z - z < 1.95
        and depth - at > 0.06
        and kind.startswith(("glass", "blind"))
    ):
        profiled(
            w,
            w.mat,
            x + 0.008,
            X - 0.008,
            z + 0.007,
            z + 0.034,
            at - 0.04,
            depth - 0.055,
            0.004,
        )
    return True


def runoff(w, x, X, z, drop, depth=0, strength=0.18):
    """Add only where water staining is supported by evidence."""
    if w.b.lod != 0:
        return
    from .facade_materials import streak_decal

    seed = round(1000 * (x + 3 * z)) % 2147483647
    name = f"runoff_{seed % 4}_{round(strength * 100)}"
    if name not in w.b.materials:
        w.b.material(
            name,
            (88, 84, 78),
            texture=streak_decal(seed=seed % 4, strength=strength),
            uv="fit",
            sem=("grime_decal", "overlay", "concrete"),
        )
        w.b.finish(name, "weather.runoff", "overlay", condition="stained")
    w.rect(name, x, X, z - drop, z, depth - 0.008)


def ridge(b, mat, p, q, radius=0.105, pitch=0.37):
    """Segmented arched cap tiles on a measured ridge, in building-frame metres."""
    if b.lod > 1:
        return
    a, c = b.W(p), b.W(q)
    axis = c - a
    side = np.cross(axis, [0, 0, 1])
    if np.linalg.norm(side) < 1e-6 or radius <= 0 or pitch <= 0:
        raise ValueError("A ridge needs a horizontal span and positive dimensions")
    b.ridge_segments.append((a, c))
    side /= np.linalg.norm(side)
    up = np.cross(side, axis) / np.linalg.norm(axis)
    pieces = max(1, round(np.linalg.norm(axis) / pitch)) if b.lod == 0 else 1
    angles = np.linspace(0, np.pi, 9 if b.lod == 0 else 5)
    arc = np.cos(angles[:, None]) * side + np.sin(angles[:, None]) * up
    for i in range(pieces):
        start = a + axis * (i / pieces) + radius * arc
        end = a + axis * ((i + 1) / pieces) + (radius + 0.008) * arc
        for k in range(len(arc) - 1):
            b.poly3_out(
                mat,
                [start[k], end[k], end[k + 1], start[k + 1]],
                arc[k] + arc[k + 1],
                [[0, 0], [1, 0], [1, 1], [0, 1]],
            )
