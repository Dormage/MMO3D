extends Node3D
## Map-owned afterglow. A release can outlive the strike or even its caster.
const Arcs = preload("res://scripts/azure_arcs.gd")
var terrain: Array[ShaderMaterial] = []
var trees: Array[Material] = []
var bark := PackedVector3Array()
var conductors := PackedVector3Array()
var coating := ShaderMaterial.new()
var violet := false
var channel := "discharge"
var discharge := Vector4.ZERO
var forks := Arcs.new()

func _ready() -> void:
	if violet:
		channel = "prism_discharge"
	add_to_group("prism_surfaces" if violet else "azure_surfaces")
	set_process(false)
	top_level = true
	global_transform = Transform3D.IDENTITY
	coating.shader = preload("res://shaders/azure_tree.gdshader")
	forks.setup(36)
	forks.electricity.set_shader_parameter("violet",violet)
	forks.add_to_group("particle_emitters")
	add_child(forks)

func survey(world: Node3D) -> void:
	# Pines batches trees by material, the Aerie batches by mesh name.
	for mesh: MeshInstance3D in world.find_children("*","MeshInstance3D",true,false):
		if not mesh.mesh:
			continue
		for i in mesh.mesh.get_surface_count():
			var mat := mesh.get_active_material(i)
			if not mat:
				continue
			if mat is ShaderMaterial and (mat.shader in [preload("res://shaders/island_meadow.gdshader"),preload("res://shaders/aerie_land.gdshader")]
					or (mat.shader == preload("res://shaders/aerie_detail.gdshader") and mesh.name.begins_with("Inlay"))):
				if not mat in terrain:
					terrain.append(mat)
				continue
			var key := mat.resource_name.to_lower()
			var trunk := key.begins_with("m_bark.") or mesh.name.begins_with("Aerie_Bark")
			if trunk:
				var vertices: PackedVector3Array = mesh.mesh.surface_get_arrays(i)[Mesh.ARRAY_VERTEX]
				for j in range(0,vertices.size(),13):
					bark.append(mesh.global_transform*vertices[j])
			if trunk or mesh.name.begins_with("Aerie_Needles") or key.begins_with("m_foliage") or "pine_needles" in key:
				if not mat in trees and not mat.next_pass:
					trees.append(mat)

func energize(center: Vector3, radius: float) -> void:
	discharge = Vector4(center.x,center.z,radius,0.)
	global_position = center
	coating.set_shader_parameter("prism_height" if violet else "height",center.y)
	for tree in trees:
		tree.next_pass = coating
	conductors.clear()
	var cells := {}
	for socket in bark:
		var offset := socket-center
		if offset.y < 1.3 or offset.y > 7. or offset.length_squared()>radius*radius:
			continue
		var cell := Vector2i((Vector2(socket.x,socket.z)/2.).floor())
		if cells.has(cell):
			continue
		cells[cell] = true
		conductors.append(offset)
		if conductors.size() == 12:
			break
	set_process(true)
	_process(0.)

func _process(delta: float) -> void:
	discharge.w += delta
	var t := discharge.w
	if t>=3.8:
		_clear()
		return
	for mat in terrain:
		mat.set_shader_parameter(channel,discharge)
	coating.set_shader_parameter(channel,discharge)
	forks.begin(floorf(t*11.))
	for i in conductors.size():
		var top := conductors[i]
		var base := Vector3(top.x,.19,top.z)
		var pulse := .31+.69*pow(.5+.5*sin(t*12.+i*3.),3.)
		var power := pulse*smoothstep(.0,.23,t-base.length()/(2.35*discharge.z))*(1.-smoothstep(1.6,3.8,t))
		var elbow := base.lerp(top,.61)+Vector3(cos(i),0,sin(i))*.49
		forks.arc(base,elbow,.15,i,power)
		forks.arc(elbow,top,.19,i+12,power)
		forks.arc(base*.46+Vector3.UP*.15,base,.12,i+24,power*.76)
	forks.finish()

func _clear() -> void:
	set_process(false)
	discharge = Vector4.ZERO
	for mat in terrain:
		mat.set_shader_parameter(channel,discharge)
	coating.set_shader_parameter(channel,discharge)
	var other = coating.get_shader_parameter("discharge" if violet else "prism_discharge")
	if not other or other.z<=0.:
		for tree in trees:
			if tree.next_pass == coating:
				tree.next_pass = null
	forks.multimesh.visible_instance_count = 0

func _exit_tree() -> void:
	_clear()
