extends SceneTree
## Write Palegrave's visible scenery as raw triangles. Called by
## tools/build_graveyard_obstacles.py, which turns it into walk obstacles.

func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	var out := ""
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--out="):
			out = arg.trim_prefix("--out=")
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	while not game.links_ready:
		await physics_frame
	var list := FileAccess.open(out.path_join("list.txt"),FileAccess.WRITE)
	var n := 0
	for mi: MeshInstance3D in game.map.find_children("*","MeshInstance3D",true,false):
		var part := String(mi.name)
		if not (mi.mesh is ArrayMesh) or not (part.begins_with("SM_") or part.begins_with("GravePatch")):
			continue
		for s in mi.mesh.get_surface_count():
			var mat: Material = mi.mesh.surface_get_material(s)
			var arrays: Array = mi.mesh.surface_get_arrays(s)
			var corners: PackedVector3Array = mi.global_transform*arrays[Mesh.ARRAY_VERTEX]
			var index = arrays[Mesh.ARRAY_INDEX]
			if index:
				var flat := PackedVector3Array()
				for i in index:
					flat.append(corners[i])
				corners = flat
			var file := FileAccess.open(out.path_join("%d.tris"%n),FileAccess.WRITE)
			file.store_buffer(corners.to_byte_array())
			var surface: String = mi.mesh.surface_get_name(s)
			var look := String(mat.resource_name).to_lower() if mat else ""
			list.store_line("%d\t%s\t%s\t%s"%[n,part,surface,look])
			n += 1
	list.close()
	print("DUMPED ",n)
	quit()
