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
	# Stacked roofs and joined streets must behave like the non-colliding
	# canopy. Only the centre opens, and picking follows the visible scene.
	game.debug_camera_to(game.player.global_position,20.)
	var center: Vector2 = game.camera.unproject_position(game.player.global_position+Vector3.UP*1.04)
	var edge := center+Vector2(152,0)
	var ray := _ray(game,center)
	var edge_ray := _ray(game,edge)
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
	await physics_frame
	for width in [12.,34.]:
		box.mesh.size = Vector3(width,1,9)
		var open_view := await capture()
		var picked: Dictionary = game.pick_world(ray)
		var raw := space.intersect_ray(ray)
		var outside := space.intersect_ray(edge_ray)
		var scale := Vector2(open_view.get_size())/root.get_visible_rect().size
		var inner := error_at(clear_view,open_view,Vector2i(center*scale))
		game.free_cam = true
		var blocked := await capture()
		var outer := error_at(blocked,open_view,Vector2i(edge*scale))
		print("STACK width=",width," centre error=",inner," edge error=",outer," picked=",picked.get("collider"))
		ok = ok and inner<.09 and outer<.02 and not original.is_empty() and not outside.is_empty()
		ok = ok and picked.get("collider")==original.get("collider") and raw.collider!=picked.collider
		ok = ok and game.pick_world(ray).collider==raw.collider and not cut.patch.visible
		game.free_cam = false
		await process_frame
		await process_frame
		ok = ok and game.pick_world(edge_ray).collider==outside.collider
		ok = ok and cut.patch.visible and cut.view.size==Vector2i(256,256)
		for roof in roofs:
			ok = ok and roof.layers==1 and roof.material_overlay==null and roof.visible
	# Align a speaker between the hero and camera, with the stacked
	# roofs still in place. The cut must include both characters.
	# Separate this fixture from the real world layout.
	for actor in get_nodes_in_group(cut.NPC_GROUP):
		actor.hide()
	var speaker := Node3D.new()
	game.add_child(speaker)
	speaker.add_to_group(cut.NPC_GROUP)
	var bystander := Node3D.new()
	game.add_child(bystander)
	bystander.add_to_group(cut.NPC_GROUP)
	# Closer but off to the side. It used to suppress the farther blocker.
	bystander.global_position = game.player.global_position + game.camera.global_basis.x * 1.55 + game.camera.global_basis.z * .5
	speaker.global_position = game.player.global_position + game.camera.global_basis.z * 1.8
	await capture()
	var mask: Image = cut.silhouette.get_texture().get_image()
	var bounds := mask.get_used_rect()
	print("SPEAKER hero mask=",bounds," clearance=",cut.blend.get_shader_parameter("hero_depth")-cut.slice.near)
	ok = ok and bounds.has_point(mask.get_size()/2) and bounds.size.x < mask.get_width()/2
	ok = ok and cut.slice.near < cut.blend.get_shader_parameter("hero_depth")-2.5
	ok = ok and cut.blend.get_shader_parameter("speaker_count") == 2
	var aligned_near: float = cut.slice.near
	bystander.global_position = game.player.global_position + game.camera.global_basis.z * 1.25
	await capture()
	ok = ok and cut.blend.get_shader_parameter("overlap") and cut.blend.get_shader_parameter("speaker_count") == 2
	ok = ok and is_equal_approx(aligned_near,cut.slice.near)
	bystander.queue_free()
	speaker.global_position += game.camera.global_basis.x * 1.1
	await capture()
	ok = ok and cut.slice.near > aligned_near and cut.slice.near < aligned_near + 1.7
	speaker.global_position += game.camera.global_basis.x * 1.35
	await capture()
	ok = ok and cut.silhouette.render_target_update_mode == SubViewport.UPDATE_DISABLED
	ok = ok and not cut.blend.get_shader_parameter("overlap")
	ok = ok and cut.blend.get_shader_parameter("speaker_count") == 1
	ok = ok and cut.slice.near > aligned_near
	speaker.queue_free()
	await capture()
	ok = ok and cut.blend.get_shader_parameter("speaker_count") == 0
	ok = ok and is_equal_approx(cut.slice.near,cut.blend.get_shader_parameter("hero_depth")-cut.CLEARANCE)
	unload_current_scene()
	await create_timer(.4).timeout
	if not ok:
		push_error("Obstruction fade regression")
	quit(0 if ok else 1)

func _ray(game: Node, point: Vector2) -> PhysicsRayQueryParameters3D:
	var origin: Vector3 = game.camera.project_ray_origin(point)
	var ray := PhysicsRayQueryParameters3D.create(origin,origin+game.camera.project_ray_normal(point)*800.,3)
	ray.exclude = [game.player.get_rid()]
	return ray
