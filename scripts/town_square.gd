extends Node3D
## Visual layer. The five source meshes still own collision and navigation.
const PATHS := "res://assets/worlds/town/hearth_paths.png"
const BLOCKS := "res://assets/worlds/town/hearth_blocks.png"
const DETAIL := "res://assets/worlds/town/hearth_detail.glb"
const CLOUD := preload("res://assets/worlds/island/vapor.png")
var _blocks: Image
var _houses := {}
var _ground: ShaderMaterial
var _tree_material: ShaderMaterial

func _ready() -> void:
	add_to_group(&"town_scenery")
	_morning()
	var world := get_parent().get_node("RegionWorld")
	var terrain := world.find_child("SM_Town_Ground",true,false) as MeshInstance3D
	var base := terrain.get_active_material(0) as StandardMaterial3D
	if base:
		_ground = ShaderMaterial.new()
		_ground.shader = preload("res://shaders/market_square.gdshader")
		_ground.set_shader_parameter("atlas",base.albedo_texture)
		_ground.set_shader_parameter("paths",load(PATHS))
		_ground.set_shader_parameter("cloud",CLOUD)
		terrain.set_surface_override_material(0,_ground)
	_streets(world.find_child("SM_Town_Buildings",true,false))
	_festival()
	preload("res://scripts/civic_architecture.gd").new().bank(self,_wall_at(Vector3(-14.85,0,-4.7)),false)
	_swifts()
	for mesh in world.find_children("SM_Town_*","MeshInstance3D",true,false):
		mesh.lod_bias = .54


func _morning() -> void:
	var dome := SphereMesh.new()
	dome.radius = 250.
	dome.height = 500.
	dome.radial_segments = 24
	dome.rings = 12
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/hearth_sky.gdshader")
	mat.set_shader_parameter("vapor",CLOUD)
	dome.material = mat
	var horizon := MeshInstance3D.new()
	horizon.name = "MorningSky"
	horizon.mesh = dome
	horizon.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(horizon)
	var sky := get_viewport().world_3d.environment
	var sun := get_node_or_null("/root/Atmosphere/SkySun") as DirectionalLight3D
	if not sky or not sun:
		return
	var mood := {"adjustment_contrast":sky.adjustment_contrast*.89,
		"adjustment_saturation":sky.adjustment_saturation*.96,
		"ambient_light_energy":1.31, "ambient_light_color":Color("9ba2b0"),
		"fog_light_color":Color("f9d5a9"), "fog_depth_begin":32., "fog_depth_end":162.,
		"fog_depth_curve":1.37, "fog_density":.68, "tonemap_exposure":sky.tonemap_exposure*.81}
	var old := {}
	for key in mood:
		old[key] = sky.get(key)
		sky.set(key,mood[key])
	var light := {"rotation":Vector3(deg_to_rad(-44.),deg_to_rad(38.),0.),
		"light_color":Color("ffedce"),"light_energy":1.33,"shadow_opacity":.78,
		"directional_shadow_split_1":.46}
	var previous := {}
	for key in light:
		previous[key] = sun.get(key)
		sun.set(key,light[key])
	for key in ["directional_shadow_mode","directional_shadow_max_distance"]:
		previous[key] = sun.get(key)
	tree_exiting.connect(func():
		for key in old:
			sky.set(key,old[key])
		if is_instance_valid(sun):
			for key in previous:
				sun.set(key,previous[key])
	, CONNECT_ONE_SHOT)


class House:
	var remap := {}
	var vertices := PackedVector3Array()
	var normals := PackedVector3Array()
	var uv := PackedVector2Array()
	var indices := PackedInt32Array()


func _block(p: Vector3) -> int:
	# Same XZ projection as tools/town_gardens.py.
	var scale := _blocks.get_width()/110.
	return roundi(_blocks.get_pixel(int((p.x+55.)*scale),int((p.z+50.)*scale)).r*255.)


func _wall_at(point: Vector3) -> MeshInstance3D:
	return _houses.get(_block(point))


func _streets(source: MeshInstance3D) -> void:
	var texture: Texture2D = load(BLOCKS)
	var surface := source.get_active_material(0) as StandardMaterial3D
	if not texture or not surface or source.mesh.get_surface_count()!=1:
		return
	_blocks = texture.get_image()
	var a := source.mesh.surface_get_arrays(0)
	var vertices: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
	var uv: PackedVector2Array = a[Mesh.ARRAY_TEX_UV]
	var indices: PackedInt32Array = a[Mesh.ARRAY_INDEX]
	var pieces := {}
	for i in range(0,indices.size(),3):
		var id := _block(vertices[indices[i]])
		if not pieces.has(id):
			pieces[id] = House.new()
		var part: House = pieces[id]
		for j in 3:
			var k := indices[i+j]
			if not part.remap.has(k):
				part.remap[k] = part.vertices.size()
				part.vertices.append(vertices[k])
				part.normals.append(normals[k])
				part.uv.append(uv[k])
			part.indices.append(part.remap[k])
	var finishes := []
	for tint in [Vector3(.98,.89,.73),Vector3(.8,.927,.92),Vector3(.958,.747,.623),
			Vector3(.925,.94,.829),Vector3(.976,.824,.57)]:
		var mat := ShaderMaterial.new()
		mat.shader = preload("res://shaders/hearth_house.gdshader")
		mat.set_shader_parameter("plaster",tint)
		mat.set_shader_parameter("atlas",surface.albedo_texture)
		mat.set_shader_parameter("cloud",CLOUD)
		finishes.append(mat)
	for key: int in pieces:
		var part: House = pieces[key]
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = part.vertices
		arrays[Mesh.ARRAY_NORMAL] = part.normals
		arrays[Mesh.ARRAY_TEX_UV] = part.uv
		arrays[Mesh.ARRAY_INDEX] = part.indices
		var block := MeshInstance3D.new()
		block.mesh = ArrayMesh.new()
		block.mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
		block.name = "House%d" % key
		block.material_override = finishes[key%finishes.size()]
		_houses[key] = block
		add_child(block)
		block.global_transform = source.global_transform
	# The original physics body points to the merged mesh. Resolve a hit to
	# the individual house in both the cutaway and click-through paths.
	source.set_meta(&"obstruction_resolver", _wall_at)
	source.layers = 0


func set_quality(mode: int, free_camera: bool) -> void:
	if _ground:
		_ground.set_shader_parameter("simple",mode==1)
	if _tree_material:
		_tree_material.set_shader_parameter("clear_player",not free_camera)
	get_tree().set_group(&"town_extra",&"visible",mode!=1)


func _festival() -> void:
	var model := preload("res://scripts/glb_util.gd").instantiate(DETAIL)
	if not model:
		return
	model.name = "MorningMarket"
	add_child(model)
	var finishes := {}
	var kinds := ["Wood","Leaf","Silk","Thread","Glow","Sail","Water","Wheat"]
	for mesh: MeshInstance3D in model.find_children("*","MeshInstance3D",true,false):
		var block := String(mesh.name).get_slice("__",0)
		var kind := kinds.find(String(mesh.name).get_slice("__",1).get_slice("_",0))
		if block.begins_with("House"):
			var wall: MeshInstance3D = _houses.get(int(block.trim_prefix("House")))
			if wall:
				if not wall.has_meta(&"obstruction_trim"):
					wall.set_meta(&"obstruction_trim",[])
				wall.get_meta(&"obstruction_trim").append(mesh)
		if not finishes.has(kind):
			var mat := ShaderMaterial.new()
			mat.shader = preload("res://shaders/hearth_detail.gdshader")
			mat.set_shader_parameter("flecks",CLOUD)
			mat.set_shader_parameter("kind",kind)
			if kind==1:
				_tree_material = mat
			finishes[kind] = mat
		mesh.material_override = finishes[kind]
		mesh.extra_cull_margin = 7.4 if kind==5 else .39
		mesh.visibility_range_end = 73. if kind!=5 else 0.
		if kind in [2,3,4,6,7]:
			mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for smoke in [false,true]:
		var sources := model.find_children("Smoke_*" if smoke else "Petal_*","Node3D",true,false)
		if smoke:
			# Three plumes stand where the smelters once were. Smelters bring their own.
			sources = sources.filter(func(source: Node3D): return absf(source.position.x+18.88) > .01)
		var mat := ShaderMaterial.new()
		mat.shader = preload("res://shaders/hearth_air.gdshader")
		mat.set_shader_parameter("vapor",CLOUD)
		mat.set_shader_parameter("smoke",smoke)
		var quad := QuadMesh.new()
		quad.size = Vector2.ONE
		quad.material = mat
		var amount := 7 if smoke else 24
		var batch := _batch("HearthSmoke" if smoke else "OrchardPetals",quad,sources.size()*amount,8.)
		var rng := RandomNumberGenerator.new()
		rng.seed = 9341
		var index := 0
		for source: Node3D in sources:
			var size := float(String(source.name).get_slice("_",1))*.01
			for i in amount:
				batch.set_instance_transform(index,Transform3D(Basis.IDENTITY,to_local(source.global_position)))
				batch.set_instance_custom_data(index,Color(rng.randf(),float(i)/amount,rng.randf(),size))
				index+=1


func _batch(title: String, mesh: Mesh, count: int, margin: float) -> MultiMesh:
	var batch := MultiMesh.new()
	batch.mesh = mesh
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.use_custom_data = true
	batch.instance_count = count
	var node := MultiMeshInstance3D.new()
	node.name = title
	node.multimesh = batch
	node.extra_cull_margin = margin
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.add_to_group(&"town_extra")
	add_child(node)
	return batch


func _swifts() -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/hearth_swifts.gdshader")
	st.set_material(mat)
	for side in [-1,1]:
		st.set_color(Color("403348"))
		for v in [Vector3(0,0,.165),Vector3(.158,0,.075),Vector3(0,0,-.077),
				Vector3(.158,0,.075),Vector3(.36,-.067,-.143),Vector3(0,0,-.077),
				Vector3(0,0,.067),Vector3(.077,0,-.24),Vector3(0,0,-.122)]:
			st.add_vertex(Vector3(side*v.x,v.y,v.z))
		st.set_color(Color("ffc481"))
		for v in [Vector3(0,.01,.17),Vector3(.058,.01,.036),Vector3(0,.01,-.092)]:
			st.add_vertex(Vector3(side*v.x,v.y,v.z))
	var flock := _batch("Swifts",st.commit(),9,13.)
	for i in 9:
		var center: Vector3 = [Vector3(-8,8.6,6),Vector3(26,9,-7),Vector3(-9,8.5,26)][i/3]
		center+=Vector3(i%3,0,-1.45*(i%3))
		flock.set_instance_transform(i,Transform3D(Basis.IDENTITY,center))
		flock.set_instance_custom_data(i,Color(.109*i+.037,.1,.1,1.))
