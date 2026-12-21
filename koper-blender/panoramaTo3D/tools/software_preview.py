"""Small CPU depth-buffer previews for geometry checks in headless macOS jobs.

Uses the exported glTF geometry and base colours. No shadows, PBR lighting or
reflections. Keep Blender as the reference renderer when Metal is available.
"""

import json
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw


def unit(v):
    return v / max(np.linalg.norm(v), 1e-10)


def camera(shot, width, height):
    eye = np.asarray(shot["eye"], float)
    forward = unit(np.asarray(shot["target"]) - eye)
    if "ortho_scale" in shot:
        angle = shot.get("roll_deg", 0)
        right = np.array([np.cos(angle), np.sin(angle), 0])
        forward = np.array([0, 0, -1.0])
        scale = width / shot["ortho_scale"]
    else:
        right = unit(np.cross(forward, [0, 0, 1]))
        if not right.any():
            right = np.array([1.0, 0, 0])
        scale = width * 0.5 / np.tan(np.radians(shot.get("fov_deg", 60)) * 0.5)
    basis = np.array([right, np.cross(forward, right), forward])
    return eye, basis, scale


def preview(meshes, shot):
    w, h = shot.get("size", [1600, 1000])
    ratio = min(1.0, 960 / max(w, h))
    w, h = max(1, round(w * ratio)), max(1, round(h * ratio))
    eye, basis, scale = camera(shot, w, h)
    ortho = "ortho_scale" in shot
    pixels = np.full((h, w, 3), [206, 217, 226], dtype=np.uint8)
    depth = np.full((h, w), -np.inf)
    for mesh in meshes:
        # glTF is east/up/south. Shots use east/north/up.
        v = mesh.vertices[:, [0, 2, 1]] * [1, -1, 1]
        q = (v - eye) @ basis.T
        z = q[:, 2]
        inv = np.ones_like(z) if ortho else 1 / np.maximum(z, 0.01)
        xy = q[:, :2] * (inv * scale)[:, None] + [w / 2, h / 2]
        faces = mesh.faces
        tri = xy[faces]
        lo = np.maximum(0, np.floor(tri.min(1))).astype(int)
        hi = np.minimum([w, h], np.ceil(tri.max(1))).astype(int)
        visible = (hi > lo).all(1) & (z[faces].min(1) > 0.01)
        mat = getattr(mesh.visual, "material", None)
        color = getattr(mat, "baseColorFactor", None)
        factor = (
            np.ones(3)
            if color is None
            else (np.asarray(color[:3]) / 255.0) ** (1 / 2.2)
        )
        tex = getattr(mat, "baseColorTexture", None)
        uv = getattr(mesh.visual, "uv", None)
        colors = getattr(mesh.visual, "vertex_attributes", {}).get("color")
        if colors is None and mesh.visual.kind == "vertex":
            colors = mesh.visual.vertex_colors
        if colors is not None:
            colors = colors[:, :3].astype(float) / 255.0
        texture = (
            np.asarray(tex.convert("RGBA"))
            if tex is not None and uv is not None
            else None
        )
        light = 0.64 + 0.40 * np.abs(
            mesh.face_normals @ unit(np.array([0.6, 0.9, 0.5]))
        )
        for i in np.flatnonzero(visible):
            x, y = lo[i]
            X, Y = hi[i]
            a, b, c = tri[i]
            u, v = b - a, c - a
            det = u[0] * v[1] - u[1] * v[0]
            if abs(det) < 1e-7:
                continue
            j, k = np.ogrid[y:Y, x:X]
            dx, dy = k + 0.5 - a[0], j + 0.5 - a[1]
            l = (dx * v[1] - dy * v[0]) / det
            m = (dy * u[0] - dx * u[1]) / det
            f = faces[i]
            values = -z[f] if ortho else inv[f]
            d = values[0] + l * (values[1] - values[0]) + m * (values[2] - values[0])
            region = depth[y:Y, x:X]
            mask = (l >= 0) & (m >= 0) & (l + m <= 1) & (d > region)
            if not mask.any():
                continue
            rgb = 255 * factor
            if texture is not None or colors is not None:
                weights = (
                    np.stack((1 - l[mask] - m[mask], l[mask], m[mask]), 1) * inv[f]
                )
                weights /= weights.sum(1, keepdims=True)
            if texture is not None:
                coords = weights @ uv[f]
                th, tw = texture.shape[:2]
                px = texture[
                    ((-coords[:, 1] % 1) * th).astype(int) % th,
                    ((coords[:, 0] % 1) * tw).astype(int) % tw,
                ]
                opaque = px[:, 3] >= 128
                mask[mask] = opaque
                rgb = px[opaque, :3] * factor
                weights = weights[opaque]
            if colors is not None:
                # glTF COLOR_0 multiplies the sampled albedo in linear light.
                rgb = rgb * (weights @ colors[f]) ** (1 / 2.2)
            region[mask] = d[mask]
            pixels[y:Y, x:X][mask] = np.clip(rgb * light[i], 0, 255)
    image = Image.fromarray(pixels)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 110, 15), fill="#202020")
    draw.text((3, 1), "Software preview", fill="white")
    return image


def scene_meshes(scene):
    meshes = scene.dump()
    for mesh in meshes:
        # Trimesh drops the secondary colour attribute when copying textured
        # geometry to apply node transforms. Preserve the original vertex tint.
        original = scene.geometry[mesh.metadata["name"]].visual
        colors = getattr(original, "vertex_attributes", {}).get("color")
        if colors is not None:
            mesh.visual.vertex_attributes["color"] = colors
    return meshes


def render(glb, shots_json, outdir):
    meshes = scene_meshes(trimesh.load_scene(glb))
    log = []
    for shot in json.loads(Path(shots_json).read_text()):
        name = shot["name"]
        preview(meshes, shot).save(Path(outdir) / (name + ".png"))
        log.append("rendered " + name)
    return "\n".join(log)
