extends SceneTree
## Run graphically with --script tests/test_relic_cutaway.gd -- --temporary-bag --offline
## In open air the scenery reveal must not replace the flying wings with ground.
class Scene extends Node3D:
	var free_cam := false
	var _free_return := 0.

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	if DisplayServer.get_name()=="headless":
		push_error("A graphical renderer is required for depth checks")
		quit(1)
		return
	root.mode = Window.MODE_WINDOWED
	root.size = Vector2i(1280,720)
	root.content_scale_size = root.size
	var scene := Scene.new()
	root.add_child(scene)
	var camera := Camera3D.new()
	scene.add_child(camera)
	camera.fov = 52.
	camera.current = true
	var hero := Node3D.new()
	scene.add_child(hero)
	var cut := preload("res://scripts/view_cutaway.gd").new()
	scene.add_child(cut)
	cut.setup(scene,camera,hero)
	var floor_mesh := MeshInstance3D.new()
	floor_mesh.mesh = PlaneMesh.new()
	floor_mesh.mesh.size = Vector2(70,70)
	var grass := StandardMaterial3D.new()
	grass.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	grass.albedo_color = Color.GREEN
	floor_mesh.material_override = grass
	scene.add_child(floor_mesh)
	var wings := preload("res://scripts/boss_relic.gd").new()
	wings.build("black_dragon")
	hero.add_child(wings)
	wings.position = Vector3(0,2.1,.21)
	wings.rotation.y = PI
	var target := Vector3.UP*1.04
	var worst := 0.
	for i in 4: await RenderingServer.frame_post_draw
	for distance in [18.,26.]:
		camera.look_at_from_position(target+Vector3(0,sin(PI/3.),.5)*distance,target)
		for frame in 12:
			for surface in 2:
				var mat := wings.get_surface_override_material(surface)
				mat.set_shader_parameter("clock",frame*TAU/6.)
				mat.set_shader_parameter("beat",1.)
				mat.set_shader_parameter("stride",float(frame>=6))
			scene.free_cam = true
			await process_frame
			await RenderingServer.frame_post_draw
			var raw := root.get_texture().get_image()
			scene.free_cam = false
			await process_frame
			await RenderingServer.frame_post_draw
			if not cut.patch.visible:
				push_error("Scenery cutaway inactive")
				quit(1)
				return
			var result := root.get_texture().get_image()
			var solid := 0
			var holes := 0
			for y in range(220,500):
				for x in range(450,830):
					# Compare interiors. A one-pixel silhouette difference is expected
					# when filtering the 256px reveal over the full resolution view.
					if raw.get_pixel(x,y).g < .32 and raw.get_pixel(x-1,y).g < .5 and raw.get_pixel(x+1,y).g < .5 \
							and raw.get_pixel(x,y-1).g < .5 and raw.get_pixel(x,y+1).g < .5:
						solid += 1
						# Only count green floor pixels, ignoring white glints.
						var pixel := result.get_pixel(x,y)
						if pixel.g > .65 and pixel.g - pixel.b > .28:
							holes += 1
			var lost := float(holes)/maxi(1,solid)
			print("WINGS ",distance," pose=",frame," solid=",solid," lost=",lost)
			worst = maxf(worst,lost if solid>100 else 1.)
	scene.free()
	quit(int(worst>.02))
