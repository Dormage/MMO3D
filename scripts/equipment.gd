extends RefCounted

const Aura := preload("res://scripts/weapon_aura.gd")
const Armor := preload("res://scripts/armor_workshop.gd")


static func can_shield(key: String) -> bool:
	return key in ["", "arming_sword", "katana", "longsword", "scimitar", "flail", "mace", "waraxe", "trident", "scythe", "long_spear", "curse_staff", "loop_staff", "s_staff", "great_bow", "recurve_bow"]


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


static func _ornament(joint: Node3D, design: String, fabric: Color, metal: float, stone: Color, tier: int) -> void:
	if pieces.is_empty():
		var library := REGALIA.instantiate()
		for piece: MeshInstance3D in library.find_children("*", "MeshInstance3D", true, false):
			pieces[String(piece.name)] = piece.mesh
		library.free()
		pieces["helm_leather"] = preload("res://assets/models/player/leather_hood.res")
		pieces["helm_cloth"] = pieces["helm_leather"]
	var helmet := design.begins_with("helm_")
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
				mat.albedo_color = fabric.darkened(0.18) if design == "helm_leather" else fabric
				mat.metallic = metal
			"RegaliaLining":
				mat.albedo_color = Color("#391e23")
			"RegaliaStone":
				mat.albedo_color = stone
				mat.emission_enabled = true
				mat.emission = stone
				mat.emission_energy_multiplier = 0.48 + 0.35 * maxi(0, tier - 3)
			_:
				mat.albedo_color = Color("#402537")
		mat.roughness = 0.67 - mat.metallic * 0.55
		if helmet:
			if mesh.mesh.surface_get_material(i).resource_name=="RegaliaGold":
				mat.albedo_color = Armor.trim(design.trim_prefix("helm_"),tier)
			if mat.emission_enabled:
				# The plate plume shares the stone surface. Keep it dark behind the visor.
				mat.emission_energy_multiplier = .0 if design=="helm_plate" else .13
			if tier==1:
				mat.metallic = 0.
				mat.roughness = .9
				mat.emission_enabled = false
				if mesh.mesh.surface_get_material(i).resource_name=="RegaliaStone":
					mat.albedo_color = fabric.darkened(.12)
			elif design=="helm_cloth" and tier==6 and mesh.mesh.surface_get_material(i).resource_name=="RegaliaFabric":
				mat.albedo_color = fabric.darkened(.25)
			elif mat.metallic>0.:
				mat.roughness = .56-.045*tier
		if design == "cape":
			var cloth := ShaderMaterial.new()
			cloth.shader = preload("res://shaders/cape.gdshader")
			cloth.set_shader_parameter("dye", mat.albedo_color)
			cloth.set_shader_parameter("metal", mat.metallic)
			cloth.set_shader_parameter("glow", 0.48 if mat.emission_enabled else 0.0)
			mesh.mesh.surface_set_material(i, cloth)
		else:
			mesh.mesh.surface_set_material(i, mat)
	if helmet:
		var family := design.trim_prefix("helm_")
		var crest: MeshInstance3D
		if tier>=3:
			crest = Armor.fit(joint,"Crest",family,tier)
		Armor.light_helmet(mesh,crest,family,tier)
	elif design == "cape" and tier >= 5:
		var hem := PackedVector3Array()
		for i in 9:
			hem.append(Vector3(0.073 * (i-4), -0.78, -0.39))
		mesh.embers = Aura.sparks(mesh, hem, tier, 5 if tier == 5 else 10)


const Style := preload("res://scripts/hero_style.gd")


static func _outfit(body: MeshInstance3D, helmet: bool) -> ShaderMaterial:
	if not body.has_meta("original"):
		Style.apply(body,0)
	Style.cover(body,helmet)
	return body.material_override as ShaderMaterial


static func wear(sk: Skeleton3D, slot: String, key: String, tier: int) -> void:
	for node in sk.get_children():
		if node.get_meta("gear_slot", "") == slot:
			node.free()
	var family := key.get_slice("_", 0)
	var color := Armor.dye(family,tier) if family in Armor.DYES else Color("#79263e")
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
			shader.set_shader_parameter(slot + "_tier", 0.0 if key.is_empty() else float(tier))
			shader.set_shader_parameter(slot + "_edge",Armor.trim(family,tier) if not key.is_empty() else Color.TRANSPARENT)
	if key.is_empty():
		return
	match slot:
		"helmet":
			_ornament(_attach(sk, slot, "Head"), "helm_" + family, color, metal, trim, tier)
		"chest":
			if tier>=3 or family in ["plate","leather"]:
				Armor.fit(_attach(sk,slot,"Spine2"),"Gorget",family,tier)
			for side in ["Left","Right"]:
				var sign_x := 1. if side=="Left" else -1.
				if tier>1 or family in ["mail","plate"]:
					Armor.fit(_attach(sk,slot,side+"Arm"),"Shoulder",family,tier,sign_x)
				if tier>=2 or family=="plate":
					Armor.fit(_attach(sk,slot,side+"ForeArm"),"Sleeve",family,tier,sign_x)
		"legs","boots":
			if slot=="legs" and (tier>=2 or family=="plate"):
				Armor.fit(_attach(sk,slot,"Hips"),"Belt",family,tier)
			if tier>=3 or family=="plate":
				for side in ["Left","Right"]:
					var sign_x := 1. if side=="Left" else -1.
					if slot=="legs":
						Armor.fit(sk,"Skirt",family,tier,sign_x)
					else:
						Armor.fit(_attach(sk,slot,side+"Leg"),"Greave",family,tier,sign_x)
		"ring", "ring2", "neck":
			var stone := Color(GEMS[key])
			var bone := ("Left" if slot == "ring" else "Right") + "HandRing1"
			var pendant := slot == "neck"
			_ornament(_attach(sk, slot, "Spine2" if pendant else bone), key, color, metal, stone.lerp(trim, 0.10), tier)
		"back":
			var clasp := _attach(sk,slot,"Spine2")
			if key.begins_with("relic_"):
				var actor := sk.find_parent("ModelPivot").get_parent()
				var wings := preload("res://scripts/boss_relic.gd").new()
				wings.build(key.trim_prefix("relic_"),actor)
				clasp.add_child(wings)
				if key == "relic_black_dragon":
					var flight := preload("res://scripts/relic_flight.gd").new()
					flight.actor = actor
					flight.wings = wings
					flight.set_meta("gear_slot",slot)
					sk.add_child(flight)
					sk.move_child(flight,actor._grip_pose.get_index())
				return
			_ornament(clasp,"cape",color,metal,trim,tier)
			var cape: MeshInstance3D = clasp.get_child(0)
			for i in cape.mesh.get_surface_count():
				var shader := cape.mesh.surface_get_material(i) as ShaderMaterial
				shader.set_shader_parameter("rank",float(tier))
				shader.set_shader_parameter("edge",trim)
