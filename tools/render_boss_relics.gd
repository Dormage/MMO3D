extends SceneTree
## Render the in-game geometry as 512px transparent bag art. Requires a GPU.
## godot --path . --script tools/render_boss_relics.gd -- --offline --temporary-bag
const Relic := preload("res://scripts/boss_relic.gd")

func _initialize() -> void:
	_render.call_deferred()

func _render() -> void:
	await process_frame
	var view := SubViewport.new()
	view.size = Vector2i(1024,1024)
	view.transparent_bg = true
	view.own_world_3d = true
	view.msaa_3d = Viewport.MSAA_4X
	root.add_child(view)
	var cam := Camera3D.new()
	view.add_child(cam)
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	for species in Relic.STYLES:
		var model := Relic.new()
		model.build(species)
		# Additive particles on transparent black leave RGB without coverage.
		# Bake the glints with source-over blending for the UI instead.
		var glow := model.get_surface_override_material(1) as ShaderMaterial
		var shader := Shader.new()
		shader.code = glow.shader.code.replace("blend_add", "blend_mix")
		glow.shader = shader
		view.add_child(model)
		var bounds := model.mesh.get_aabb()
		var center := model.to_global(bounds.get_center())
		cam.position = center+Vector3.BACK*10
		cam.size = maxf(bounds.size.x,bounds.size.y)*model.scale.x*1.10
		view.render_target_update_mode = SubViewport.UPDATE_ONCE
		await RenderingServer.frame_post_draw
		var art := view.get_texture().get_image()
		art.resize(512,512,Image.INTERPOLATE_LANCZOS)
		art.fix_alpha_edges()
		var path := "res://assets/ui/equipment/relic_%s.png"%species
		if art.get_used_rect().size.x<300 or art.save_png(path)!=OK:
			push_error("Failed to render "+path)
			quit(1)
			return
		print("Saved ",path)
		model.free()
	quit()
