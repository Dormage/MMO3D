extends RefCounted

const LAYERS := {"Needles":1,"Petals":1,"Prisms":2,"Lagoon":3,"Cascade":4,"Nimbus":5,"SkyFloor":6,"Bark":7,"Wyrms":8,"Dragon":8,"Mandible":8,"Spray":9,"Ivy":1}
const HOMES := {"prismarch":Vector3(92,12,-95), "azure_dragon":Vector3(-93,6,95), "eclipse_seraph":Vector3(-97,10,-102)}

static func dress(world: Node3D) -> void:
	var materials := {}
	for mesh: MeshInstance3D in world.find_children("*","MeshInstance3D",true,false):
		var kind := String(mesh.name).trim_prefix("Aerie_").get_slice("_",0)
		var layer: int = LAYERS.get(kind,0)
		if not materials.has(layer):
			var mat := ShaderMaterial.new()
			mat.shader = preload("res://shaders/sky_gardens.gdshader")
			mat.set_shader_parameter("layer",layer)
			mat.set_shader_parameter("vapor",preload("res://assets/worlds/island/vapor.png"))
			mat.set_shader_parameter("paths",preload("res://assets/worlds/island/sky_paths.png"))
			materials[layer] = mat
		mesh.material_override = materials[layer]
		if kind in ["Nimbus","Spray","Cascade","Lagoon","Foam","Petals","SkyFloor"]:
			mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if kind in ["Petals","Slate","Spray","Ivy"]:
			mesh.visibility_range_end = 85.0
	for body: MeshInstance3D in world.find_children("Aerie_Dragon_*","MeshInstance3D",true,false):
		var dragon := preload("res://scripts/sky_dragon.gd").new()
		world.add_child(dragon)
		dragon.setup(world,body,int(String(body.name).get_slice("_",2)))
