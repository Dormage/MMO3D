class_name PopulationActor
extends CharacterBody3D
## One ambient actor (monster or townsperson) that walks a small home radius.
##
## The GLB is loaded through glb_util so it also works headless, before Godot
## has written import sidecars. Movement is steering + gravity, no navmesh:
## a target is probed onto the ground collision inside the home radius, the
## actor walks there, idles/emotes, and repeats.

const DEEP_FAUNA := ["cinderclasp","gloamstalker","veilbloom","orivane"]
const GRAVITY := 24.0
const ARRIVE_DISTANCE := 0.35
const TURN_RATE := 5.5
const PROBE_HEIGHT := 40.0
const PROBE_DEPTH := 24.0

@export var model_path: String = ""
@export var display_name: String = ""
@export var move_speed: float = 1.0
@export var wander_radius: float = 4.0
@export var idle_min: float = 1.6
@export var idle_max: float = 4.5
@export var model_height: float = 1.8
@export var body_radius: float = 0.4
@export var model_scale: float = 1.0
## Vertical shift so the model's feet sit on the actor origin.
@export var foot_offset: float = 0.0
@export var yaw_offset: float = 0.0
@export var ground_mask: int = 1
## Probability that an idle pause plays a one-shot emote instead of idling.
@export var emote_chance: float = 0.0
## Role used for the emote: "attack" for monsters, "wave" for townsfolk.
@export var emote_role: String = "attack"
## Filled by the spawner from the region map so actors do not walk into water.
@export var water_level: float = -1.0e9
@export var water_cells: PackedByteArray = PackedByteArray()

var _island := false
var _rest_position := Vector3.INF
var _obstacle_check := PhysicsShapeQueryParameters3D.new()
var _clear_center := Vector3.INF
const CLEARANCE := 0.18
var _model: Node3D
var _model_sleeping := false
var _player: AnimationPlayer
var _clips: Dictionary = {}
var _home := Vector3.ZERO
var _target := Vector3.ZERO
var _has_target := false
var _wait := 0.0
var _emote_time := 0.0
# Snapshots arrive every 100 ms. Keep the stride through a short buffer
# underrun without extrapolating the authoritative position.
const STRIDE_GRACE := 0.14
var _stride_left := 0.0
var _stuck := 0.0
var _dead := false
var _death_motion: Tween

func targetable() -> bool:
	return not _dead and health > 0 and not is_queued_for_deletion() and is_visible_in_tree()


var engaged := false
var species := ""
var attack_damage := 48
var attack_reach := 1.6
var attack_duration := 0.72
var impact_delay := 0.38
var attack_interval := 1.55
const Frost = preload("res://scripts/rimefang_frost.gd")
var frost: Frost
const Strike = preload("res://scripts/monster_strike.gd")
var strike: Strike
const DragonFX = preload("res://scripts/dragon_skill_fx.gd")
var dragon_fx: DragonFX
var dragon_element := ""
const BossMotion := preload("res://scripts/boss_motion.gd")
var boss_motion: BossMotion
const BossFlinch := preload("res://scripts/boss_flinch.gd")
var flinch: BossFlinch
const Chest := preload("res://scripts/treasure_chest.gd")
var chest: Chest
var spawn_pool: Array[Vector3] = []
var respawn_seconds := 15.0
var base_health := 60
var max_health := base_health
var health := 60
var _rng := RandomNumberGenerator.new()


func configure(entry: Dictionary) -> void:
	model_path = String(entry.get("glb", ""))
	base_health = int(entry.get("health", base_health))
	max_health = base_health
	health = base_health
	species = String(entry.key)
	dragon_element = String(entry.get("element","")) if species.begins_with("black_dragon") else ""
	respawn_seconds = float(entry.get("respawnSeconds",15))
	display_name = String(entry.get("name", species))
	model_height = float(entry.get("height", 1.8))
	body_radius = float(entry.get("radius", 0.4))
	model_scale = float(entry.get("scale", 1.0))
	foot_offset = float(entry.get("foot_offset", 0.0))
	move_speed = float(entry.get("speed", 1.0))
	wander_radius = float(entry.get("wander", 4.0))
	idle_min = float(entry.get("idle_min", 1.6))
	idle_max = float(entry.get("idle_max", 4.5))
	yaw_offset = float(entry.get("yaw_offset", 0.0))
	emote_chance = float(entry.get("emote_chance", entry.get("attack_chance", 0.0)))
	emote_role = "wave" if entry.has("emote_chance") else "attack"


func display_motion(point: Vector3, target_id: int, delta: float) -> void:
	if _dead:
		return
	set_meta("target_id",target_id)
	var direction := (point-global_position).slide(Vector3.UP)
	global_position = point
	if chest:
		return
	if dragon_fx and dragon_fx.is_busy():
		return
	if _emote_time > 0:
		_stride_left = 0.0
		_emote_time -= delta
		return
	if direction.length_squared() < 0.0000001:
		_stride_left = maxf(0.0,_stride_left-delta)
		if _stride_left <= 0.0:
			_play_idle()
		return
	_stride_left = STRIDE_GRACE
	rotation.y = lerp_angle(rotation.y, atan2(direction.x,direction.z)+yaw_offset, minf(1.0,TURN_RATE*delta))
	if _paced() and _player:
		_dragon_stride(direction.length()/maxf(delta,.001),delta)
	elif species in DEEP_FAUNA and _player:
		# Hysteresis prevents minor snapshot jitter alternating between takes.
		var threshold := 1.8 if _player.current_animation == _clips.run else 2.1
		_play(_clips.run if direction.length() > delta*threshold else _clips.walk)
	else:
		_play(String(_clips.get("walk","")))


func _ready() -> void:
	var diagnostic_args := OS.get_cmdline_user_args()
	if diagnostic_args.has("--nopop") and not (get_parent().has_meta("world_preview") and is_in_group("server_monsters")):
		# Also cover directly authored actors and actors added after the
		# controller's diagnostic pass; do not even load their visual assets.
		visible = false
		collision_layer = 0
		collision_mask = 0
		set_physics_process(false)
		process_mode = Node.PROCESS_MODE_DISABLED
		return
	_island = is_in_group("island_enemies")
	if not is_in_group("server_monsters"):
		add_to_group("distance_simulated")
	_rng.randomize()
	add_to_group("population")
	_home = global_position
	if diagnostic_args.has("--minphys"):
		# Keep the model and idle animation so this switch isolates physics.
		collision_layer = 0
		collision_mask = 0
		set_physics_process(false)
	else:
		_build_body()
	_load_model()
	_wait = _rng.randf_range(0.3, idle_max)
	_play_idle()


func _build_body() -> void:
	var shape := CollisionShape3D.new()
	var capsule := CapsuleShape3D.new()
	capsule.radius = maxf(body_radius, 0.18)
	capsule.height = maxf(model_height, capsule.radius * 2.0 + 0.1)
	shape.shape = capsule
	if _island:
		_obstacle_check.shape = capsule
		_obstacle_check.collision_mask = 2 | 4
		_obstacle_check.exclude = [get_rid()]
		_obstacle_check.margin = CLEARANCE
	shape.position.y = capsule.height * 0.5
	add_child(shape)
	collision_layer = 4
	collision_mask = ground_mask | 2 | (4 if _island else 0)
	floor_max_angle = deg_to_rad(55.0)
	floor_snap_length = 0.9


func _load_model() -> void:
	var node: Node
	if (species in Strike.WILDLIFE or species in DEEP_FAUNA) and not ResourceLoader.exists(model_path):
		node = preload("res://scripts/glb_util.gd").instantiate_raw(model_path)
	elif dragon_element.is_empty():
		node = preload("res://scripts/glb_util.gd").instantiate(model_path)
	else:
		var lair := get_tree().get_first_node_in_group("dragon_lair_scenery")
		node = lair.model(model_path) if lair else preload("res://scripts/glb_util.gd").instantiate_raw(model_path)
	if node == null:
		push_warning("PopulationActor: could not load %s" % model_path)
		return
	_model = node
	node.name = "Model"
	if not is_equal_approx(model_scale, 1.0):
		node.scale = Vector3.ONE * model_scale
	node.position.y = foot_offset
	add_child(node)
	match species:
		_ when species in Strike.WILDLIFE:
			var timing: Array = Strike.WILDLIFE[species]
			attack_reach = timing[0]
			attack_interval = timing[1]
			attack_damage = timing[2]
		"kharoz","veyl","vorrakh":
			attack_reach = 8.
			attack_interval = 3.6
			attack_damage = 92 if species=="veyl" else 98
			if species=="vorrakh":
				attack_damage = 106
		"ossivar":
			attack_reach = 8
			attack_interval = 3.8
			attack_damage = 99
		"giltwatch":
			attack_reach = 7
			attack_interval = 3.45
			attack_damage = 41
		"gloomfang":
			attack_reach = 3.45
			attack_interval = 2.45
			attack_damage = 25
		"road_breaker":
			attack_reach = 1.65
			attack_interval = 2.48
			attack_damage = 53
		"road_bowyer":
			attack_reach = 7
			attack_interval = 2.35
			attack_damage = 26
		"road_hexer":
			attack_reach = 7
			attack_interval = 2.9
			attack_damage = 38
		"road_knife":
			attack_reach = 1.33
			attack_interval = 1.57
			attack_damage = 24
		"road_warden":
			attack_reach = 1.58
			attack_interval = 2.07
			attack_damage = 36
		"mire_harrower":
			attack_reach = 1.25
			attack_interval = 2.1
		"bilewraith":
			attack_reach = 7.0
			attack_interval = 2.8
		"cinderclasp","gloamstalker":
			attack_reach = 2.0
		"knellwing","veilbloom":
			attack_reach = 7.0
			attack_interval = 3.1
			if species=="veilbloom":
				node.add_child(preload("res://scripts/veilbloom_aura.gd").new(self))
		"khepra":
			attack_reach = 6.0
			attack_interval = 2.85
			attack_damage = 34
		"siltmaw":
			attack_reach = 2.4
			attack_interval = 2.35
			attack_damage = 42
		"pyre_herald":
			attack_reach = 7.0
			attack_interval = 2.9
			attack_damage = 34
		"cinder_eye":
			attack_reach = 7.0
			attack_interval = 2.4
		"cloudhart":
			attack_reach = 1.8
			attack_interval = 1.8
			attack_damage = 26
		"vesper_owl":
			attack_reach = 2.15
			attack_interval = 1.9
			attack_damage = 23
		"spire_drake":
			attack_reach = 1.9
			attack_interval = 2.0
			attack_damage = 38
		"tideclaw":
			attack_reach = 1.8
			attack_interval = 2.05
			attack_damage = 33
		"aurora_ray":
			attack_reach = 7.
			attack_interval = 3.1
			attack_damage = 27
		"sun_scarab":
			attack_reach = 1.84
			attack_interval = 1.95
			attack_damage = 26
		"opal_cobra":
			attack_reach = 1.78
			attack_interval = 1.77
			attack_damage = 22
		"sirocco":
			attack_reach = 5.8
			attack_interval = 2.53
			attack_damage = 31
		"glass_stinger":
			attack_reach = 7.
			attack_interval = 3.1
			attack_damage = 33
		"maw_of_dust":
			attack_reach = 1.86
			attack_interval = 2.26
			attack_damage = 35
		"aetherling":
			attack_reach = 7.
			attack_interval = 3.1
		"slagback":
			attack_reach = 2.1
			attack_interval = 1.85
			attack_damage = 31
		"cindermaw":
			add_child(preload("res://scripts/cindermaw.gd").new())
			attack_reach = 2.0
			attack_interval = 2.25
			attack_damage = 39
		"golem1", "golem2", "golem3":
			attack_reach = 1.65
			attack_duration = 43.0/30
			impact_delay = .79
			attack_interval = 1.55
		"vesperion":
			attack_reach = 4.25
			attack_interval = 5.2
			attack_damage = 94
			add_child(preload("res://scripts/vesperion.gd").new())
		"rimefang":
			frost = Frost.new()
			add_child(frost)
			attack_reach = 1.8
			attack_duration = 1.8
			impact_delay = 1.0
			attack_interval = 3.2
		"orivane":
			attack_reach = 2.
			attack_interval = 3.4
			attack_damage = 68
		"prismarch":
			node.add_child(preload("res://scripts/prismarch.gd").new())
			attack_reach = 1.72
			attack_duration = 1.8
			impact_delay = 1.2
			attack_interval = 3.1
		"eclipse_seraph":
			var aura := preload("res://scripts/eclipse_seraph.gd").new()
			aura.actor = self
			node.add_child(aura)
			attack_reach = 2.17
			attack_duration = 68./30.
			impact_delay = 1.59
			attack_interval = 4.15
			attack_damage = 84
		"azure_dragon":
			node.add_child(preload("res://scripts/azure_dragon.gd").new())
			attack_reach = 3.0
			attack_duration = 1.8
			impact_delay = 1.0
			attack_interval = 3.2

	for n in node.find_children("*", "AnimationPlayer", true, false):
		_player = n as AnimationPlayer
		break
	if _player == null:
		push_warning("PopulationActor: no AnimationPlayer in %s" % model_path)
		return
	if Chest.tier_of(species):
		chest = Chest.new()
		add_child(chest)
		chest.setup(self,node,_player)
		# The stream carries no facing. Derive it from the spot, so every
		# client agrees, and keep the front towards the fixed camera.
		rotation.y = sin(_home.x*12.9+_home.z*7.7)*.45

	var names := _player.get_animation_list()
	_clips = {
		"walk": _pick(names, ["walk"]),
		"run": _pick(names, ["run"]),
		"idle": _pick(names, ["idle", "idle_neutral"]),
		"attack": _pick(names, ["attack", "attack1", "sword_slash", "punch", "shoot_small", "gun_shoot"]),
		"hit": _pick(names, ["hit", "hitreact", "hitrecieve", "hit_reaction"]),
		"die": _pick(names, ["die", "death", "dead"]),
		"wave": _pick(names, ["wave", "yes", "hello", "no"]),
	}
	if not dragon_element.is_empty():
		var adult := dragon_element=="Void"
		var prefix := "BD2_" if adult else "Baby%s_" % dragon_element
		_clips.idle = prefix+"Idle"
		_clips.walk = prefix+"Walk"
		preload("res://scripts/lair_hide.gd").dress(_model,dragon_element)
		dragon_fx = DragonFX.new()
		add_child(dragon_fx)
		dragon_fx.add_to_group("raid_dragon_fx")
		dragon_fx.setup(_model,_player,prefix,dragon_element,adult)
		var lair := get_tree().get_first_node_in_group("dragon_lair_scenery")
		dragon_fx.economy = lair != null and lair._quality_mode == 1
	# Character Soldier only ships a run take; use it as locomotion.
	if _clips["walk"] == "":
		_clips["walk"] = _clips["run"]
	if species=="prismarch":
		preload("res://scripts/prismarch_motion.gd").install(_player,node.find_children("*","Skeleton3D",true,false)[0])
		_clips.walk = "Prism/Walk"
		_clips.run = "Prism/Run"
		_clips.attack = "Prism/Cross"
		_clips.nova = "Prism/Slam"
	elif species in ["kharoz","veyl","vorrakh","azure_dragon","rimefang","eclipse_seraph","ossivar","orivane"]:
		_clips.nova = _pick(names,["nova"])
	if species=="orivane":
		_clips.reap = _pick(names,["reap"])
	if species=="cindermaw":
		_clips.spin = _pick(names,["spin"])
	elif species in ["golem1","golem2","golem3","vampire_countess"]:
		_clips.smash = _pick(names,["smash"])
	elif species in ["aurora_ray","glass_stinger","opal_cobra","aetherling"]:
		_clips.charge = _pick(names,["charge"])
	if Strike.PACE.has(species):
		_clips.charge = _pick(names,["charge"])
	if BossMotion.FINISH.has(species):
		boss_motion = BossMotion.new(species,node)
	var monster := _island or is_in_group("server_monsters") or species in Strike.MOVES or dragon_fx != null
	if monster and not chest:
		var rigs := node.find_children("*","Skeleton3D",true,false)
		if not rigs.is_empty():
			_install_flinch(rigs[0])

	if species=="veilbloom":
		var veil: Skeleton3D = node.find_children("*","Skeleton3D",true,false)[0]
		var drift := preload("res://scripts/veilbloom_drift.gd").new()
		veil.add_child(drift)
		drift.setup(self,veil)

	if Strike.MOVES.has(species):
		preload("res://scripts/creature_motion.gd").install(species,node,_player,_clips,Strike.MOVES[species][3])
	_loop(_clips["walk"])
	_loop(_clips["run"])
	_loop(_clips["idle"])
	if Strike.MOVES.has(species) and not _clips.attack.is_empty():
		strike = Strike.new()
		add_child(strike)


func _install_flinch(rig: Skeleton3D) -> void:
	flinch = BossFlinch.new()
	rig.add_child(flinch)
	flinch.setup(species)
	flinch.tall = model_height
	if species in Strike.WILDLIFE:
		flinch.fit_shove() # They have an authored hit clip. Only add the push.
		var meadow := preload("res://scripts/meadow_motion.gd").new()
		rig.add_child(meadow)
		meadow.setup(self)
	elif species=="ossivar":
		flinch.eyes = boss_motion.eyes
	elif species not in STRIDE_DRAGONS and species not in ["orivane","kharoz","veyl","vorrakh"]:
		flinch.fit_rig(rig,model_height,global_basis.orthonormalized()*Basis(Vector3.UP,-yaw_offset))


func _pick(names: PackedStringArray, wanted: Array) -> String:
	for want in wanted:
		for n in names:
			if n.to_lower() == String(want).to_lower():
				return n
	return ""


func _loop(clip: String) -> void:
	if clip.is_empty() or _player == null:
		return
	var anim := _player.get_animation(clip)
	if anim != null:
		anim.loop_mode = Animation.LOOP_LINEAR


# Match the distance baked into the planted-foot cycles: ground speed of the walk
# and run clips in m/s, and where the gait changes going up and coming down.
# The golems' speeds are set in tools/build_golems.py (march).
# Filter replication jitter and leave a band between gait transitions.
const STRIDE_DRAGONS := ["rimefang","azure_dragon"]
const DRAGON_STRIDE := [1.1,2.8,1.94,1.72]
const GOLEM_STRIDE := [1.3,2.08,1.75,1.55]
const PACED_STRIDE := {"rimefang":DRAGON_STRIDE,"azure_dragon":DRAGON_STRIDE,"prismarch":[1.44,4.1,2.7,2.4],
	"cinderclasp":[.99,2.6,1.7,1.5],"gloamstalker":[1.12,2.8,1.8,1.6],"orivane":[1.35,2.8,1.8,1.6],
	"golem1":GOLEM_STRIDE,"golem2":GOLEM_STRIDE,"golem3":GOLEM_STRIDE}
const Gait := preload("res://scripts/creature_gait.gd")
var _stride_speed := 0.0

func _paced() -> bool:
	return species in PACED_STRIDE or Gait.LEGS.has(species)

func _dragon_stride(speed: float, delta: float) -> void:
	var current := _player.current_animation
	if current != _clips.walk and current != _clips.run:
		_stride_speed = speed
	else:
		_stride_speed = lerpf(_stride_speed,speed,1.0-exp(-14.0*delta))
	var pace: Array = PACED_STRIDE.get(species,DRAGON_STRIDE) if not Gait.LEGS.has(species) else Gait.pace(species)
	var running: bool = _stride_speed > pace[3 if current == _clips.run else 2]
	var next: String = _clips.run if running else _clips.walk
	var turning: bool = current != next and current in [_clips.walk,_clips.run]
	var phase := _player.current_animation_position/_player.current_animation_length if turning else 0.
	_play(next,.16)
	if turning: # The same foot stays forward when the gait changes.
		_player.seek(phase*_player.current_animation_length)
	_player.speed_scale = clampf(_stride_speed/pace[1 if running else 0],.55 if pace == DRAGON_STRIDE else .3,1.68)


func _play(clip: String, blend: float = 0.12) -> void:
	if _player == null or clip.is_empty():
		return
	if _player.current_animation != clip or not _player.is_playing():
		if _paced():
			_player.speed_scale = 1.0
		_player.play(clip, blend)


func _play_idle() -> void:
	_play(String(_clips.get("idle", "")))


func _start_idle() -> void:
	_has_target = false
	_wait = _rng.randf_range(idle_min, idle_max)
	_emote_time = 0.0
	var emote := String(_clips.get("wave", "")) if emote_role == "wave" else String(_clips.get("attack", ""))
	if not emote.is_empty() and _rng.randf() < emote_chance:
		var a := _player.get_animation(emote)
		_emote_time = a.length if a != null else 1.0
		_play(emote, 0.10)
	else:
		_play_idle()


# Only suspend the model subtree. Gameplay, collision, death and respawn
# remain on the actor. Leave room for shadows, wings and fast camera pans.
func update_model_visibility(planes: Array[Plane]) -> void:
	if not _model:
		return
	var outside := false
	if not engaged and not _dead:
		var center := global_position + Vector3.UP*model_height*0.5
		var margin := maxf(5.0,model_height*2.5) + (0.0 if _model_sleeping else 2.0)
		for plane in planes:
			if plane.distance_to(center) > margin:
				outside = true
				break
	if outside == _model_sleeping:
		return
	_model_sleeping = outside
	_model.visible = not outside
	_model.process_mode = Node.PROCESS_MODE_DISABLED if outside else Node.PROCESS_MODE_INHERIT


# The island has static terrain on layer 1 and walls on layer 2. A resting
# capsule needs no repeated triangle sweep. Recheck after any displacement.
# Wanderers sample the ground every step and amortize the wall test within
# a previously checked margin. Combat and falling retain engine collision.
func _step_body(delta: float) -> void:
	if not _island:
		move_and_slide()
		return
	var here := global_position
	var motion := Vector3(velocity.x,0,velocity.z) * delta
	if motion.is_zero_approx() and here == _rest_position and velocity.y <= 0.0:
		velocity.y = 0.0
		return
	if engaged or here != _rest_position:
		move_and_slide()
		_rest_position = global_position if is_on_floor() else Vector3.INF
		_clear_center = Vector3.INF
		return
	var next := here + motion
	var space := get_world_3d().direct_space_state
	var ray := PhysicsRayQueryParameters3D.create(next+Vector3.UP*0.18,next-Vector3.UP*0.22,ground_mask)
	var floor_hit := space.intersect_ray(ray)
	velocity.y = 0.0
	if floor_hit.is_empty() or floor_hit.normal.y < 0.70 or _is_water(floor_hit.position):
		_start_idle()
		velocity = Vector3.ZERO
		return
	next.y = floor_hit.position.y + safe_margin
	if _clear_center.distance_squared_to(next) >= CLEARANCE*CLEARANCE:
		_obstacle_check.transform = Transform3D(Basis.IDENTITY,next+Vector3.UP*_obstacle_check.shape.height*0.5)
		if not space.intersect_shape(_obstacle_check,1).is_empty():
			_start_idle()
			velocity = Vector3.ZERO
			return
		_clear_center = next
	global_position = next
	_rest_position = global_position


func _physics_process(delta: float) -> void:
	if _dead or chest:
		return

	if _model_sleeping and not engaged and global_position == _rest_position:
		return

	if not is_on_floor():
		velocity.y -= GRAVITY * delta
	elif velocity.y < 0.0:
		velocity.y = -0.5

	if _emote_time > 0.0:
		_emote_time -= delta
		_slow_to_stop(delta)
		_step_body(delta)
		if _emote_time <= 0.0:
			_play_idle()
		return

	if engaged:
		_step_body(delta)
		return

	if _wait > 0.0:
		_wait -= delta
		_slow_to_stop(delta)
		if String(_clips.get("idle", "")) != "":
			_play_idle()
		_step_body(delta)
		return

	if not _has_target:
		if not _choose_target():
			_start_idle()
			_step_body(delta)
			return

	var to_target := _target - global_position
	to_target.y = 0.0
	var distance := to_target.length()
	if distance <= ARRIVE_DISTANCE:
		_slow_to_stop(delta)
		_start_idle()
		_step_body(delta)
		return

	var dir := to_target / distance
	velocity.x = dir.x * move_speed
	velocity.z = dir.z * move_speed
	rotation.y = lerp_angle(rotation.y, atan2(dir.x, dir.z) + yaw_offset,
			minf(1.0, TURN_RATE * delta))
	if species in Strike.WILDLIFE and _paced():
		_dragon_stride(move_speed,delta)
	else:
		_play(String(_clips.get("walk", "")))
	var before := global_position
	_step_body(delta)
	# If we are pressed into a wall, or slid almost nowhere, pick another spot.
	if global_position.distance_to(before) < move_speed * delta * 0.25:
		_stuck += delta
		if _stuck > 1.4:
			_stuck = 0.0
			_has_target = false
	else:
		_stuck = 0.0

	if global_position.y < _home.y - 12.0:
		global_position = _home + Vector3.UP * 0.1
		velocity = Vector3.ZERO


func _slow_to_stop(delta: float) -> void:
	velocity.x = move_toward(velocity.x, 0.0, delta * 7.0)
	velocity.z = move_toward(velocity.z, 0.0, delta * 7.0)


## Pick a random reachable spot inside the home radius.
func _choose_target() -> bool:
	var space := get_world_3d().direct_space_state
	for _attempt in 18:
		var angle := _rng.randf() * TAU
		var dist := lerpf(wander_radius * 0.35, wander_radius, sqrt(_rng.randf()))
		var x := _home.x + cos(angle) * dist
		var z := _home.z + sin(angle) * dist
		var from := Vector3(x, _home.y + PROBE_HEIGHT, z)
		var to := Vector3(x, _home.y - PROBE_DEPTH, z)
		var query := PhysicsRayQueryParameters3D.create(from, to, ground_mask)
		var hit := space.intersect_ray(query)
		if hit.is_empty():
			continue
		var normal: Vector3 = hit.get("normal", Vector3.UP)
		if normal.y < 0.70:
			continue
		var point: Vector3 = hit.get("position", Vector3.ZERO)
		if absf(point.y - _home.y) > 2.8:
			continue
		if _is_water(point):
			continue
		if _blocked_at(point, 0.45):
			continue
		_target = point
		_has_target = true
		return true
	_has_target = false
	return false


func _blocked_at(point: Vector3, radius: float) -> bool:
	var space := get_world_3d().direct_space_state
	var shape := SphereShape3D.new()
	shape.radius = radius
	var params := PhysicsShapeQueryParameters3D.new()
	params.shape = shape
	params.transform = Transform3D(Basis(), point + Vector3.UP * 0.55)
	params.collision_mask = 2
	return not space.intersect_shape(params, 1).is_empty()


func _is_water(point: Vector3) -> bool:
	if water_cells.size() != 163 * 163:
		return false
	if point.y > water_level + 0.10:
		return false
	var i := int(round(point.x + 81.5))
	var j := int(round(point.z + 81.5))
	if i < 0 or j < 0 or i >= 163 or j >= 163:
		return false
	for dz in [-1, 0, 1]:
		for dx in [-1, 0, 1]:
			var ii: int = i + dx
			var jj: int = j + dz
			if ii >= 0 and jj >= 0 and ii < 163 and jj < 163 \
					and water_cells[jj * 163 + ii] != 0:
				return true
	return false


## --- diagnostics ---------------------------------------------------------

func debug_clips() -> String:
	return "walk=%s idle=%s attack=%s die=%s" % [
		String(_clips.get("walk", "-")), String(_clips.get("idle", "-")),
		String(_clips.get("attack", "-")), String(_clips.get("die", "-"))]


func anim_check() -> String:
	if _player == null:
		return "no-animation-player"
	var parts: Array[String] = []
	for role in ["walk", "run", "idle", "attack", "hit", "die"]:
		var clip := String(_clips.get(role, ""))
		if clip.is_empty():
			parts.append("%s=MISSING" % role)
		elif _player.has_animation(clip):
			parts.append("%s=%s" % [role, clip])
		else:
			parts.append("%s=BROKEN(%s)" % [role, clip])
	return " ".join(parts)


func debug_state() -> String:
	var anim := "none"
	if _player != null:
		anim = _player.current_animation if _player.is_playing() else _player.current_animation + "(paused)"
	var offset := global_position - _home
	offset.y = 0.0
	return "%s pos=%s home_dist=%.2f anim=%s floor=%s" % [
		name, global_position.snapped(Vector3(0.1, 0.1, 0.1)), offset.length(), anim,
		is_on_floor()]


func combat_pose(role: String, duration: float, sampled := false) -> void:
	velocity.x = 0.0
	velocity.z = 0.0
	if dragon_fx:
		if role == "die":
			dragon_fx.begin_death()
			_death_motion = _model.create_tween()
			_death_motion.tween_method(dragon_fx.sample_death,0.,1.,dragon_fx.death_length())
		return
	_emote_time = duration
	var clip: String = _clips.get(role, "")
	if not clip.is_empty():
		# Strike and frost seek to the combat clock, including through recovery.
		if _paced():
			_player.speed_scale = 1.0
		_player.play(clip, 0.07, 0.0 if sampled else 1.0)
	else:
		_play_idle()


func pursue(point: Vector3, in_reach: bool, pace := 1.0) -> void:
	if _dead:
		return
	engaged = true
	var direction := (point - global_position).slide(Vector3.UP).normalized()
	rotation.y = atan2(direction.x, direction.z) + yaw_offset
	if _emote_time > 0.0:
		return
	if in_reach or _is_water(global_position + direction * 0.65):
		combat_pose("idle", 0.0)
		return
	velocity.x = direction.x * 2.8 * pace
	velocity.z = direction.z * 2.8 * pace
	if _paced():
		_dragon_stride(2.8*pace,get_physics_process_delta_time())
		return
	var running := species == "eclipse_seraph" or (species in DEEP_FAUNA and 2.8*pace > 2.1)
	_play(_clips.get("run" if running else "walk", ""))


func eclipsed() -> bool:
	return species == "eclipse_seraph" and health > 0 and health * 2 <= base_health


func disengage() -> void:
	engaged = false
	velocity = Vector3.ZERO
	_has_target = false
	if not _dead:
		_wait = 0.6
		_play_idle()


func kill(net: Node = null, tick := 0) -> void:
	if _dead:
		return
	_dead = true
	if flinch:
		flinch.reset()
	# Death can be the last streamed frame. Cancel before the corpse lingers.
	if strike and strike.visible:
		strike.stop_cast()
	health = 0
	engaged = false
	velocity = Vector3.ZERO
	collision_layer = 0
	if chest:
		_close_chest(net)
		return
	combat_pose("die", 0.0, net != null)
	var linger := 2.45 if species in ["eclipse_seraph","kharoz","veyl","vorrakh","vesperion"] else 1.35
	if (species in DEEP_FAUNA or Strike.PACE.has(species)) and _player and not _clips.die.is_empty():
		linger = maxf(linger,_player.get_animation(_clips.die).length + .15)
	if is_in_group("server_monsters"):
		linger = 2.5
	if dragon_fx:
		linger = dragon_fx.death_length()+.05
	if net:
		set_meta("death_tick",tick)
		# Advance the death pose on snapshot time, including catch-up after stalls.
		if _death_motion and _death_motion.is_valid():
			_death_motion.pause()
		var elapsed := 0.0
		while is_instance_valid(net) and is_inside_tree():
			var age := clampf((net.clock - tick) * .01, elapsed, linger)
			if age > elapsed:
				if _death_motion and _death_motion.is_valid():
					_death_motion.custom_step(age - elapsed)
				if _player and not _clips.get("die", "").is_empty() and not dragon_fx:
					_player.seek(minf(age, _player.current_animation_length), true)
				elapsed = age
			if elapsed >= linger:
				break
			await get_tree().physics_frame
		if _death_motion and _death_motion.is_valid():
			_death_motion.kill()
	else:
		await get_tree().create_timer(linger).timeout
	if is_in_group("server_monsters"):
		queue_free()
		return
	hide()
	await get_tree().create_timer(maxf(.01,respawn_seconds - linger)).timeout
	if dragon_fx:
		dragon_fx.reset_death()
	if spawn_pool.size()>1:
		var available := spawn_pool.duplicate()
		for other: PopulationActor in get_tree().get_nodes_in_group("island_enemies"):
			if other.species!=species:
				continue
			for i in range(available.size()-1,-1,-1):
				if available[i].distance_to(other._home)<.2 or (not other._dead and available[i].distance_to(other.global_position)<1):
					available.remove_at(i)
		if not available.is_empty():
			_home = available.pick_random()+Vector3.UP*.05
	global_position = _home
	health = max_health
	_dead = false
	collision_layer = 4
	disengage()
	show()


## The server opened this chest at `tick`. It stays open until it dies.
func show_open(net: Node, tick: int) -> void:
	if chest and not _dead and not chest.opening:
		chest.open(maxf(0.,(net.clock-tick)*.01))


# A chest dies when it despawns. Offline maps open it with the same call.
func _close_chest(net: Node) -> void:
	chest.open()
	if net:
		chest.leave()
	else:
		chest.leave(chest.REST-chest.FOLD)
	await chest.gone
	if is_in_group("server_monsters"):
		queue_free()
		return
	hide()
	await get_tree().create_timer(maxf(.1,respawn_seconds-chest.age)).timeout
	health = max_health
	_dead = false
	collision_layer = 4
	chest.reset()
	show()
