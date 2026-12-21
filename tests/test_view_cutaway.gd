extends SceneTree
## Run graphically with --script tests/test_view_cutaway.gd -- --region=town --temporary-bag
## Compare the same camera rays before, during and after a non-colliding obstruction.
func _initialize() -> void:
	run.call_deferred()

func capture() -> Image:
	for i in 5:
		await process_frame
	await RenderingServer.frame_post_draw
	return root.get_texture().get_image()

func error_at(a: Image,b: Image,center: Vector2i) -> float:
	var total := 0.
	for x in range(-14,15):
		for y in range(-14,15):
			var p := center + Vector2i(x,y)
			var diff := a.get_pixelv(p)-b.get_pixelv(p)
			total += absf(diff.r)+absf(diff.g)+absf(diff.b)
	return total/(29*29*3)

func run() -> void:
	if DisplayServer.get_name()=="headless":
		push_error("A graphical renderer is required for depth checks")
		quit(1)
		return
	root.mode = Window.MODE_WINDOWED
	root.size = Vector2i(1280,720)
	root.content_scale_size = root.size
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 80:
		await physics_frame
	var cut = game.get_node("ViewCutaway")
	game.set_process(false)
	var box := MeshInstance3D.new()
	box.mesh = BoxMesh.new()
	box.mesh.size = Vector3(12,1,9)
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color("961359")
	box.material_override = mat
	box.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	game.add_child(box)
	var ok := true
	for dist in [18.,26.]:
		var anchor: Vector3 = game.player.global_position+Vector3.UP*1.04
		game.debug_camera_to(game.player.global_position+Vector3(3,0,2),dist)
		box.global_position = anchor.lerp(game.camera.global_position,.35)
		box.hide()
		var clear := await capture()
		var projected: Vector2 = game.camera.unproject_position(anchor)
		var center := Vector2i(projected*Vector2(clear.get_size())/root.get_visible_rect().size)
		game.free_cam = true
		box.show()
		var blocked := await capture()
		ok = ok and not cut.patch.visible and cut.view.render_target_update_mode==SubViewport.UPDATE_DISABLED
		game.free_cam = false
		var revealed := await capture()
		box.hide()
		var restored := await capture()
		var before := error_at(clear,blocked,center)
		var after := error_at(clear,revealed,center)
		var outside := error_at(blocked,revealed,center+Vector2i(125,0))
		print("CUTAWAY distance=",dist," blocked=",before," revealed=",after," edge=",outside)
		ok = ok and before>.1 and after<before*.6 and outside<.02 and error_at(clear,restored,center)<.08
	# Stack two map objects. A click outside the original spotlight must reach
	# the same destination as before, while raw physics still hits the roof.
	game.debug_camera_to(game.player.global_position,20.)
	var point: Vector2 = game.camera.unproject_position(game.player.global_position)+Vector2(152,0)
	var origin: Vector3 = game.camera.project_ray_origin(point)
	var ray := PhysicsRayQueryParameters3D.create(origin,origin+game.camera.project_ray_normal(point)*800.,3)
	ray.exclude = [game.player.get_rid()]
	var space: PhysicsDirectSpaceState3D = game.player.get_world_3d().direct_space_state
	var original := space.intersect_ray(ray)
	var clear_view := await capture()
	var roofs := [box,box.duplicate()]
	game.add_child(roofs[1])
	for i in 2:
		var roof: MeshInstance3D = roofs[i]
		roof.global_position = game.player.global_position.lerp(game.camera.global_position,.35+i*.15)
		roof.show()
		var body := StaticBody3D.new()
		body.collision_layer = 2
		body.set_meta(&"obstruction_mesh",roof)
		roof.add_child(body)
		var shape := CollisionShape3D.new()
		shape.shape = BoxShape3D.new()
		shape.shape.size = roof.mesh.size
		body.add_child(shape)
	await create_timer(.2).timeout
	var open_view := await capture()
	var picked: Dictionary = game.pick_world(ray)
	var delta := error_at(clear_view,open_view,Vector2i(point))
	print("STACK faded=",cut.faded.size()," edge error=",delta," picked=",picked.get("collider"))
	ok = ok and cut.faded.size()==2 and delta<.09 and not original.is_empty()
	ok = ok and picked.get("collider")==original.get("collider") and space.intersect_ray(ray).collider!=picked.collider
	game.free_cam = true
	await capture()
	ok = ok and cut.faded.is_empty() and box.layers==1 and roofs[1].layers==1
	# Reuse one roof as a joined mesh with a wide footprint.
	roofs[1].hide()
	roofs[1].get_child(0).collision_layer = 0
	box.mesh.size = Vector3(34,1,9)
	game.free_cam = false
	await create_timer(.2).timeout
	var joined := await capture()
	var joined_error := error_at(clear_view,joined,Vector2i(point))
	print("JOINED merged=",cut.merged," error=",joined_error)
	ok = ok and cut.merged and not cut.patch.visible and joined_error<.09
	game.free_cam = true
	await capture()
	ok = ok and box.material_overlay == null and box.layers == 1
	unload_current_scene()
	await create_timer(.4).timeout
	if not ok:
		push_error("Obstruction fade regression")
	quit(0 if ok else 1)
