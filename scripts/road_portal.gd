extends Node3D
## Reusable 0.4x Black Dragon Lair portal for the road network.
##
## The lair portal is four meshes embedded in the lair GLB, not a standalone
## scene.  This prefab extracts those meshes and their Godot material shaders
## once, then every road portal shares the same geometry.  The portal is
## vertical, its local front is -Z, and the click proxy is on physics layer 5
## (bit 16) so the ordinary ground/service pick rays never see it.

const GLB_UTIL := preload("res://scripts/glb_util.gd")
const PORTAL_SHADER := preload("res://shaders/dragon_lair_portal.gdshader")
const CRYSTAL_SHADER := preload("res://shaders/lair_crystal.gdshader")
const RUNE_SHADER := preload("res://shaders/lair_rune.gdshader")
const LAIR_PATH := "res://assets/worlds/dragon_lair/dragon_lair.glb"
const PORTAL_Z := 43.0
const CLICK_LAYER := 16

const CRYSTAL_DEFS := {
	"Lair_ShardViolet": {
		"body": Vector3(0.20, 0.072, 0.48), "deep": Vector3(0.020, 0.006, 0.060),
		"rim": Vector3(0.72, 0.50, 1.00), "glow": Vector3(0.36, 0.080, 1.00),
		"base": 0.32, "edge": 0.88,
	},
	"Lair_ShardBlue": {
		"body": Vector3(0.060, 0.16, 0.42), "deep": Vector3(0.006, 0.020, 0.075),
		"rim": Vector3(0.45, 0.80, 1.00), "glow": Vector3(0.07, 0.36, 1.00),
		"base": 0.30, "edge": 0.82,
	},
	"Lair_ShardPale": {
		"body": Vector3(0.38, 0.30, 0.58), "deep": Vector3(0.085, 0.060, 0.18),
		"rim": Vector3(0.88, 0.80, 1.00), "glow": Vector3(0.58, 0.44, 1.00),
		"base": 0.36, "edge": 0.94,
	},
}
const RUNE_DEFS := {
	"Lair_GlyphViolet": {"tint": Vector3(0.34, 0.08, 1.00), "energy": 0.64},
	"Lair_GlyphCyan": {"tint": Vector3(0.06, 0.38, 1.00), "energy": 0.58},
}

static var _parts: Array = []
static var _cache_built := false
static var _shader_materials: Dictionary = {}

var portal_scale := 0.4
var portal_id := ""
var link_id := ""
var target := ""
var target_name := ""
var site := Vector3.ZERO
var approach := Vector3.ZERO
var arrival := Vector3.INF
var body: StaticBody3D
var label: Label3D


func _ready() -> void:
	_build_cache()
	_build()


func _build_cache() -> void:
	if _cache_built:
		return
	_cache_built = true
	var lair := GLB_UTIL.instantiate_raw(LAIR_PATH)
	if lair == null:
		push_error("road_portal: cannot load %s" % LAIR_PATH)
		return
	for spec in [["SM_Portal", "portal"], ["SM_PortalSurface", "surface"], ["SM_PortalProps", "props"]]:
		var src := lair.find_child(spec[0], true, false) as MeshInstance3D
		if src == null or src.mesh == null:
			push_warning("road_portal: lair node %s missing" % spec[0])
			continue
		var materials: Array = []
		for i in src.mesh.get_surface_count():
			var base := src.mesh.surface_get_material(i) as StandardMaterial3D
			materials.append(_material_for(base, spec[1]))
		# The raw lair scene is not in the tree, so global_transform is not
		# available.  Compose the node chain's local transforms instead.
		var xf := Transform3D.IDENTITY
		var node: Node = src
		while node != null and node != lair:
			if node is Node3D:
				xf = (node as Node3D).transform * xf
			node = node.get_parent()
		_parts.append({
			"mesh": src.mesh,
			"transform": xf,
			"materials": materials,
			"kind": spec[1],
		})
	lair.queue_free()


func _material_for(base: StandardMaterial3D, kind: String) -> Material:
	if base == null:
		return null
	var nm := String(base.resource_name)
	if kind == "surface" or nm.contains("PortalSurface"):
		var tex: Texture2D = base.emission_texture if base.emission_texture != null else base.albedo_texture
		if tex != null:
			var mat := ShaderMaterial.new()
			mat.shader = PORTAL_SHADER
			mat.set_shader_parameter("portal_texture", tex)
			mat.set_shader_parameter("tint", Color(0.70, 0.58, 1.0))
			mat.set_shader_parameter("energy", 1.80)
			mat.set_shader_parameter("spin_speed", 0.20)
			return mat
	if nm in ["Lair_Floor", "Lair_FloorRoom", "Lair_Rock", "Lair_Obsidian"]:
		var stone := base.duplicate() as StandardMaterial3D
		if nm != "Lair_Floor" and nm != "Lair_FloorRoom":
			stone.emission_enabled = true
			stone.emission_texture = stone.albedo_texture
			stone.emission = Color(.22, .23, .37)
			stone.emission_energy_multiplier = .36
		return stone
	if CRYSTAL_DEFS.has(nm):
		if not _shader_materials.has(nm):
			var def: Dictionary = CRYSTAL_DEFS[nm]
			var mat := ShaderMaterial.new()
			mat.shader = CRYSTAL_SHADER
			mat.set_shader_parameter("body_color", def["body"])
			mat.set_shader_parameter("deep_color", def["deep"])
			mat.set_shader_parameter("rim_color", def["rim"])
			mat.set_shader_parameter("glow_color", def["glow"])
			mat.set_shader_parameter("emission_base", float(def["base"]) * 1.8)
			mat.set_shader_parameter("emission_edge", float(def["edge"]))
			mat.set_shader_parameter("height_max", 15.0)
			_shader_materials[nm] = mat
		return _shader_materials[nm]
	if RUNE_DEFS.has(nm):
		if not _shader_materials.has(nm):
			var rdef: Dictionary = RUNE_DEFS[nm]
			var rmat := ShaderMaterial.new()
			rmat.shader = RUNE_SHADER
			rmat.set_shader_parameter("tint", rdef["tint"])
			rmat.set_shader_parameter("energy", float(rdef["energy"]) * 1.85)
			_shader_materials[nm] = rmat
		return _shader_materials[nm]
	return base


func _build() -> void:
	if _parts.is_empty():
		return
	var visual := Node3D.new()
	visual.name = "Visual"
	visual.position = Vector3(0.0, 0.0, -PORTAL_Z * portal_scale)
	visual.scale = Vector3.ONE * portal_scale
	add_child(visual)
	for part in _parts:
		var mi := MeshInstance3D.new()
		mi.name = part["kind"]
		mi.mesh = part["mesh"]
		mi.transform = part["transform"]
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var materials: Array = part["materials"]
		for i in materials.size():
			if materials[i] != null:
				mi.set_surface_override_material(i, materials[i])
		visual.add_child(mi)

	body = StaticBody3D.new()
	body.name = "ClickProxy"
	body.collision_layer = CLICK_LAYER
	body.collision_mask = 0
	body.set_meta("road_portal", self)
	add_child(body)
	var hit := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = Vector3(3.6, 3.6, 0.9)
	hit.shape = shape
	hit.position = Vector3(0.0, 1.75, 0.0)
	body.add_child(hit)

	label = Label3D.new()
	label.name = "RoadLabel"
	label.position = Vector3(0.0, 4.15, -0.15)
	label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	label.no_depth_test = true
	label.font_size = 40
	label.pixel_size = 0.008
	label.outline_size = 10
	label.outline_modulate = Color(0.05, 0.03, 0.09, 0.9)
	label.modulate = Color(0.86, 0.76, 1.0)
	label.text = ""
	add_child(label)

	var light := OmniLight3D.new()
	light.name = "PortalGlow"
	light.position = Vector3(0.0, 1.7, -0.9)
	light.light_color = Color(0.66, 0.46, 1.0)
	light.light_energy = 1.8
	light.omni_range = 5.5
	light.shadow_enabled = false
	add_child(light)


func configure(id: String, link: String, to_region: String, to_name: String,
		portal_site: Vector3, portal_approach: Vector3, portal_arrival: Vector3) -> void:
	portal_id = id
	link_id = link
	target = to_region
	target_name = to_name
	site = portal_site
	approach = portal_approach
	arrival = portal_arrival
	if label != null:
		label.text = "Road to " + to_name
