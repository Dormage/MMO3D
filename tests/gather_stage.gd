extends Node3D
## Gathering gallery. Needs no server: a small mock feeds the resource rows the
## real server sends into the real gathering.gd.
##
##   godot --path . res://tests/gather_stage.tscn
##
## 1 chop   2 mine   T next tool tier   C cape on/off   X interrupt
## F finish the resource   S slow motion   V next camera   wheel zoom
##
## -- --shots DIR writes frame sequences and quits (add --fixed-fps 60 before
## the --). Options: --kind=ore|wood --cam=game|close|side --bare --tier=3
## --hp=10 --heading=0 --from=0.0 --to=1.2 --step=0.1 --stop=SECONDS --peer

const Gathering := preload("res://scripts/gathering.gd")
const TOOLS := {"ore":"pickaxe","wood":"woodcutting_axe"}

class Net extends Node:
	var primary := false
	var self_id := 1
	var clock := 0.0
	var region_code := 0
	var retry_until := 0
	var steering := false
	var peers := {}
	var combat_frames := []
	func gather(_id: int, _goal := Vector3.INF) -> void: pass

## What gathering.gd needs from the combat node.
class Battle extends Node3D:
	var player: CharacterBody3D
	var camera: Camera3D
	var last_frame := {}
	func _hero(net: Node, id: int) -> CharacterBody3D:
		return player if net.self_id == id else net.peers.get(id)

var net := Net.new()
var battle := Battle.new()
var field: Node3D
var camera := Camera3D.new()
var player: CharacterBody3D
var workers := {}
var rows := {}
var queued := []
var tick := 0
var serial := 0
var view := "game"
var zoom := 13.0
var cape := true
var tier := 3
var focus := Vector3.ZERO

func _ready() -> void:
	_world()
	add_child(net)
	camera.fov = 52
	add_child(camera)
	player = hero(1,Vector3.ZERO)
	battle.player = player
	battle.camera = camera
	battle.set_meta("world_preview",true)
	field = Gathering.new()
	field.set_meta("world_preview",true)
	add_child(battle)
	battle.add_child(field)
	field.online = true
	camera.make_current()
	var args := OS.get_cmdline_user_args()
	if args.has("--shots"):
		_shots(args[args.find("--shots")+1])
	else:
		work(1,"wood")

func _world() -> void:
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
	sun.light_energy = 1.1
	sun.shadow_enabled = true
	sun.rotation_degrees = Vector3(-52,-34,0)
	add_child(sun)
	var ground := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	shape.shape = WorldBoundaryShape3D.new()
	ground.add_child(shape)
	var turf := MeshInstance3D.new()
	turf.mesh = PlaneMesh.new()
	turf.mesh.size = Vector2(120,120)
	var grass := StandardMaterial3D.new()
	grass.albedo_color = Color("4a5a34")
	grass.roughness = 1.
	turf.material_override = grass
	ground.add_child(turf)
	add_child(ground)

func hero(id: int, at: Vector3) -> CharacterBody3D:
	var body: CharacterBody3D = load("res://player.tscn").instantiate()
	body.preview_only = true
	body.position = at
	add_child(body)
	body.network = net
	if id != 1:
		body.set_meta("peer_id",id)
		net.peers[id] = body
	return body

func dress(body: CharacterBody3D, kind: String) -> void:
	body.equip_item("main_hand",TOOLS[kind],tier)
	body.equip_item("back","cape" if cape else "",4)

## Starts `worker` on a fresh resource 1.8 m in front, the server's usual reach.
func work(worker: int, kind: String, hp := 10, heading := Vector3.FORWARD) -> int:
	var body: CharacterBody3D = player if worker == 1 else net.peers[worker]
	dress(body,kind)
	stop(worker)
	for id in rows.keys():
		if rows[id].owner == worker:
			rows.erase(id)
	serial += 1
	var at := body.global_position+heading*1.8
	at.y = 0.
	rows[serial] = {"id":serial,"kind":kind,"site":serial,"hp":hp,"worker":0,"start":0,"contact":0,"next":tick+20,
		"owner":worker,"coords":[at.x*1000,0,at.z*1000]}
	workers[worker] = serial
	return serial

func stop(worker: int) -> void:
	if workers.has(worker) and rows.has(workers[worker]):
		rows[workers[worker]].worker = 0
		rows[workers[worker]].contact = 0
	workers.erase(worker)

## The same clockwork as gathering/advance.rs, in 100 ticks a second.
func _turn() -> void:
	tick += 5
	for worker in workers.keys():
		var row: Dictionary = rows.get(workers[worker],{})
		if row.is_empty(): continue
		row.worker = worker
		var interval := 130-10*tier
		if tick >= row.next and row.contact == 0:
			row.start = tick
			row.contact = tick+interval*3/5
			row.next = tick+interval
		if row.contact and tick >= row.contact:
			row.contact = 0
			row.hp -= 1
			if row.hp == 0:
				rows.erase(row.id)
				workers.erase(worker)
	queued.append({"tick":tick,"resourcesPresent":true,"resources":rows.values().duplicate(true)})

func _physics_process(delta: float) -> void:
	net.clock += delta*100
	while tick <= net.clock+5:
		_turn()
	while not queued.is_empty() and queued.front().tick <= net.clock:
		battle.last_frame = queued.pop_front()
	for body in [player]+net.peers.values():
		body.apply_server_position(body.global_position,delta)

func _process(_delta: float) -> void:
	var middle := focus+Vector3(0,.95,-.75)
	match view:
		"game":
			var pitch := deg_to_rad(60)
			middle = focus+Vector3.UP*.9
			camera.look_at_from_position(middle+Vector3(0,sin(pitch),cos(pitch))*zoom,middle)
		"close": camera.look_at_from_position(middle+Vector3(2.5,1.5,2.3),middle)
		"side": camera.look_at_from_position(middle+Vector3(4.1,.35,0),middle)
		"back": camera.look_at_from_position(middle+Vector3(-1.7,1.3,3.4),middle)
		"tall": camera.look_at_from_position(middle+Vector3(6.6,2.6,3.2),middle+Vector3(0,.7,-.6))

static func option(name: String, fallback: String) -> String:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--"+name+"="):
			return arg.get_slice("=",1)
	return fallback

func _shots(folder: String) -> void:
	DirAccess.make_dir_recursive_absolute(folder)
	# Stay out of the way of whoever is using this desktop.
	set_process_unhandled_input(false)
	get_window().set_flag(Window.FLAG_NO_FOCUS,true)
	get_window().set_flag(Window.FLAG_MOUSE_PASSTHROUGH,true)
	get_window().mode = Window.MODE_WINDOWED
	get_window().content_scale_mode = Window.CONTENT_SCALE_MODE_DISABLED
	get_window().size = Vector2i.ONE*int(option("size","420"))
	view = option("cam","game")
	zoom = float(option("zoom","9"))
	cape = not OS.get_cmdline_user_args().has("--bare")
	tier = int(option("tier","3"))
	for i in 40: await get_tree().process_frame
	var worker := 1
	if OS.get_cmdline_user_args().has("--peer"):
		player.position.x = 30
		hero(2,Vector3.ZERO)
		worker = 2
	var id := work(worker,option("kind","wood"),int(option("hp","10")),Vector3.FORWARD.rotated(Vector3.UP,deg_to_rad(float(option("heading","0")))))
	while rows[id].start == 0 or net.clock < rows[id].start: await get_tree().process_frame
	var from := float(option("from","0"))
	var to := float(option("to","1.2"))
	var step := float(option("step","0.1"))
	var halt := float(option("stop","999"))
	var name_ := option("name","shot")
	var frame := 0
	var next := from
	while next < to:
		var now := frame/60.
		if now >= halt:
			stop(worker)
			halt = 999.
		if now >= next-.001:
			await RenderingServer.frame_post_draw
			var image := get_viewport().get_texture().get_image()
			image.save_png("%s/%s_%04d.png"%[folder,name_,roundi(next*1000)])
			next += step
		await get_tree().process_frame
		frame += 1
	get_tree().quit()

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP: zoom = maxf(4.,zoom*.9)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN: zoom = minf(28.,zoom*1.1)
	if not event is InputEventKey or not event.pressed or event.echo: return
	var current: Dictionary = rows.get(workers.get(1,0),{})
	match event.keycode:
		KEY_1: work(1,"wood")
		KEY_2: work(1,"ore")
		KEY_T:
			tier = tier%6+1
			work(1,current.get("kind","wood"))
		KEY_C:
			cape = not cape
			work(1,current.get("kind","wood"))
		KEY_X: stop(1)
		KEY_F: if current: current.hp = 1
		KEY_S: Engine.time_scale = .2 if Engine.time_scale > .5 else 1.
		KEY_V: view = {"game":"close","close":"side","side":"back","back":"tall","tall":"game"}[view]
