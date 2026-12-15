extends SceneTree
## A shared vertex straddles the cell boundary. Verify winding, attributes,
## material assignment and shadow ownership survive repartitioning.
const Cover := preload("res://scripts/island_ground_cover.gd")

func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	var plant := MeshInstance3D.new()
	root.add_child(plant)
	var mesh := ArrayMesh.new()
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = PackedVector3Array([
		Vector3(-1,0,1),Vector3(-1,0,2),Vector3(0,0,2),Vector3(1,0,1)])
	arrays[Mesh.ARRAY_TEX_UV] = PackedVector2Array([Vector2.ZERO,Vector2.ONE,Vector2.UP,Vector2.RIGHT])
	arrays[Mesh.ARRAY_INDEX] = PackedInt32Array([0,1,2,3,0,2])
	var leaves := StandardMaterial3D.new()
	var grass := StandardMaterial3D.new()
	for mat in [leaves,grass]:
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
		mesh.surface_set_material(mesh.get_surface_count()-1,mat)
	plant.mesh = mesh
	Cover.bake(plant,[1])
	var valid := plant.get_child_count() == 2 and plant.mesh.get_surface_count() == 1
	valid = valid and plant.mesh.surface_get_material(0) == leaves and plant.cast_shadow != 0
	var cursor := 0
	for patch: MeshInstance3D in plant.get_children():
		valid = valid and patch.cast_shadow == 0 and patch.mesh.surface_get_material(0) == grass
		var part := patch.mesh.surface_get_arrays(0)
		for index in part[Mesh.ARRAY_INDEX]:
			var src: int = arrays[Mesh.ARRAY_INDEX][cursor]
			for channel in [Mesh.ARRAY_VERTEX,Mesh.ARRAY_TEX_UV]:
				valid = valid and part[channel][index] == arrays[channel][src]
			cursor += 1
	valid = valid and cursor == 6
	print("ISLAND_COVER_TEST passed=",valid)
	quit(0 if valid else 1)
