extends RefCounted

const LAYERS := {"Needles":1,"Prisms":2,"Bark":7,"Wyrms":8,"Dragon":8,"Mandible":8,"Spray":9,"Ivy":1,"Foam":5,
	"Planks":11,"Slate":12,"Escarpment":13,"Bluffs":13,"RootSoil":14}
const HOMES := {"prismarch":Vector3(92,12,-95), "azure_dragon":Vector3(-93,6,95), "eclipse_seraph":Vector3(-97,10,-102)}
const DETAIL := {"Garden":1,"Pads":2,"Silk":3,"Inlay":4,"Ivy":1}
const DETAIL_PATH := "res://assets/worlds/island/aerie_detail.glb"
const GRAIN = preload("res://assets/worlds/island/aerie_grain.png")
const FIELD = preload("res://assets/worlds/island/aerie_field.png")
const VAPOR = preload("res://assets/worlds/island/vapor.png")

static func _material(kind: String) -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	if kind=="SkyFloor":
		mat.shader = preload("res://shaders/aerie_land.gdshader")
		mat.set_shader_parameter("field",FIELD)
		mat.set_shader_parameter("paths",preload("res://assets/worlds/island/sky_paths.png"))
	elif kind in ["Lagoon","Cascade"]:
		mat.shader = preload("res://shaders/aerie_water.gdshader")
		mat.set_shader_parameter("field",FIELD)
		mat.set_shader_parameter("waterfall",kind=="Cascade")
	else:
		mat.shader = preload("res://shaders/sky_gardens.gdshader")
		mat.set_shader_parameter("layer",LAYERS.get(kind,0))
		mat.set_shader_parameter("courts",PackedVector3Array(HOMES.values()))
	mat.set_shader_parameter("vapor",VAPOR)
	mat.set_shader_parameter("grain",GRAIN)
	return mat

static func dress(world: Node3D) -> void:
	var materials := {}
	for mesh: MeshInstance3D in world.find_children("*","MeshInstance3D",true,false):
		var kind := String(mesh.name).trim_prefix("Aerie_").get_slice("_",0)
		if kind in ["Petals","Nimbus"]:
			# Covered by flowering verges and the parallax cloud sea.
			mesh.hide()
			continue
		if not materials.has(kind):
			materials[kind] = _material(kind)
		mesh.material_override = materials[kind]
		if kind in ["Spray","Cascade","Lagoon","Foam","SkyFloor","Ivy","Escarpment","Bluffs"]:
			mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if kind == "Spray":
			mesh.extra_cull_margin = 1.0
			mesh.add_to_group(&"aerie_extra")
		if kind in ["Slate","Spray","Ivy"]:
			mesh.visibility_range_end = 85.0
	var dragon_stone := {}
	for body: MeshInstance3D in world.find_children("Aerie_Dragon_*","MeshInstance3D",true,false):
		var dragon := preload("res://scripts/sky_dragon.gd").new()
		world.add_child(dragon)
		var index := int(String(body.name).get_slice("_",2))
		dragon.setup(world,body,index)
		dragon_stone["Gorget_%d" % index] = dragon.stone
	if DisplayServer.get_name()=="headless":
		return
	# Add after classification. This layer must never change navigation or hit testing.
	var detail = preload("res://scripts/glb_util.gd").instantiate(DETAIL_PATH)
	if detail == null:
		return
	world.add_child(detail)
	for mesh: MeshInstance3D in detail.find_children("*","MeshInstance3D",true,false):
		if dragon_stone.has(String(mesh.name)):
			mesh.material_override = dragon_stone[String(mesh.name)]
			mesh.extra_cull_margin = .7
			continue
		var kind: int = DETAIL.get(String(mesh.name).get_slice("_",0),0)
		if not materials.has(kind):
			var mat := ShaderMaterial.new()
			mat.shader = preload("res://shaders/aerie_detail.gdshader")
			mat.set_shader_parameter("kind",kind)
			mat.set_shader_parameter("grain",GRAIN)
			mat.set_shader_parameter("courts",PackedVector3Array(HOMES.values()))
			materials[kind] = mat
		mesh.material_override = materials[kind]
		mesh.extra_cull_margin = .22
		mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mesh.visibility_range_end = 56.0 if kind == 1 else 96.0
