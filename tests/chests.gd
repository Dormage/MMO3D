extends Node3D
## Treasure chest gallery. Needs no server and no loot backend.
##
##   godot --path . res://tests/chests.tscn
##
## Click a chest, or press 1-6, to open it. Space opens all six on the same
## beat, R closes them. The camera has the game's angle; the wheel zooms.
##
## -- --shots DIR writes the review images and quits. Add --fixed-fps 60 before
## the --, so slow frames do not skip through an opening.

const Chest := preload("res://scripts/treasure_chest.gd")
## Seconds relative to the burst.
const MOMENTS := {"closed":-9.,"charge":-.12,"burst":.1,"opening":.3,"open":2.8}

var chests: Array[PopulationActor] = []
var camera := Camera3D.new()
var zoom := 9.4
var centre := Vector3(0,.2,.2)
var beat := INF


func _ready() -> void:
	var world := WorldEnvironment.new()
	var sky := Environment.new()
	sky.background_mode = Environment.BG_COLOR
	sky.background_color = Color("20303a")
	sky.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	sky.ambient_light_color = Color("aebfe0")
	sky.ambient_light_energy = .55
	world.environment = sky
	add_child(world)
	var sun := DirectionalLight3D.new()
	sun.light_color = Color("ffe6c4")
	sun.light_energy = .95
	sun.shadow_enabled = true
	sun.rotation_degrees = Vector3(-52,-34,0)
	add_child(sun)
	var ground := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	shape.shape = WorldBoundaryShape3D.new()
	ground.add_child(shape)
	var turf := MeshInstance3D.new()
	turf.mesh = PlaneMesh.new()
	turf.mesh.size = Vector2(80,80)
	var grass := StandardMaterial3D.new()
	grass.albedo_color = Color("2b3820")
	grass.roughness = 1.
	turf.material_override = grass
	ground.add_child(turf)
	add_child(ground)
	camera.fov = 52
	add_child(camera)
	var roster: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/chest_monsters.json"))
	for i in 6:
		var actor := PopulationActor.new()
		actor.configure(roster.actors[i])
		actor.respawn_seconds = 13.
		actor.position = Vector3((i%3-1)*3.7,0,-1.75 if i<3 else 2.1)
		add_child(actor)
		chests.append(actor)
		var tag := Label3D.new()
		tag.text = actor.display_name
		tag.modulate = actor.chest.tint.lerp(Color.WHITE,.45)
		tag.pixel_size = .007
		tag.outline_size = 8
		tag.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		tag.position = actor.position+Vector3(0,.05,1.3)
		add_child(tag)
	var args := OS.get_cmdline_user_args()
	if args.has("--shots"):
		_shots(args[args.find("--shots")+1])


func _process(_delta: float) -> void:
	var pitch := deg_to_rad(60)
	camera.look_at_from_position(centre+Vector3(0,sin(pitch),cos(pitch))*zoom,centre)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode >= KEY_1 and event.keycode <= KEY_6:
			chests[event.keycode-KEY_1].kill()
		elif event.keycode == KEY_SPACE:
			open_all()
		elif event.keycode == KEY_R:
			get_tree().reload_current_scene()
	elif event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			zoom = maxf(4.,zoom*.9)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			zoom = minf(20.,zoom*1.1)
		elif event.button_index == MOUSE_BUTTON_LEFT:
			var from := camera.project_ray_origin(event.position)
			var ray := PhysicsRayQueryParameters3D.create(from,from+camera.project_ray_normal(event.position)*60.,4)
			var hit := get_world_3d().direct_space_state.intersect_ray(ray)
			if hit:
				hit.collider.kill()


## Bigger chests build up for longer. Stagger the clicks so all lids fly at once.
func open_all() -> void:
	for actor in chests:
		get_tree().create_timer(Chest.BURST[5]-actor.chest.burst_at()+.01).timeout.connect(actor.kill)


func _shots(folder: String) -> void:
	DirAccess.make_dir_recursive_absolute(folder)
	for i in 40:
		await get_tree().process_frame
	await _save(folder,"closed")
	open_all()
	var last: PopulationActor = chests[5]
	for moment: String in MOMENTS:
		if moment == "closed":
			continue
		while not last.chest.opening or last.chest.age-last.chest.burst_at() < MOMENTS[moment]:
			await get_tree().process_frame
		await _save(folder,moment)
	get_tree().quit()


func _save(folder: String, moment: String) -> void:
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(folder.path_join("chests_%s.png" % moment))
