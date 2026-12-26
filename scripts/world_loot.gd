extends Node3D
const ItemIcon := preload("res://scripts/item_icon.gd")
## Ground models are disposable views keyed by drop entity, never the source of rewards.
const Catalog := preload("res://scripts/item_catalog.gd")
var client: Node
var markers := {}
var drops: Array[Node3D] = []

# Retain the two material variants even when the last drop is picked up.
var gem_material := StandardMaterial3D.new()
var beam_material := StandardMaterial3D.new()

func _ready() -> void:
	gem_material.emission_enabled = true
	beam_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	beam_material.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	beam_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	client.world_changed.connect(_refresh)
	_refresh()

func _refresh() -> void:
	for id in markers.keys():
		if not client.ground.has(id):
			drops.erase(markers[id])
			markers[id].queue_free()
			markers.erase(id)
	for id in client.ground:
		if not markers.has(id):
			var marker := _create(client.ground[id])
			marker.set_meta("drop_id",id)
			markers[id] = marker
			drops.append(marker)
			preload("res://scripts/treasure_chest.gd").present(marker)
		markers[id].get_node("Caption").visible = id in client.nearby

func _create(bundle: Dictionary) -> Node3D:
	var root := StaticBody3D.new()
	root.collision_layer = 1 << 19
	root.collision_mask = 0
	var hit := CollisionShape3D.new()
	var shape := CapsuleShape3D.new()
	shape.radius = .29
	shape.height = .96
	hit.shape = shape
	hit.position.y = .48
	root.add_child(hit)
	add_child(root)
	root.global_position = bundle.pos
	var tier := 0
	var best := {}
	for item in bundle.items:
		if item.tier >= tier:
			tier = item.tier
			best = item
	var color: Color = Color("ffc352") if tier == 0 else Catalog.COLORS[tier-1]
	var gem := MeshInstance3D.new()
	var prism := SphereMesh.new()
	prism.radial_segments = 5
	prism.rings = 1
	prism.radius = .17
	prism.height = .46
	var material := gem_material.duplicate() as StandardMaterial3D
	material.albedo_color = color
	material.emission = color*.6
	prism.material = material
	gem.mesh = prism
	gem.position.y = .3
	root.add_child(gem)
	var tween := gem.create_tween().set_loops()
	tween.tween_property(gem,"rotation:y",TAU,2.2).from(0.)
	var beam := MeshInstance3D.new()
	var cylinder := CylinderMesh.new()
	cylinder.height = 1.15+tier*.28
	cylinder.top_radius = .14
	cylinder.bottom_radius = .044
	cylinder.radial_segments = 8
	var mist := beam_material.duplicate() as StandardMaterial3D
	mist.albedo_color = Color(color,.46)
	cylinder.material = mist
	beam.mesh = cylinder
	beam.position.y = cylinder.height*.5
	beam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(beam)
	if best and client.catalog.icon(best):
		var icon := Sprite3D.new()
		icon.texture = client.catalog.icon(best)
		icon.set_meta("inspect_item",best)
		icon.add_to_group("loot_icons")
		icon.pixel_size = .41/icon.texture.get_width()
		var badge := ShaderMaterial.new()
		badge.shader = preload("res://shaders/loot_icon.gdshader")
		badge.set_shader_parameter("frame",ItemIcon.FRAMES[tier-1])
		badge.set_shader_parameter("art",icon.texture)
		badge.set_shader_parameter("tier",tier)
		badge.set_shader_parameter("tint",color)
		icon.material_override = badge
		icon.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
		icon.position.y = .76
		root.add_child(icon)
	var label := Label3D.new()
	label.name = "Caption"
	label.text = client.catalog.title(best) if best else "%d gold" % bundle.gold
	label.font_size = 30
	label.pixel_size = .012
	label.modulate = color.lerp(Color.WHITE,.54)
	label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	label.no_depth_test = true
	label.position.y = 1.54
	root.add_child(label)
	return root
