extends RefCounted

const Aura := preload("res://scripts/weapon_aura.gd")
const FABRICS := {
	"cloth": Color("#53518e"), "leather": Color("#904828"),
	"mail": Color("#57778a"), "plate": Color("#a0b2bd")
}


static func can_shield(key: String) -> bool:
	return key in ["arming_sword", "katana", "scimitar", "waraxe", "flail", "mace"]


static func _part(parent: Node3D, mesh: Mesh, pos: Vector3, size: Vector3, color: Color) -> MeshInstance3D:
	var piece := MeshInstance3D.new()
	piece.mesh = mesh
	piece.position = pos
	piece.scale = size
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mat.roughness = 0.53
	piece.material_override = mat
	parent.add_child(piece)
	return piece


static func _band(parent: Node3D, y: float, width: float, height: float, color: Color, taper := 1.0) -> MeshInstance3D:
	var mesh := CylinderMesh.new()
	mesh.radial_segments = 12
	mesh.top_radius = 0.5 * taper
	mesh.bottom_radius = 0.5
	mesh.height = 1.0
	return _part(parent, mesh, Vector3.UP * y, Vector3(width, height, width), color)


static func tool(key: String) -> Node3D:
	var root := Node3D.new()
	# Keep the butt at -0.23 while extending the working end to the
	# contact surface. The ore mound projects further than the trunk.
	var extension := .12 if key=="pickaxe" else .32
	_band(root, 0.26+extension*.5, 0.054, 0.98+extension, Color("#784530"))
	_band(root, 0.65+extension, 0.09, 0.14, Color("#42485b"))
	if key == "pickaxe":
		for sign_x in [-1, 1]:
			var pick := _band(root, 0.68+extension, 0.107, 0.32, Color("#94afbe"), 0.05)
			pick.position.x = sign_x * 0.15
			pick.rotation.z = -sign_x * 1.83
	else:
		var head := _band(root, 0.65+extension, 0.10, 0.27, Color("#a3b6c4"), 2.8)
		head.position.x = 0.10
		head.rotation.z = -PI / 2
		head.scale.z *= 0.27
	return root


static func _attach(sk: Skeleton3D, slot: String, bone: String) -> BoneAttachment3D:
	var joint := BoneAttachment3D.new()
	joint.set_meta("gear_slot", slot)
	sk.add_child(joint)
	joint.bone_name = bone
	return joint


const METAL := {"cloth": 0.0, "leather": 0.12, "mail": 0.36, "plate": 0.64}
const REGALIA := preload("res://assets/models/player/regalia.glb")
const GEMS := {
	"ashen_oath_ring": "e94a29", "brookglass_ring": "64e5ff", "embercoil_ring": "ff7929",
	"mossbound_ring": "80be42", "starling_ring": "91a6ff", "ironroot_ring": "ad7551",
	"gilded_moth_ring": "ffc548", "hollow_moon_ring": "d6cdff", "thornsignet_ring": "ae1555",
	"deepdelver_ring": "35c4bb", "sunward_amulet": "ffbc28", "veilstitch_amulet": "ac94ff",
	"stormglass_amulet": "288cff", "verdant_amulet": "3ade48", "nullstone_amulet": "301e45"
}
static var pieces := {}


static func _ornament(joint: Node3D, design: String, fabric: Color, metal: float, stone: Color) -> void:
	if pieces.is_empty():
		var library := REGALIA.instantiate()
		for piece: MeshInstance3D in library.find_children("*", "MeshInstance3D", true, false):
			pieces[String(piece.name)] = piece.mesh
		library.free()
	var mesh: MeshInstance3D = preload("res://scripts/cape.gd").new() if design == "cape" else MeshInstance3D.new()
	mesh.mesh = pieces[design].duplicate()
	joint.add_child(mesh)
	for i in mesh.mesh.get_surface_count():
		var mat := StandardMaterial3D.new()
		mat.cull_mode = BaseMaterial3D.CULL_DISABLED
		match mesh.mesh.surface_get_material(i).resource_name:
			"RegaliaGold":
				mat.albedo_color = Color("#dca65c")
				if design in ["veilstitch_amulet", "stormglass_amulet", "brookglass_ring", "hollow_moon_ring", "starling_ring"]:
					mat.albedo_color = Color("#c7daf9")
				elif design in ["nullstone_amulet", "ashen_oath_ring", "ironroot_ring"]:
					mat.albedo_color = Color("#554e63")
				mat.metallic = 0.58
			"RegaliaFabric":
				mat.albedo_color = fabric
				mat.metallic = metal
			"RegaliaStone":
				mat.albedo_color = stone
				mat.emission_enabled = true
				mat.emission = stone
				mat.emission_energy_multiplier = 0.48
			_:
				mat.albedo_color = Color("#402537")
		mat.roughness = 0.67 - mat.metallic * 0.55
		if design == "cape":
			var cloth := ShaderMaterial.new()
			cloth.shader = preload("res://shaders/cape.gdshader")
			cloth.set_shader_parameter("dye", mat.albedo_color)
			cloth.set_shader_parameter("metal", mat.metallic)
			cloth.set_shader_parameter("glow", 0.48 if mat.emission_enabled else 0.0)
			mesh.mesh.surface_set_material(i, cloth)
		else:
			mesh.mesh.surface_set_material(i, mat)


# Store bind-pose coordinates in UV2 so the dyed panels stay fixed to the
# animated costume. Preserve the imported weights, texture UVs and skin.
static func _outfit(body: MeshInstance3D, helmet: bool) -> ShaderMaterial:
	if not body.has_meta("outfit"):
		var original := body.mesh
		var shader := ShaderMaterial.new()
		shader.shader = preload("res://shaders/outfit.gdshader")
		for region in ["torso", "legs", "boots"]:
			shader.set_shader_parameter(region, Color.TRANSPARENT)
		for hide_hair in [false, true]:
			var fitted := ArrayMesh.new()
			for i in original.get_surface_count():
				var material := original.surface_get_material(i) as StandardMaterial3D
				if hide_hair and material.resource_name.begins_with("haircut"):
					continue
				var arrays := original.surface_get_arrays(i)
				if material.resource_name.begins_with("costume"):
					var bind := PackedVector2Array()
					for point: Vector3 in arrays[Mesh.ARRAY_VERTEX]:
						bind.append(Vector2(point.x, point.y))
					arrays[Mesh.ARRAY_TEX_UV2] = bind
					shader.set_shader_parameter("costume", material.albedo_texture)
				fitted.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
				fitted.surface_set_material(fitted.get_surface_count() - 1, shader if material.resource_name.begins_with("costume") else material)
			body.set_meta("covered" if hide_hair else "uncovered", fitted)
		body.set_meta("outfit", shader)
	body.mesh = body.get_meta("covered" if helmet else "uncovered")
	return body.get_meta("outfit")


static func wear(sk: Skeleton3D, slot: String, key: String, tier: int) -> void:
	for node in sk.get_children():
		if node.get_meta("gear_slot", "") == slot:
			node.free()
	var family := key.get_slice("_", 0)
	var color: Color = FABRICS.get(family, Color("#79263e"))
	var metal: float = METAL.get(family, 0.0)
	var trim: Color = Aura.COLORS[tier - 1]
	var body := sk.get_node("Body") as MeshInstance3D
	if slot == "helmet":
		body.set_meta("helmet", not key.is_empty())
	if slot in ["helmet", "chest", "legs", "boots"]:
		var shader := _outfit(body, body.get_meta("helmet", false))
		if slot != "helmet":
			shader.set_shader_parameter("torso" if slot == "chest" else slot, Color.TRANSPARENT if key.is_empty() else color)
			shader.set_shader_parameter(slot + "_metal", metal)
			shader.set_shader_parameter("trim_top" if slot == "chest" else "trim_" + slot, trim.lerp(Color("#ffd28a"), 0.45))
	if key.is_empty():
		return
	match slot:
		"helmet":
			_ornament(_attach(sk, slot, "Head"), "helm_" + family, color, metal, trim)
		"chest":
			for side in ["Left", "Right"]:
				_ornament(_attach(sk, slot, side + "Arm"), "mantle_" + family, color, metal, trim)
		"gloves":
			for side in ["Left", "Right"]:
				_ornament(_attach(sk, slot, side + "Hand"), "bracer", color, metal, trim)
		"ring", "ring2", "neck":
			var stone := Color(GEMS[key])
			var bone := ("Left" if slot == "ring" else "Right") + "HandRing1"
			var pendant := slot == "neck"
			_ornament(_attach(sk, slot, "Spine2" if pendant else bone), key, color, metal, stone.lerp(trim, 0.10))
		"back":
			var clasp := _attach(sk,slot,"Spine2")
			_ornament(clasp,"cape",color,metal,trim)
			var cape: MeshInstance3D = clasp.get_child(0)
			for i in cape.mesh.get_surface_count():
				var shader := cape.mesh.surface_get_material(i) as ShaderMaterial
				shader.set_shader_parameter("rank",float(tier))
				shader.set_shader_parameter("edge",trim)
