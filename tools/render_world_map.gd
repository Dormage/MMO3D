extends SceneTree
## Photograph one region from straight above for the world map (M).
## Called by tools/build_world_map.py, which decides what is out of date.
## Needs a display: godot --path . --script tools/render_world_map.gd -- --region=ID --nopop --out=FILE.jpg
const PIXELS := 2048
const Charts := preload("res://scripts/world_chart.gd")

func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	var out := ""
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--out="):
			out = arg.trim_prefix("--out=")
	root.mode = Window.MODE_WINDOWED
	root.size = Vector2i(320,180)
	var game = load("res://game.tscn").instantiate()
	game.set_meta("world_preview",true)
	game.get_node("Player").process_mode = Node.PROCESS_MODE_DISABLED
	game.get_node("Player").hide()
	root.add_child(game)
	current_scene = game
	while not game.links_ready:
		await physics_frame
	var id: String = root.get_node("RegionState").current_id()
	var area: Rect2 = Charts.area(id)
	# Shaders that fade things near the player must not leave a hole.
	game.player.global_position = Vector3(0,-500,0)
	for actor in get_nodes_in_group("population"):
		actor.hide()
	_show_everything(game)
	var view := SubViewport.new()
	view.size = Vector2i(PIXELS,roundi(PIXELS*area.size.y/area.size.x))
	view.world_3d = root.world_3d
	view.msaa_3d = Viewport.MSAA_4X
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	view.positional_shadow_atlas_size = 4096 # Lamps with shadows draw nothing without one.
	root.add_child(view)
	var camera := Camera3D.new()
	view.add_child(camera)
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.keep_aspect = Camera3D.KEEP_WIDTH
	camera.size = area.size.x
	camera.near = .05
	camera.far = 900.
	camera.position = Vector3(area.get_center().x,320.,area.get_center().y)
	camera.rotation_degrees = Vector3(-90,0,0)
	camera.environment = _daylight()
	camera.current = true
	for i in 40:
		await process_frame
	await RenderingServer.frame_post_draw
	var picture := view.get_texture().get_image()
	if picture and not picture.is_empty():
		picture.convert(Image.FORMAT_RGB8)
		picture.resize(picture.get_width()>>1,picture.get_height()>>1,Image.INTERPOLATE_LANCZOS)
	if picture == null or picture.is_empty() or picture.save_jpg(out,.9) != OK:
		push_error("No picture of "+id)
		quit(1)
		return
	print("WORLD_MAP ",id," ",picture.get_size())
	quit()

## Even light without fog, glow or haze, so all regions read as one map.
func _daylight() -> Environment:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("141c22")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("dfe6ee")
	env.ambient_light_energy = .75
	env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	return env

## The camera is hundreds of metres up. Distance culling would drop most props.
func _show_everything(game: Node) -> void:
	for part: GeometryInstance3D in game.find_children("*","GeometryInstance3D",true,false):
		if part.visibility_range_begin > 0.:
			part.hide() # The far stand-in of something drawn in full.
		part.visibility_range_end = 0.
		if _sky(part):
			part.hide()
		part.lod_bias = 8.
		if part is Label3D or part is GPUParticles3D or part is CPUParticles3D:
			part.hide()

## Domes around the player would cover the whole picture.
func _sky(part: GeometryInstance3D) -> bool:
	var mat: Material = part.material_override
	if not mat and part is MeshInstance3D and part.mesh and part.mesh.get_surface_count():
		mat = part.get_active_material(0)
	return mat is ShaderMaterial and mat.shader and mat.shader.resource_path.ends_with("_sky.gdshader")
