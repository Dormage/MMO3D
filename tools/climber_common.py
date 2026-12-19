"""Shared material/export support for the climber asset.

The geometry helpers come from :mod:`explorer_common`; this module only swaps
the texture directory, output directories, material prefix and the small
material table so the climber stays isolated from the delivered explorer set.

Run this module through a headless Blender build, never as a standalone script.
"""

from pathlib import Path

import bpy

import explorer_common as ec

ROOT = Path(__file__).resolve().parents[1]
TEX_DIR = ROOT / "art" / "climber" / "textures"
ASSET_DIR = ROOT / "assets" / "models" / "climber"
ART_DIR = ROOT / "art" / "climber"

MATERIAL_PREFIX = "Climber_"

# short material name -> (image stem, normal strength, world tile metres)
TEXTURED = {
    "Skin": ("skin", 0.18, 0.46),
    "Hair": ("hair_bright", 0.52, 0.145),
    "Tee": ("tee", 0.86, 0.43),
    "Pants": ("pants", 0.86, 0.47),
    "Webbing": ("webbing", 0.82, 0.075),
    "Rope": ("rope_climb", 0.96, 0.24),
    "Wood": ("wood", 0.80, 0.58),
    "Canvas": ("canvas", 0.86, 0.32),
}

# Matched roughness for the textured set.  The geometry helpers interpolate
# box-projected UVs with the tile column from TEXTURED above.
TEXTURE_ROUGHNESS = {
    "Skin": 0.58,
    "Hair": 0.73,
    "Tee": 0.88,
    "Pants": 0.86,
    "Webbing": 0.80,
    "Rope": 0.84,
    "Wood": 0.72,
    "Canvas": 0.88,
}

# Short names -> (sRGB hex, roughness, metallic, alpha, emission hex, strength)
FLAT = dict(ec.FLAT)
FLAT.update({
    # Metal hardware is raw aluminium, not brass.  F0 stays bright.
    "Aluminum": ("b7bcc2", 0.27, 1.0, 1.0, None, 0.0),
    "Chalk": ("e9e3d2", 0.95, 0.0, 1.0, None, 0.0),
    # Warm mid-brown eyes.
    "Iris": ("87552b", 0.22, 0.0, 1.0, None, 0.0),
    "PrintWhite": ("eee6d0", 0.82, 0.0, 1.0, None, 0.0),
    "SlingOrange": ("e36a1d", 0.78, 0.0, 1.0, None, 0.0),
    "ShoeAccent": ("1b6a71", 0.62, 0.0, 1.0, None, 0.0),
    "WebbingDark": ("242628", 0.82, 0.0, 1.0, None, 0.0),
    "Rubber": ("1f1e1b", 0.74, 0.0, 1.0, None, 0.0),
    "BoardRecess": ("332416", 0.88, 0.0, 1.0, None, 0.0),
})

EC = ec
_IMAGE_CACHE = {}


def _load_image(filename, data=False):
    """Load and pack a climber texture with a charged image name."""
    key = (filename, bool(data))
    if key in _IMAGE_CACHE:
        return _IMAGE_CACHE[key]
    path = TEX_DIR / filename
    if not path.exists():
        raise FileNotFoundError("missing climber texture: %s" % path)
    img = bpy.data.images.load(str(path), check_existing=False)
    img.name = (MATERIAL_PREFIX + filename.replace(".png", "")
                .replace("_", " ").title().replace(" ", "_"))
    img.colorspace_settings.name = "Non-Color" if data else "sRGB"
    img.use_fake_user = True
    img.pack()
    _IMAGE_CACHE[key] = img
    return img


def ensure_material(short):
    """Create the climber material for a short asset name."""
    name = MATERIAL_PREFIX + short
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing

    mat = bpy.data.materials.new(name)
    mat.use_fake_user = True
    nt, bsdf = ec._principled(mat)
    bsdf.inputs["IOR"].default_value = 1.5
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.5

    if short in TEXTURED:
        stem, normal_strength, _tile = TEXTURED[short]
        albedo = _load_image(stem + ".png")
        normal = _load_image(stem + "_normal.png", data=True)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.name = "Albedo"
        tex.label = short + " albedo"
        tex.image = albedo
        tex.extension = "REPEAT"
        tex.interpolation = "Linear"
        tex.location = (-450, 260)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.name = "Normal"
        ntex.label = short + " normal"
        ntex.image = normal
        ntex.extension = "REPEAT"
        ntex.location = (-450, -40)
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.name = "NormalMap"
        nmap.space = "TANGENT"
        nmap.inputs["Strength"].default_value = normal_strength
        nmap.location = (-160, -40)
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
        bsdf.inputs["Roughness"].default_value = TEXTURE_ROUGHNESS[short]
        bsdf.inputs["Metallic"].default_value = 0.0
        mat.diffuse_color = (0.45, 0.42, 0.35, 1.0)
    else:
        hex_color, roughness, metallic, alpha, emission, emission_strength = FLAT[short]
        col = ec.linear_from_hex(hex_color)
        bsdf.inputs["Base Color"].default_value = (*col, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Alpha"].default_value = alpha
        mat.diffuse_color = (*col, alpha)
        if emission is not None:
            em = ec.linear_from_hex(emission)
            bsdf.inputs["Emission Color"].default_value = (*em, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission_strength
        if alpha < 1.0:
            try:
                mat.surface_render_method = "BLENDED"
            except Exception:
                pass
            try:
                mat.use_backface_culling = False
            except Exception:
                pass
    return mat


# Reconfigure the shared module for this isolated asset family.
ec.TEX_DIR = TEX_DIR
ec.ASSET_DIR = ASSET_DIR
ec.ART_DIR = ART_DIR
ec.MATERIAL_PREFIX = MATERIAL_PREFIX
ec.TEXTURED = TEXTURED
ec.FLAT = FLAT
ec.UNIQUE = {}
ec._load_image = _load_image
ec.ensure_material = ensure_material

# Re-export the geometry/export API used by the builder.
MeshBuilder = ec.MeshBuilder
add_text = ec.add_text
reset_scene = ec.reset_scene
profile_at = ec.profile_at
export_asset = ec.export_asset
glb_report = ec.glb_report
print("CLIMBER_COMMON texture_dir=%s asset_dir=%s" % (TEX_DIR, ASSET_DIR))
