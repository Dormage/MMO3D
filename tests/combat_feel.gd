extends Node3D
## Combat feel gallery. Needs no server: a small mock feeds the same frames the
## real one sends into the real online_combat.gd, through the game's camera angle.
##
##   godot --path . res://tests/combat_feel.tscn
##
## 1 basic hit   2 heavy skill   3 staff cast    4 bow skill     5 crushing hit
## Q timed block parried         W barrier hit   E dash/heal     R monster hits you
## F everyone fights (crowd)     Space auto-attack on/off        T slow motion
## S swarm around you, then Tab moves the target like in the game
## Tab next monster   G next weapon   P duel a player   wheel zoom
## Strengths and durations: scripts/combat_tuning.gd
##
## -- --shots DIR [--only=name,name] writes frame sequences and quits. Add
## --fixed-fps 60 before the --. -- --bench [--crowd=N] prints frame cost.

const COMBAT := "res://scripts/online_combat.gd"
const MOBS := ["wolf","golem1","road_breaker","cloudhart","ossivar"]
const ARMS := ["longsword","arming_sword","waraxe","scythe","long_spear","mace","curse_staff","great_bow"]
const ME := 1

class Net extends Node:
	var primary := false
	var self_id := 1
	var clock := 100.0
	var retry_until := 0
	var resumed := 0
	var combat_frames: Array = []
	var frames: Array = []
	var peers := {}
	var monsters := {"actors":{}}
	var monster_tiers := {}
	var selection_sequence := -1
	var pending_move := -1
	var steering := false
	var region_code := 0
	var chat = null
	var arena = null
	func combat_intent(_slot: int, _id := 0) -> void: pass
	func inspect_target(_id: int) -> void: pass

var player: CharacterBody3D
var camera := Camera3D.new()
var nav: Node3D = Node3D.new()
var map: Node = self
var loot_view: Node = self
var drops: Array[Node3D] = []
var town_services = null
var net := Net.new()
var combat: Node
var heroes := {}
var monsters := {}
var pending: Array[Dictionary] = []
var next_tick := 105
var next_mob := 10
var zoom := 13.0
var focus := Vector3.ZERO
var auto := false
var auto_left := 0.0
var mob_kind := 0
var arm := 0
var clean := false
var manual := false
var foes: Array = []

func spawn_point() -> Vector3:
	return Vector3.ZERO

func _ready() -> void:
	_world()
	add_child(nav)
	camera.name = "RPGCamera"
	camera.fov = 52
	add_child(camera)
	add_child(net)
	player = _hero(ME,Vector3(0,0,1.0),"longsword")
	combat = load(COMBAT).new()
	add_child(combat)
	combat.hud.get_node("Minimap").queue_free()
	spawn(MOBS[0],Vector3(0,0,-.75))
	_place_camera()
	var args := OS.get_cmdline_user_args()
	if args.has("--shots"):
		clean = true
		_shots(args[args.find("--shots")+1])
	elif args.has("--bench"):
		clean = true
		_bench()
	else:
		var help := Label.new()
		help.text = "1 hit  2 heavy  3 cast  4 bow  5 crush  |  Q parry  W barrier  E heal  R get hit  |  F crowd  S swarm  Space auto  T slow  Tab monster  G weapon  P duel  N numbers"
		help.position = Vector2(20,860)
		combat.hud.add_child(help)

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

func _hero(id: int, at: Vector3, weapon: String) -> CharacterBody3D:
	var hero: CharacterBody3D = load("res://player.tscn").instantiate()
	hero.preview_only = true
	hero.position = at
	add_child(hero)
	hero.equip_item("main_hand",weapon,3)
	hero.network = net
	if id != ME:
		hero.set_meta("peer_id",id)
		net.peers[id] = hero
	heroes[id] = {"hp":500,"max":500,"target":0,"effects":{},"name":"Hero %d"%id,"hostile":id!=ME}
	return hero

func body(id: int) -> CharacterBody3D:
	return player if id == ME else net.peers[id]

func spawn(kind: String, at: Vector3) -> int:
	var row: Dictionary = _roster()[kind]
	var mob := PopulationActor.new()
	mob.configure(row)
	mob.position = at
	mob.add_to_group("server_monsters")
	mob.add_to_group("island_enemies")
	var id := next_mob
	next_mob += 1
	mob.set_meta("server_id",id)
	add_child(mob)
	mob.set_physics_process(false)
	net.monsters.actors[id] = mob
	monsters[id] = {"hp":mob.base_health*20,"max":mob.base_health*20,"effects":{}}
	return id

static var _known := {}
func _roster() -> Dictionary:
	if _known.is_empty():
		for file in DirAccess.get_files_at("res://data"):
			if not file.ends_with("_monsters.json"): continue
			var data = JSON.parse_string(FileAccess.get_file_as_string("res://data/"+file))
			for entry in (data.get("actors",[]) if data is Dictionary else data):
				if entry is Dictionary and entry.has("key"): _known[entry.key] = entry
	return _known

func clear() -> void:
	pending.clear()
	for id in net.monsters.actors.keys():
		if is_instance_valid(net.monsters.actors[id]): net.monsters.actors[id].queue_free()
	net.monsters.actors.clear()
	monsters.clear()
	foes.clear()
	heroes[ME].target = 0
	for id in net.peers.keys():
		net.peers[id].queue_free()
		heroes.erase(id)
	net.peers.clear()
	combat.hud.numbers.clear()
	player.position = Vector3(0,0,1)
	heroes[ME].effects.clear()
	heroes[ME].erase("cast")

func after(seconds: float, action: Callable) -> void:
	pending.append({"tick":int(net.clock)+roundi(seconds*100),"action":action})

# ---- mock server ---------------------------------------------------------
var events: Array = []

func cast(source: int, victim: int, key: String, slot: int, hits: Array, seconds := -1.0) -> float:
	var row: Dictionary = combat.skills.definitions[key]
	var time: float = seconds if seconds >= 0 else (row.get("cast_time_ms",0)+row.get("execution_time_ms",0))*.001
	var start := next_tick
	var end := start+roundi(time*100)
	heroes[source].target = victim
	heroes[source].cast = {"slot":slot,"key":key,"victim":victim,"start":start,"end":end}
	events.append(["cast",source,victim,key,end-start])
	pending.append({"tick":end,"action":func():
		if not heroes.has(source): return
		heroes[source].erase("cast")
		events.append(["resolve",source,victim,key,0])
		for amount in hits:
			damage(source,victim,amount)})
	return time

func damage(source: int, victim: int, amount: int) -> void:
	if victim < 0:
		_harm(-victim,amount)
		events.append(["duel_hit",source,-victim,"",amount])
	elif monsters.has(victim):
		monsters[victim].hp = maxi(0,monsters[victim].hp-amount)
		events.append(["hit",source,victim,"",amount])
		if monsters[victim].hp == 0:
			events.append(["death",source,victim,"",0])

func _harm(id: int, amount: int) -> void:
	heroes[id].hp = maxi(60,heroes[id].hp-amount)

## Same rules as damage_requested.rs: a timed block is consumed, shields drain.
func maul(mob: int, victim: int, amount: int, windup := .8, key := "") -> void:
	var start := next_tick
	var end := start+roundi(windup*100)
	monsters[mob].windup = {"start":start,"end":end,"victim":victim,"key":key,"reach":0.,"yaw":0.}
	events.append(["swing",mob,victim,"",end-start])
	pending.append({"tick":end,"action":func():
		if not monsters.has(mob): return
		monsters[mob].erase("windup")
		var state: Dictionary = heroes[victim]
		var left := amount
		if state.effects.has("timed_block"):
			state.effects.erase("timed_block")
			effect(victim,"counter_strike",3,1,1.)
			left = int(left*.3)
		for id in ["tower_bubble","patch_up_shield","guardian_shield","bulwark_shield"]:
			if state.effects.has(id):
				var took: int = mini(left,state.effects[id].count)
				left -= took
				state.effects[id].count -= took
				state.effects[id].absorbed += took
				if state.effects[id].count <= 0: state.effects.erase(id)
		_harm(victim,left)
		events.append(["monster_impact",mob,victim,"",end])
		events.append(["hurt",mob,victim,"",left])})

func effect(id: int, key: String, tier: int, count: int, seconds: float) -> void:
	heroes[id].effects[key] = {"count":count,"tier":tier,"source":id,"absorbed":0,"end":next_tick+roundi(seconds*100),"next":0}

func _frame() -> void:
	for i in range(pending.size()-1,-1,-1):
		if pending[i].tick <= next_tick:
			var row: Dictionary = pending[i]
			pending.remove_at(i)
			row.action.call()
	for id in heroes:
		for key in heroes[id].effects.keys():
			if heroes[id].effects[key].end <= next_tick: heroes[id].effects.erase(key)
	net.combat_frames.append({"tick":next_tick,"resources":[],"heroes":_text(heroes),"monsters":_text(monsters),
		"events":events.duplicate(true),"cooldowns":{},"gcd":0,"message":"","opponent":0,"invited":false,
		"duel":false,"duelReady":0,"opponentName":"","pvp":false,"inspected":0,"engagement":0,"foes":foes.duplicate(),"selection_ack":0})
	events.clear()
	next_tick += 5

static func _text(rows: Dictionary) -> Dictionary:
	var copy := {}
	for id in rows: copy[str(id)] = rows[id].duplicate(true)
	return copy

func _physics_process(delta: float) -> void:
	net.clock += delta*100
	while next_tick <= net.clock+5:
		_frame()
	for id in heroes:
		body(id).apply_server_position(body(id).global_position,delta)
	for id in net.monsters.actors.keys():
		var mob = net.monsters.actors[id]
		if not is_instance_valid(mob) or mob._dead:
			net.monsters.actors.erase(id)
			monsters.erase(id)
			continue
		mob.display_motion(mob.global_position,0,delta)
	if auto:
		auto_left -= delta
		if auto_left <= 0:
			auto_left = 1.1
			strike("basic")

func _place_camera() -> void:
	var pitch := deg_to_rad(60)
	camera.look_at_from_position(focus+Vector3.UP*.9+Vector3(0,sin(pitch),cos(pitch))*zoom,focus+Vector3.UP*.9)

## The game controller places the camera, then lets the impulse move it.
func impact_impulse(direction: Vector3, strength: float) -> void:
	if kick: kick.push(direction,strength)

var kick = null
func _process(delta: float) -> void:
	_place_camera()
	if ResourceLoader.exists("res://scripts/camera_kick.gd"):
		if not kick: kick = load("res://scripts/camera_kick.gd").new()
		camera.global_position += kick.advance(delta)

func mob() -> int:
	for id in monsters:
		if monsters[id].hp > 0: return id
	return spawn(MOBS[mob_kind],Vector3(0,0,-.75))

const BASIC := {"longsword":"auto_attack_longsword_t3","arming_sword":"guard_cut_t3","waraxe":"auto_attack_waraxe_t3","scythe":"reaping_edge_t3",
	"long_spear":"auto_attack_long_spear_t3","mace":"rattle_t3","curse_staff":"curse_t3","s_staff":"auto_attack_s_staff_t3","great_bow":"auto_attack_great_bow_t3","loop_staff":"kindle_t3"}
const SKILL := {"longsword":"execute_t3","arming_sword":"rend_t3","waraxe":"waraxe_blood_rush_t3","scythe":"harvest_t3",
	"long_spear":"lunge_t3","mace":"bonk_t3","curse_staff":"life_fracture_t3","loop_staff":"firebolt_t3","s_staff":"dstaff_entangling_roots_t3","great_bow":"gbow_confident_shot_t3"}

func arms(id: int, weapon: String) -> void:
	if body(id).equipment.main_hand[0] != weapon: body(id).equip_item("main_hand",weapon,3)

func strike(kind: String, weapon := "", source := ME, victim := 0) -> float:
	if weapon: arms(source,weapon)
	weapon = body(source).equipment.main_hand[0]
	if not victim: victim = mob()
	return cast(source,victim,BASIC[weapon] if kind=="basic" else SKILL[weapon],0 if kind=="basic" else 1,
		[{"basic":24,"skill":138,"crush":330}[kind]+randi()%7])

func guard(kind: String) -> void:
	player.equip_item("main_hand","arming_sword",3)
	player.equip_item("off_hand","round_shield",3)
	match kind:
		"parry":
			cast(ME,0,"round_bash_t3",2,[],.2)
			after(.2,effect.bind(ME,"timed_block",3,1,1.2))
		"barrier":
			cast(ME,0,"plate_chestplate_guardian_t3",4,[],0.)
			after(.0,effect.bind(ME,"guardian_shield",3,120,6.))
		"bulwark":
			cast(ME,0,"pleggings_brace_t3",5,[],0.)
			after(.0,effect.bind(ME,"bulwark_shield",3,40,6.))

## One number of every strength, side by side.
func parade() -> void:
	var rows := [["tick",6],["basic",14],["basic",48],["skill",120],["skill",260],["crit",480],["crit",1150]]
	for i in rows.size():
		combat.hud.number(player.global_position+Vector3((i-3)*1.35,2.,-.5),rows[i][1],false,{"kind":rows[i][0]})
	combat.hud.number(player.global_position+Vector3(0,1.,1.8),64,true,{"kind":"basic"})

func crowd(count: int) -> void:
	clear()
	for i in count:
		var angle := TAU*i/count
		var at := Vector3(cos(angle),0,sin(angle))*(4.+2.4*(i%3))
		var id := 100+i
		_hero(id,at,ARMS[i%ARMS.size()])
		var foe := spawn(MOBS[i%4],at*1.32)
		monsters[foe].hp = 100000
		body(id).face_point(at*1.32)
	auto_left = 0

## Monsters packed around the hero, all of them fighting back.
func swarm() -> void:
	clear()
	auto = false
	zoom = 22.
	focus = Vector3.ZERO
	var kinds := ["wolf","road_breaker","cloudhart","golem1"]
	for i in 14:
		var ring := 1.7 if i<5 else 3.5
		var angle := TAU*(i/5. if i<5 else (i-5)/9.)+.35
		foes.append(spawn(kinds[i%4],Vector3(cos(angle),0,sin(angle))*ring+Vector3(0,0,1)))
	heroes[ME].target = foes[0]

func next_target() -> void:
	heroes[ME].target = foes[(foes.find(heroes[ME].target)+1)%foes.size()]

func crowd_round() -> void:
	for id in heroes.keys():
		if id == ME: continue
		var foe: int = monsters.keys()[(id-100)%monsters.size()]
		after(randf()*.6,strike.bind("skill" if randf()<.3 else "basic","",id,foe))
		after(randf()*.6,func(): damage(id,foe,6))
		after(randf()*.5,maul.bind(foe,id,24,.6))

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP: zoom = maxf(6.,zoom*.9)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN: zoom = minf(28.,zoom*1.1)
	if not event is InputEventKey or not event.pressed or event.echo: return
	match event.keycode:
		KEY_1: strike("basic")
		KEY_2: strike("skill")
		KEY_3: strike("skill","loop_staff")
		KEY_4: strike("skill","great_bow")
		KEY_5: strike("crush")
		KEY_Q:
			guard("parry")
			maul(mob(),ME,60,.9)
		KEY_W:
			guard("barrier")
			for i in 3: after(.2+i*.8,maul.bind(mob(),ME,60,.6))
		KEY_E:
			cast(ME,0,"leggings_kick_t3",5,[],.2)
			after(.2,effect.bind(ME,"patch_up_shield",3,60,5.))
		KEY_R: maul(mob(),ME,75)
		KEY_F:
			crowd(16)
			zoom = 22
			for i in 12: after(i*1.2+.2,crowd_round)
		KEY_SPACE: auto = not auto
		KEY_T: Engine.time_scale = .15 if Engine.time_scale > .5 else 1.
		KEY_G:
			arm = (arm+1)%ARMS.size()
			arms(ME,ARMS[arm])
		KEY_S: swarm()
		KEY_TAB when not foes.is_empty(): next_target()
		KEY_TAB:
			mob_kind = (mob_kind+1)%MOBS.size()
			clear()
			var tall: float = _roster().get(MOBS[mob_kind],{}).get("radius",.4)
			spawn(MOBS[mob_kind],Vector3(0,0,-.35-tall))
		KEY_N: parade()
		KEY_P:
			clear()
			_hero(2,Vector3(0,0,-.6),"scythe")
			for i in 5:
				after(.3+i*1.1,strike.bind("skill" if i%2 else "basic","",ME,-2))
				after(.8+i*1.1,strike.bind("basic","",2,-ME))

# ---- review images -------------------------------------------------------
## name: [monster, weapon, setup, seconds to the hit, offsets in frames]
func _shots(folder: String) -> void:
	DirAccess.make_dir_recursive_absolute(folder)
	var only: PackedStringArray = []
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--only="): only = arg.trim_prefix("--only=").split(",")
	seed(5)
	zoom = 9.5
	focus = Vector3(0,0,.1)
	for i in 30: await get_tree().process_frame
	var hit := [-9,-5,-2,0,1,2,4,7,12,22]
	var charge := [-52,-40,-28,-16,-8,-3,0,2,5,12]
	var shots := {
		"basic":["wolf","longsword",func(): return strike("basic"),hit],
		"basic_side":["road_breaker","arming_sword",func(): return strike("basic"),hit],
		"heavy":["golem1","longsword",func(): return strike("skill"),hit],
		"axe":["road_breaker","waraxe",func(): return strike("basic"),hit],
		"scythe":["road_breaker","scythe",func(): return strike("skill"),charge],
		"spear":["wolf","long_spear",func(): return strike("skill"),hit],
		"mace":["cloudhart","mace",func(): return strike("skill"),hit],
		"fire":["road_breaker","loop_staff",func(): return strike("skill"),charge],
		"curse":["wolf","curse_staff",func(): return strike("skill"),charge],
		"bow":["road_breaker","great_bow",func(): return strike("skill"),charge],
		"boss":["ossivar","longsword",func(): return strike("skill"),hit],
		"parry":["road_breaker","arming_sword",func():
			guard("parry")
			maul(mob(),ME,60,.9)
			return .9,charge],
		"barrier":["road_breaker","arming_sword",func():
			guard("barrier")
			maul(mob(),ME,60,.9)
			return .9,charge],
		"breaks":["road_breaker","arming_sword",func():
			guard("bulwark")
			maul(mob(),ME,60,.9)
			return .9,charge],
		"hurt":["road_breaker","longsword",func():
			maul(mob(),ME,130,.8)
			return .8,hit],
		"duel":["","longsword",func(): return strike("skill","",ME,-2),hit],
		"numbers":["golem1","longsword",func():
			strike("basic")
			after(.45,func(): damage(ME,mob(),7))
			after(.6,func(): strike("skill"))
			after(1.3,func(): strike("crush"))
			return 1.05,[-20,-6,2,8,16,28,44,58,66,80]],
		"parade":["golem1","longsword",func():
			parade()
			return 0.,[-4,-2,0,2,4,7,11,16,24,40]],
	}
	for title: String in shots:
		if not only.is_empty() and title not in only: continue
		var row: Array = shots[title]
		clear()
		if player.equipment.has("off_hand"): player.equip_item("off_hand","",1)
		arms(ME,row[1])
		for i in 3: await get_tree().process_frame
		zoom = 13. if row[0]=="ossivar" else 9.5
		var reach: float = _roster().get(row[0],{}).get("radius",.4)
		player.position.z = .9
		if row[0]: spawn(row[0],Vector3(0,0,-.35-reach))
		else: _hero(2,Vector3(0,0,-.6),"scythe")
		player.face_point(Vector3(0,0,-1))
		for i in 45: await get_tree().process_frame
		var contact := Engine.get_process_frames()
		# The mock commits on its next 50 ms frame, and playback trails by up to one.
		var lead := (next_tick-net.clock)*.01
		contact += roundi((float(row[2].call())+lead)*60)
		for offset: int in row[3]:
			while Engine.get_process_frames() < contact+offset: await get_tree().process_frame
			await RenderingServer.frame_post_draw
			var shot := get_viewport().get_texture().get_image()
			shot.save_png(folder.path_join("%s_%02d.png"%[title,row[3].find(offset)]))
		for i in 40: await get_tree().process_frame
	if only.is_empty() or "crowd" in only:
		zoom = 17.
		crowd(16)
		player.position = Vector3(0,0,1)
		for i in 40: await get_tree().process_frame
		for i in 4: after(i*1.2,crowd_round)
		for i in 10:
			for j in 17: await get_tree().process_frame
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png(folder.path_join("crowd_%02d.png"%i))
	if only.is_empty() or "swarm" in only:
		swarm()
		for i in 40: await get_tree().process_frame
		for pick in [1,3,7,10]:
			heroes[ME].target = foes[pick]
			if pick==7: monsters[foes[pick]].effects = {"chilled":{"count":1,"tier":1,"source":ME,"absorbed":0,"end":next_tick+900,"next":0}}
			for step in 2:
				for i in (9 if step==0 else 50): await get_tree().process_frame
				await RenderingServer.frame_post_draw
				get_viewport().get_texture().get_image().save_png(folder.path_join("swarm_%02d_%d.png"%[pick,step]))
	print("SHOTS_DONE")
	get_tree().quit()

func _bench() -> void:
	var count := 24
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--crowd="): count = int(arg.trim_prefix("--crowd="))
		if arg.begins_with("--quality="): Controls.quality = int(arg.trim_prefix("--quality="))
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	zoom = 22
	crowd(count)
	for i in 60: await get_tree().process_frame
	var fight := not OS.get_cmdline_user_args().has("--idle")
	var viewport := get_viewport().get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(viewport,true)
	var cpu: Array[float] = []
	var began := Time.get_ticks_msec()
	var last := Time.get_ticks_usec()
	var next := 0.
	var draws := 0.
	var gpu := 0.
	# --ab hides flashes, sparks and every trail in alternate rounds of one run.
	# Separate runs drift by several milliseconds on a shared GPU.
	var ab := OS.get_cmdline_user_args().has("--ab")
	var on := true
	var sides := {true:[],false:[]}
	while Time.get_ticks_msec()-began < (24000 if ab else 7000):
		if fight and net.clock > next:
			next = net.clock+130
			crowd_round()
			if ab:
				on = not on
				Controls.options.hit_flash = on
				combat.feel.fx.visible = on
				for id in heroes: body(id)._trail._mi.layers = 1 if on else 0
		await get_tree().process_frame
		if ab: sides[on].append(RenderingServer.viewport_get_measured_render_time_gpu(viewport))
		var now := Time.get_ticks_usec()
		cpu.append((now-last)*.001)
		last = now
		draws += Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)
		gpu += RenderingServer.viewport_get_measured_render_time_gpu(viewport)
	if ab:
		var middle := {}
		for side in sides:
			sides[side].sort()
			middle[side] = sides[side][sides[side].size()/2]
		print("BENCH_AB heroes=%d gpu_ms median with=%.2f without=%.2f frames=%d/%d"%[count,middle[true],middle[false],sides[true].size(),sides[false].size()])
	var total := 0.
	for t in cpu: total += t
	var frames := cpu.size()
	cpu.sort()
	print("BENCH heroes=%d fight=%s frames=%d mean_ms=%.2f p50=%.2f p95=%.2f p99=%.2f draws=%.0f gpu_ms=%.2f nodes=%d"%[count,fight,frames,total/frames,cpu[frames/2],cpu[int(frames*.95)],cpu[int(frames*.99)],draws/frames,gpu/frames,get_tree().get_node_count()])
	get_tree().quit()
