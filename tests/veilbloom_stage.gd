extends Node3D
## Veilbloom gallery. Needs no server: drives the shipped actor, clips and
## effects on the same clock that online combat uses.
##
##   godot --path . res://tests/veilbloom_stage.tscn
##
## A attack   I idle   W walk   R run   H hit   D death   S slow motion
## V next camera   wheel zoom
##
## -- --shots DIR writes frames and quits (add --fixed-fps 60 before the --).
## Options: --clip=attack|idle|walk|run|hit|die --cam=game|close|side
## --from=0 --to=2 --step=0.1 --size=420 --range=5
const VIEWS := ["game","close","side"]
var species := "veilbloom"
var roster := "res://data/cave2_monsters.json"
var windup := 130.
var distance := "5"
var ground := Color("23262f")
var daylight := .42
var actor: PopulationActor
var target: CharacterBody3D
var camera := Camera3D.new()
var view := "close"
var zoom := 13.
var clock := 0.
var clip := "attack"
var skill := ""
var second_skill := "" # Key K switches to it, where a monster has one.

func option(name: String, fallback: String) -> String:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--"+name+"="):
			return arg.get_slice("=",1)
	return fallback

func _ready() -> void:
	var world := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("0d1420")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("9fb0dc")
	env.ambient_light_energy = .3
	world.environment = env
	add_child(world)
	var sun := DirectionalLight3D.new()
	sun.light_color = Color("d9deff")
	sun.light_energy = daylight
	sun.shadow_enabled = true
	sun.rotation_degrees = Vector3(-55,-30,0)
	add_child(sun)
	var terrain := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	shape.shape = WorldBoundaryShape3D.new()
	terrain.add_child(shape)
	var floor_mesh := MeshInstance3D.new()
	floor_mesh.mesh = PlaneMesh.new()
	floor_mesh.mesh.size = Vector2(80,80)
	var stone := StandardMaterial3D.new()
	stone.albedo_color = ground
	stone.roughness = 1.
	floor_mesh.material_override = stone
	terrain.add_child(floor_mesh)
	add_child(terrain)
	spawn()
	target = load("res://player.tscn").instantiate()
	target.preview_only = true
	add_child(target)
	target.position = Vector3(0,0,float(option("range",distance)))
	target.rotation.y = PI
	camera.fov = 52
	add_child(camera)
	camera.make_current()
	view = option("cam",view)
	clip = option("clip",clip)
	skill = option("skill","")
	zoom = float(option("zoom","13"))
	start()
	var args := OS.get_cmdline_user_args()
	if args.has("--shots"):
		set_process(false)
		set_process_unhandled_input(false)
		shots(args[args.find("--shots")+1])

func spawn() -> void:
	for row in JSON.parse_string(FileAccess.get_file_as_string(roster)).actors:
		if row.key == species:
			actor = PopulationActor.new()
			actor.configure(row)
	add_child(actor)
	actor.set_physics_process(false)

func start() -> void:
	clock = 0.
	actor.strike.stop_cast()
	if clip == "attack":
		actor.strike.begin(0,windup,target,skill)
	else:
		actor._player.play(actor._clips[clip],.1)

func advance(delta: float) -> void:
	var before := clock
	clock += delta
	if clip == "attack":
		var tick := clock*100.
		if before*100. < windup and tick >= windup:
			actor.strike.release(windup,target,skill)
		actor.strike.sample(tick)
		if clock > 3.1:
			start()
	elif clip in ["walk","run"]:
		var pace: Array = actor.PACED_STRIDE.get(species,[1.35,2.8])
		actor.position.z = fposmod(clock*pace[0 if clip=="walk" else 1]+4.,8.)-4.
	elif clock > actor._player.current_animation_length+1. and clip in ["hit","die"]:
		start()

func _process(delta: float) -> void:
	advance(delta)
	frame()

func frame() -> void:
	var focus := Vector3(0,1.1,target.position.z*.42) if clip == "attack" else Vector3(0,1.2,0)
	var at := Vector3(.0,.79,.62)*zoom
	if view == "close":
		at = Vector3(4.6,2.6,3.2)*(1. if clip == "attack" else .8)
		if clip != "attack": at = Vector3(2.4,1.5,3.6)
	elif view == "side":
		at = Vector3(8.2,1.2,0)
	camera.look_at_from_position(focus+at,focus)

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed:
		zoom = clampf(zoom+(1. if event.button_index == MOUSE_BUTTON_WHEEL_DOWN else -1. if event.button_index == MOUSE_BUTTON_WHEEL_UP else 0.),4.,24.)
	if not event is InputEventKey or not event.pressed or event.echo:
		return
	var keys := {KEY_A:"attack",KEY_I:"idle",KEY_W:"walk",KEY_R:"run",KEY_H:"hit",KEY_D:"die"}
	if keys.has(event.keycode):
		clip = keys[event.keycode]
		actor.position = Vector3.ZERO
		start()
	elif event.keycode == KEY_K and second_skill:
		skill = "" if skill else second_skill
		clip = "attack"
		start()
	elif event.keycode == KEY_V:
		view = VIEWS[(VIEWS.find(view)+1)%VIEWS.size()]
	elif event.keycode == KEY_S:
		Engine.time_scale = .25 if Engine.time_scale == 1. else 1.

func shots(dir: String) -> void:
	var window := get_window()
	window.set_flag(Window.FLAG_NO_FOCUS,true)
	window.mode = Window.MODE_WINDOWED
	window.size = Vector2i.ONE*int(option("size","420"))
	window.content_scale_mode = Window.CONTENT_SCALE_MODE_DISABLED
	for i in 12:
		await get_tree().process_frame
	start()
	frame()
	await get_tree().process_frame
	var next := float(option("from","0"))
	var last := float(option("to","2"))
	while next <= last:
		await RenderingServer.frame_post_draw
		if clock >= next-.0001:
			var image := get_viewport().get_texture().get_image()
			image.save_jpg("%s/%04d.jpg" % [dir,roundi(clock*1000)],.93)
			next += float(option("step","0.1"))
		advance(1./60.)
		frame()
		await get_tree().process_frame
	get_tree().quit()
