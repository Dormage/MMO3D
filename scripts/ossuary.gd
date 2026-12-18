extends Node3D
const DETAIL_PATH := "res://assets/worlds/graveyard/ossuary_detail.glb"

# Runtime-only adornments. No collision, navigation, or per-object scripts.
const TYPES := {"Ivy":1, "Silk":2, "Wisp":3, "Wick":4, "Glass":5, "Cap":6}
const GRAIN := preload("res://assets/worlds/graveyard/ossuary_grain.png")


func _ready() -> void:
	var model := preload("res://scripts/glb_util.gd").instantiate(DETAIL_PATH)
	if not model:
		return
	add_child(model)
	var surfaces := {}
	for mesh: MeshInstance3D in model.find_children("*","MeshInstance3D",true,false):
		var kind: int = TYPES.get(String(mesh.name).get_slice("_",0),0)
		if not surfaces.has(kind):
			var mat := ShaderMaterial.new()
			mat.shader = preload("res://shaders/graveyard_detail.gdshader")
			mat.set_shader_parameter("grain",GRAIN)
			mat.set_shader_parameter("kind",kind)
			surfaces[kind] = mat
		mesh.material_override = surfaces[kind]
		mesh.extra_cull_margin = .35
		mesh.visibility_range_end = 48.0 if kind in [1,4,6] else 98.0
		if kind != 0:
			mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_bats()
	var points := PackedVector3Array([
		Vector3(43,5.67,-32),Vector3(42,3.82,-29.03),Vector3(44,3.82,-29.03),
		Vector3(-27,6.27,-22.61),Vector3(64.8,5.08,-1.34),Vector3(0,8.27,-108.09)])
	for s in [-1,1]:
		points.append(Vector3(43+s*6.66,2.38,-30.6))
		points.append(Vector3(-27+s*4.41,2.69,-18.46))
		points.append(Vector3(s*2.1,4.94,-107.71))
		points.append(Vector3(104,3.61,-8+s*3.39))
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/graveyard_lantern.gdshader")
	mat.set_shader_parameter("tint",Vector3(.032,.38,.32))
	mat.render_priority = 3
	get_parent()._billboards("SpiritGlow",points,mat,6.0)


# One low-poly bat mesh, one draw per nearby flock. Movement is in the
# vertex shader so these are never actors and have no CPU update cost.
func _bats() -> void:
	var shape := SurfaceTool.new()
	shape.begin(Mesh.PRIMITIVE_TRIANGLES)
	for side in [-1,1]:
		var shoulder := Vector3(.085*side,.039,0)
		var points := [
			Vector2(0,-.224),Vector2(.095,-.103),Vector2(.34,-.207),
			Vector2(.57,-.135),Vector2(.755,.075),Vector2(.563,.022),
			Vector2(.433,.151),Vector2(.291,.095),Vector2(.199,.22),
			Vector2(.128,.16),Vector2(0,.29),Vector2(0,-.224)]
		for i in range(1,points.size()):
			shape.set_uv(Vector2.ZERO)
			shape.add_vertex(shoulder)
			for j in [i-1,i]:
				shape.set_uv(points[j])
				shape.add_vertex(Vector3(side*points[j].x,0,points[j].y))
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/graveyard_bats.gdshader")
	shape.set_material(mat)
	var bat := shape.commit()
	for place in [Vector3(-27,6.1,-27), Vector3(43,5,-31), Vector3(-46,3.8,20),
			Vector3(60,7,-6), Vector3(0,8.7,-111), Vector3(31,4.6,64)]:
		var batch := MultiMesh.new()
		batch.transform_format = MultiMesh.TRANSFORM_3D
		batch.use_custom_data = true
		batch.mesh = bat
		batch.instance_count = 5
		for i in batch.instance_count:
			batch.set_instance_transform(i,Transform3D(Basis.IDENTITY, Vector3.UP*i*.29))
			batch.set_instance_custom_data(i,Color(i*.19,7.6+i*.37,0.,1.))
		batch.custom_aabb = AABB(Vector3(-11,-1,-11),Vector3(22,4,22))
		var flock := MultiMeshInstance3D.new()
		flock.multimesh = batch
		flock.position = place
		flock.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		flock.visibility_range_end = 48.
		flock.add_to_group(&"grave_extra")
		add_child(flock)
