extends Node3D
const Pouch := preload("res://scripts/loot_pouch.gd")
const ItemIcon := preload("res://scripts/item_icon.gd")
## Ground models are disposable views keyed by drop entity, never the source of rewards.
const Catalog := preload("res://scripts/item_catalog.gd")
var client: Node
var markers := {}
var drops: Array[Node3D] = []

var showing_contents := false
var beam_material := StandardMaterial3D.new()

func _ready() -> void:
	beam_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	beam_material.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	beam_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	client.world_changed.connect(_refresh)
	_refresh()

func _process(_delta: float) -> void:
	var held := not drops.is_empty() and Controls.held(KEY_ALT)
	if held != showing_contents:
		showing_contents = held
		for id in markers:
			markers[id].get_node("Caption").visible = not held and id in client.nearby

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
		var bundle: Dictionary = client.ground[id]
		var marker: Node3D = markers[id]
		if marker.get_meta("items") != bundle.items or marker.get_meta("gold") != bundle.gold:
			# Preserve the click target and chest toss during a partial pickup.
			for child in marker.get_children():
				if not child is CollisionShape3D:
					child.free()
			_dress(marker, bundle)
		marker.get_node("Caption").visible = not showing_contents and id in client.nearby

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
	_dress(root, bundle)
	return root

func _dress(root: Node3D, bundle: Dictionary) -> void:
	root.set_meta("items", bundle.items)
	root.set_meta("gold", bundle.gold)
	var lines := []
	var tier := 0
	var best := {}
	for item in bundle.items:
		lines.append([client.catalog.title(item), Catalog.COLORS[item.tier-1]])
		if item.tier >= tier:
			tier = item.tier
			best = item
	var color: Color = Color("ffc352") if tier == 0 else Catalog.COLORS[tier-1]
	if bundle.gold:
		lines.append(["%d gold" % bundle.gold, Color("ffc352")])
	root.set_meta("loot_lines", lines)
	Pouch.attach(root,color)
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
	var texture: Texture2D = client.catalog.icon(best) if best else null
	if texture:
		var icon := Sprite3D.new()
		icon.texture = texture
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
		icon.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		icon.position.y = 1.06
		root.add_child(icon)
	var label := Label3D.new()
	label.name = "Caption"
	label.text = client.catalog.title(best) if best else "%d gold" % bundle.gold
	label.font_size = 30
	label.pixel_size = .012
	label.modulate = color.lerp(Color.WHITE,.54)
	label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	label.no_depth_test = true
	label.position.y = 1.82
	root.add_child(label)
