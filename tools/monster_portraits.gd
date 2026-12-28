extends SceneTree
## Run with Godot --script res://tools/monster_portraits.gd to refresh editor thumbnails.
func _initialize() -> void:
	render.call_deferred()

func render() -> void:
	var view := SubViewport.new()
	view.size = Vector2i(640,640)
	view.own_world_3d = true
	view.transparent_bg = true
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	view.msaa_3d = Viewport.MSAA_2X
	root.add_child(view)
	var camera := Camera3D.new()
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.environment = Environment.new()
	camera.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	camera.environment.ambient_light_color = Color(.72,.79,1)
	camera.environment.ambient_light_energy = .66
	view.add_child(camera)
	# Studio lights in the portrait world. Global sky automation mutes directional lights.
	for rim in [false,true]:
		var light := OmniLight3D.new()
		light.position = Vector3(-30,40,40) if not rim else Vector3(30,25,-40)
		light.omni_range = 120
		light.omni_attenuation = 0.
		light.light_energy = 1.65 if not rim else 2.3
		light.light_color = Color("ffe9ce") if not rim else Color("92cfff")
		view.add_child(light)
	var stream = load("res://scripts/monster_stream.gd").new()
	stream.frames.append({"tick":0,"entries":{}})
	stream.render(view,5.,.01)
	var selected := OS.get_cmdline_user_args()
	for key in stream.roster:
		if not selected.is_empty() and key not in selected:
			continue
		var actor = load("res://scripts/population_actor.gd").new()
		actor.configure(stream.roster[key])
		actor.rotation.y = actor.yaw_offset
		view.add_child(actor)
		actor.set_physics_process(false)
		if actor.chest:
			# Frame the chest itself, not the light around it.
			for part in actor._model.find_children("*","GeometryInstance3D",true,false):
				part.visible = part is MeshInstance3D and part.skin != null
		if key == "veilbloom":
			# Loose pollen turns into dark specks on a transparent background.
			for part in actor.find_children("*","MultiMeshInstance3D",true,false):
				part.visible = false
		if key == "maw_of_dust":
			# His tail is buried in the game, so keep it out of the picture.
			var spine: Skeleton3D = actor._model.find_children("*","Skeleton3D",true,false)[0]
			actor._player.pause()
			spine.set_bone_pose_scale(spine.find_bone("Tail0"),Vector3.ONE*.001)
		var center: Vector3 = Vector3.UP*actor.model_height*.5
		camera.size = actor.model_height*3.5
		var angle := .62 if "elephant" in key or key == "gloamstalker" else .34
		camera.position = center+Vector3(angle,.23,1)*50
		camera.look_at(center)
		for frame in 4:
			await RenderingServer.frame_post_draw
		var image := view.get_texture().get_image()
		var rect := image.get_used_rect()
		if actor.chest:
			# The HUD draws portraits into a square.
			var side := maxi(rect.size.x,rect.size.y)
			rect = Rect2i(rect.get_center()-Vector2i.ONE*(side/2),Vector2i.ONE*side)
		if rect.has_area():
			var icon := image.get_region(rect)
			var scale := 192./maxi(rect.size.x,rect.size.y)
			icon.resize(maxi(1,roundi(rect.size.x*scale)),maxi(1,roundi(rect.size.y*scale)),Image.INTERPOLATE_LANCZOS)
			icon.save_webp("res://backend_v2/admin/monsters/"+key+".webp",false,.94)
			icon.save_webp("res://assets/ui/portraits/"+key+".webp",false,.94)
			print(key," ",rect)
		actor.free()
	quit()
