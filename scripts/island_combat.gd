extends Node3D
## Single-player island encounter. World nodes and timers belong to this region.
const Hud := preload("res://scripts/combat_hud.gd")
const Feel := preload("res://scripts/combat_feel.gd")
## Every visual reaction to a hit. Created on first use, also without a scene.
var feel: Feel:
	get:
		if not feel:
			feel = Feel.new()
			feel.combat = self
			add_child(feel)
		return feel
const LEASH := 30.0
const BOSSES := ["orivane","prismarch","azure_dragon","eclipse_seraph","rimefang","vesperion","ossivar","kharoz","veyl","vorrakh"]
const BOSS_LEASH := 36.0
var player: CharacterBody3D
var camera: Camera3D
var nav: Node3D
var hud: Control
var target: PopulationActor
var _ambushed := false
var _scan_delay := 0.0
var health := 500
var maximum := 500
var skills: RefCounted
var defense := 10
var reach := 1.65
var drops: Array[Node3D] = []
var catalog: Dictionary
var gathering := preload("res://scripts/gathering.gd").new()
var _pending := false
var _basic_requested := false
var pending_skill := 0
var manual := false
var _retaliation := 0.0
var _windup := 0.0
var _route_delay := 0.0
var _approach_time := 0.0
var _last_position := Vector3.ZERO
var _revive := 0.0
var _rest := 0.0
var _spawn: Vector3


func _ready() -> void:
	player = get_parent().player
	camera = get_parent().camera
	nav = get_parent().nav
	_spawn = get_parent().map.spawn_point()
	catalog = JSON.parse_string(FileAccess.get_file_as_string("res://data/equipment.json"))
	skills = preload("res://scripts/gear_skills.gd").new(self)
	player.equipment_changed.connect(_refresh_stats)
	var layer := CanvasLayer.new()
	layer.layer = 20
	add_child(layer)
	hud = Hud.new()
	hud.combat = self
	drops = get_parent().loot_view.drops
	RegionState.inventory.feedback.connect(hud.notify)
	layer.add_child(hud)
	add_child(gathering)
	feel.show()
	_refresh_stats()


func _refresh_stats() -> void:
	_pending = false
	var stats := preload("res://scripts/item_catalog.gd").stats(player.equipment,catalog)
	var clip: String = player.get_loadout_info().clip
	skills.refresh(stats)
	defense = stats.defense
	maximum = stats.max_hp
	health = mini(health, maximum)
	reach = 1.65
	if clip in ["BowShot", "Cast"]:
		reach = 10.0
	elif clip == "Thrust":
		reach = 2.45


var selected: Node3D
var pvp := false
var _cycle_first := 0
var _cycle_last := 0
var _cycle_rank := -1

func effects_for(actor: Node) -> Dictionary:
	if actor == player:
		return skills.buffs
	return skills.debuffs if actor != null and actor == target else {}

func selection() -> Node3D:
	if not is_instance_valid(selected) or not selected.is_visible_in_tree() or health <= 0:
		selected = null
	elif (selected is PopulationActor and not selected.targetable()) or selected.get_meta("inspect_hp",1) <= 0 or player.global_position.distance_to(selected.global_position) > 30:
		selected = null
	return selected

func inspect_node(actor: Node3D, title: String, id := 0) -> bool:
	if actor is PopulationActor and not actor.targetable():
		return true
	if actor.global_position.distance_to(player.global_position) > 30:
		hud.notify("Too far away")
		return true
	if selection() == actor:
		return false
	if player.network:
		player.network.inspect_target(id)
		target = null
	elif target != null:
		cancel()
	actor.set_meta("inspect_name",title)
	selected = actor
	_cycle_rank = -1
	return true

func activate_selection() -> bool:
	var actor := selection()
	if actor is PopulationActor:
		select_enemy(actor)
	elif actor and actor.has_meta("peer_id"):
		player.network.combat_intent(0,-int(actor.get_meta("peer_id")))
	else:
		return false
	return true

## The player whose body is right under the pointer, in front of everything else.
func player_at(point: Vector2) -> Node3D:
	var actor := _body_at(point)
	return actor if actor and actor.has_meta("peer_id") and actor.is_visible_in_tree() and not actor.defeated else null

func _body_at(point: Vector2) -> Node3D:
	var origin := camera.project_ray_origin(point)
	var ray := PhysicsRayQueryParameters3D.create(origin, origin + camera.project_ray_normal(point) * 800.0, 7 | (1 << 19))
	ray.exclude = [player.get_rid()]
	return get_parent().pick_world(ray).get("collider") as Node3D

func enemy_at(point: Vector2) -> Node3D:
	var actor := _body_at(point)
	if actor and actor.has_meta("drop_id"):
		return actor
	if actor and actor.has_meta("peer_id") and actor.is_visible_in_tree() and not actor.defeated:
		return actor
	if actor is PopulationActor and actor.is_in_group("island_enemies") and actor.targetable():
		return actor
	# Forgive near misses around the projected body. Exact hits always win.
	var candidates := get_tree().get_nodes_in_group("island_enemies")
	if player.network:
		candidates.append_array(player.network.peers.values())
	var best := INF
	var choice: Node3D
	for other in candidates:
		if not _on_screen(other) or (not other is PopulationActor and other.defeated):
			continue
		var feet: Vector3 = other.global_position
		var top: Vector3 = feet + Vector3.UP * (other.model_height if other is PopulationActor else 1.65)
		var nearest := Geometry2D.get_closest_point_to_segment(point,camera.unproject_position(feet),camera.unproject_position(top))
		var radius := camera.unproject_position(feet).distance_to(camera.unproject_position(feet+camera.global_basis.x*(other.body_radius if other is PopulationActor else .4)))
		var distance := point.distance_to(nearest)
		if distance < best and distance < clampf(radius+12,20,65):
			best = distance
			choice = other
	return choice


var pending_drop: Node3D
var pickup_grace := 0.0

func _process(delta: float) -> void:
	if not is_instance_valid(pending_drop):
		return
	if selection()!=pending_drop or player.defeated or not player.keyboard_heading().is_zero_approx():
		pending_drop = null
		return
	var id: int = pending_drop.get_meta("drop_id")
	if id in RegionState.inventory.nearby:
		pending_drop = null
		player.cancel_path()
		get_parent()._clear_route()
		RegionState.inventory.pickup(id)
	elif player.is_path_active():
		pickup_grace = .5
	else:
		pickup_grace -= delta
		if pickup_grace<=0:
			pending_drop = null

func click(point: Vector2, left_click := true) -> bool:
	if health <= 0:
		return true
	pending_drop = null
	if gathering.click(point, left_click):
		return true
	gathering.stop_local()
	var enemy := enemy_at(point)
	if enemy == null:
		return false
	var redirect: bool = left_click and player.walking_route()
	if enemy.has_meta("drop_id"):
		if not inspect_node(enemy,enemy.get_node("Caption").text) or (redirect and selection()==enemy):
			var drop_id: int = enemy.get_meta("drop_id")
			if drop_id in RegionState.inventory.nearby:
				player.cancel_path()
				get_parent()._clear_route()
				RegionState.inventory.pickup(drop_id)
			elif player.move_to(enemy.global_position):
				pending_drop = enemy
				pickup_grace = .5
				get_parent().preview_interaction(enemy.global_position)
		return true
	var peer := enemy.has_meta("peer_id")
	var id := -int(enemy.get_meta("peer_id")) if peer else int(enemy.get_meta("server_id",0))
	var title: String = enemy.display_name if enemy is PopulationActor else enemy.get_meta("inspect_name","Player")
	var first := inspect_node(enemy,title,id)
	# There is nothing to inspect on a chest, so one click opens it.
	var chest: bool = enemy is PopulationActor and enemy.chest != null
	if selection()!=enemy or (first and not redirect and not chest):
		return true
	if redirect and peer and not enemy.get_meta("hostile",false):
		# Approach the clicked position without sending an attack against an ally.
		var goal := enemy.global_position.move_toward(player.global_position,1.4)
		if player.global_position.distance_to(enemy.global_position)<=1.6:
			player.cancel_path()
			get_parent()._clear_route()
		elif player.move_to(goal):
			get_parent().preview_interaction(goal)
	elif activate_selection():
		get_parent().preview_interaction(enemy.global_position,enemy)
	return true


func _on_screen(actor: Node3D) -> bool:
	if not is_instance_valid(actor) or actor == player or actor.is_queued_for_deletion() or not actor.is_visible_in_tree():
		return false
	if actor.get_meta("inspect_hp",1)<=0 or (actor is PopulationActor and not actor.targetable()):
		return false
	if player.global_position.distance_squared_to(actor.global_position)>LEASH*LEASH:
		return false
	var center: Vector3 = actor.global_position + Vector3.UP * (actor.model_height*.5 if actor is PopulationActor else .9)
	return camera.is_position_in_frustum(center)

func _closer(a: Node3D,b: Node3D) -> bool:
	var origin := player.global_position
	var da := origin.distance_squared_to(a.global_position)
	var db := origin.distance_squared_to(b.global_position)
	return da<db if da!=db else a.get_instance_id()<b.get_instance_id()

func cycle_target() -> void:
	if health<=0: return
	var net: Node = player.network
	if net and (not net.self_id or net.retry_until or (net.arena and net.arena.watching)): return
	var enemies: Array[Node3D] = []
	var allies: Array[Node3D] = []
	for mob in get_tree().get_nodes_in_group("island_enemies"):
		if mob is PopulationActor and not mob.chest and _on_screen(mob): enemies.append(mob)
	if net:
		for peer in net.peers.values():
			if not _on_screen(peer) or peer.defeated or not peer.has_meta("inspect_hp"): continue
			if peer.get_meta("hostile",false): enemies.append(peer)
			else: allies.append(peer)
	var choices := allies if enemies.is_empty() else enemies
	if choices.is_empty():
		_cycle_rank = -1
		hud.notify("No targets in view")
		return
	choices.sort_custom(_closer)
	var current := selection()
	var rank := choices.find(current)
	var nearest := choices[0].get_instance_id()
	# Continue a stable cycle. A new nearest actor or a change to the selected
	# actor's rank starts a fresh pass, even when the previous target moved away.
	var index := 0
	if rank==0 or (rank>0 and rank==_cycle_rank and nearest==_cycle_first and current.get_instance_id()==_cycle_last):
		index = (rank+1)%choices.size()
	var actor := choices[index]
	var id := -int(actor.get_meta("peer_id")) if actor.has_meta("peer_id") else int(actor.get_meta("server_id",0))
	var title: String = actor.display_name if actor is PopulationActor else actor.get_meta("inspect_name","Player")
	inspect_node(actor,title,id)
	_cycle_first = nearest
	_cycle_last = actor.get_instance_id()
	_cycle_rank = index


func select_nearest() -> void:
	var nearest: PopulationActor
	var best := 18.0
	for enemy: PopulationActor in get_tree().get_nodes_in_group("island_enemies"):
		var distance := player.global_position.distance_to(enemy.global_position)
		if enemy.targetable() and not enemy.chest and distance < best and _clear_sight(player.global_position, enemy.global_position):
			nearest = enemy
			best = distance
	if nearest != null:
		inspect_node(nearest,nearest.display_name,nearest.get_meta("server_id",0))
	else:
		hud.notify("No nearby enemy")


func select_enemy(enemy: PopulationActor) -> void:
	if _pending or not skills.casting.is_empty():
		return
	if enemy != target:
		cancel()
		_retaliation = 0.85
	_ambushed = false
	manual = false
	pending_skill = 0
	_basic_requested = true
	selected = enemy
	player.cancel_path()
	get_parent()._clear_route()
	target = enemy
	_route_delay = 0.0
	_approach_time = 0.0
	skills.buffs.erase("stealth")


var _pack: Dictionary = {}

func move_requested() -> void:
	_basic_requested = false
	if _pending:
		_pending = false
		skills.fx.clear_arrow()
	manual = true
	pending_skill = 0
	gathering.stop_local()
	# Match the online rule. After commitment movement releases the pose
	# while the ability timer continues to its normal range check.
	if not skills.executing():
		skills.interrupt()
	player.stop_skill()


func cancel() -> void:
	_basic_requested = false
	selected = null
	manual = false
	pending_skill = 0
	gathering.stop_local()
	for mate in _pack:
		if is_instance_valid(mate):
			mate.strike.stop_cast()
			mate.disengage()
	_pack.clear()
	skills.interrupt()
	skills.debuffs.clear()
	if is_instance_valid(target):
		target.max_health = target.base_health
		if target.strike:
			target.strike.stop_cast()
		if target.frost:
			target.frost.stop_cast()
		target.disengage()
		if not _ambushed:
			player.cancel_path()
	target = null
	_ambushed = false
	_pending = false
	_windup = 0.0


func _clear_sight(a: Vector3, b: Vector3) -> bool:
	var ray := PhysicsRayQueryParameters3D.create(a + Vector3.UP, b + Vector3.UP, 3)
	return get_world_3d().direct_space_state.intersect_ray(ray).is_empty()


var sun_left := 0.
var sun_boss: PopulationActor
var prison_left := 0.0
var prison_boss: PopulationActor

func _physics_process(delta: float) -> void:
	if sun_left>0:
		sun_left-=delta
		if sun_left>0 and is_instance_valid(sun_boss) and sun_boss.species in ["kharoz","veyl","vorrakh"]:
			sun_boss.strike.sun_seal(true,false,sun_left/6.5)
		if sun_left<=0 and is_instance_valid(sun_boss):
			sun_boss.strike.sun_seal(false,true)
			sun_boss.strike.contract_holder(null)
			sun_boss.health=sun_boss.base_health
			hud.notify("Veyl collected the debt." if sun_boss.species=="veyl" else "The seal restored %s." % sun_boss.display_name,2.)
	if prison_left > 0:
		prison_left -= delta
		if prison_left <= 0:
			preload("res://scripts/bone_prison.gd").show_on(player,false)
			player.bone_bound = false
			if is_instance_valid(prison_boss):
				prison_boss.health = prison_boss.base_health
				prison_boss.max_health = prison_boss.base_health
			cancel()
		return
	if player.inspection_freeze:
		return
	var keys: Vector3 = player.keyboard_heading()
	var moving := not keys.is_zero_approx() and not keys.is_equal_approx(player._consumed_keys)
	if moving and (pending_skill or _pending or (not skills.casting.is_empty() and not manual) or (target and not manual)):
		move_requested()
	skills.update(delta)
	if health <= 0:
		_revive -= delta
		if _revive <= 0.0:
			health = maximum
			player.revive_at(_spawn)
			hud.notify("Returned to the landing")
		return
	if target == null and RegionState.current_id() in ["ruins2","sobioor"] and not skills.stacks("stealth"):
		_scan_delay -= delta
		if _scan_delay <= 0:
			_scan_delay = .25
			var nearest := 9.0
			for enemy: PopulationActor in get_tree().get_nodes_in_group("island_enemies"):
				var distance := player.global_position.distance_to(enemy.global_position)
				if enemy.targetable() and not enemy.chest and distance < nearest and _clear_sight(player.global_position,enemy.global_position):
					target = enemy
					nearest = distance
			if target:
				_ambushed = true
				_retaliation = .45
	if target == null:
		_rest += delta
		if _rest >= 1.0:
			skills.rest_tick()
			_rest = 0.0
		return
	if target.health <= 0:
		cancel()
		return
	var here := player.global_position
	var there := target.global_position
	if target.chest:
		_chest_turn(delta,here,there)
		return
	var limit := 28.0 if target.species.begins_with("road_") or target.species in ["gloomfang","giltwatch"] else LEASH*2
	if target.species in BOSSES:
		limit = BOSS_LEASH*2
	# Match the server's Bazaar safe area during local pursuit.
	var safe := RegionState.current_id()=="desert" and absf(here.x)<=52.25 and here.z>=-52.25 and here.z<=55.25
	if safe or here.distance_to(target._home) > limit or there.distance_to(target._home) > limit:
		cancel()
		hud.notify("Out of range")
		return
	var gap := here.distance_to(there) - target.body_radius
	var visible_enemy := gap <= maxf(reach, target.attack_reach) and _clear_sight(here, there)
	var clear := gap <= reach and visible_enemy
	if _ambushed or target.engaged or clear:
		if target.species == "gloomfang":
			_pack_turn(delta,here)
			if health <= 0:
				return
		_enemy_turn(delta, gap, visible_enemy)
		if health <= 0 or _ambushed:
			return
	if not skills.casting.is_empty():
		return
	if manual and (moving or player.is_path_active() or not clear):
		return
	if pending_skill:
		var row: Dictionary = skills.definitions[skills.actions[pending_skill]]
		if skills._in_range(row.trigger_range):
			skills.use(pending_skill)
		else:
			_approach(delta, here, there)
		return
	if _pending:
		if player._is_bow and player._attacking and player.attack_progress() < player.impact_phase():
			var flight: float = (player.attack_progress()-0.31)/(player.impact_phase()-0.31)
			skills.fx.shoot("basic",player.equipment.main_hand[1],target,flight)
		else:
			skills.fx.clear_arrow()
		if not player._attacking:
			_pending = false
		elif player.attack_progress() >= player.impact_phase():
			_pending = false
			if clear:
				skills.strike(skills.actions[0])
			if target == null:
				return
	if not _basic_requested or player._attacking or player._settle_timer > 0.0:
		return
	if skills.global_cd > 0.0:
		return
	if clear:
		_approach_time = 0.0
		player.face_point(there)
		_basic_requested = false
		skills.global_cd = .5
		player.play_attack(skills.actions[0].left(-3))
		player._ap.speed_scale *= skills.attack_speed()
		_pending = true
	else:
		_approach(delta, here, there)


func _chest_turn(delta: float, here: Vector3, there: Vector3) -> void:
	pending_skill = 0
	if not _basic_requested:
		return
	if here.distance_to(there) > target.chest.REACH+target.body_radius or not _clear_sight(here,there):
		_approach(delta,here,there)
		return
	var found := target
	player.cancel_path()
	player.face_point(there)
	cancel()
	found.kill()
	_drop(found)
	hud.notify("%s opened  ·  %s to collect nearby loot" % [found.display_name,Controls.tag(KEY_L)])


func _approach(delta: float, here: Vector3, there: Vector3) -> void:
	if here.distance_to(_last_position) > 0.65:
		_last_position = here
		_approach_time = 0.0
	_approach_time += delta
	_route_delay -= delta
	if _approach_time > 3.0:
		cancel()
		hud.notify("No clear approach")
		return
	if _route_delay > 0.0:
		return
	_route_delay = 0.8
	var route: PackedVector3Array = nav.path(here, there)
	if route.size() >= 2 and route[-1].distance_to(there) < 2.0:
		player.move_along(route)
	elif here.distance_to(there) < 4.0 and _clear_sight(here, there):
		player.move_along(PackedVector3Array([here, there]))
	else:
		cancel()
		hud.notify("No path to target")


func _receive_hit(damage: int, source: PopulationActor = null) -> void:
	skills.fx.threat = source.global_position if source else Vector3.INF
	var guard: Dictionary = {"timed":skills.buffs.has("timed_block"),"shield":_shielding()}
	var loss: int = skills.incoming(damage)
	var absorbed: bool = _shielding() < guard.shield
	if guard.timed or absorbed:
		feel.guarded(player,source,skills._block_tier,guard.timed,absorbed and _shielding() == 0)
	if loss > 0:
		GameAudio.impact(true)
		if source and source.species=="orivane" and source.strike.local_nova:
			source.strike.spell_fx.hit_at(player.global_position)
	if source and source.species=="veyl" and not source.strike.local_nova and sun_left<=0:
		source.health = mini(source.max_health,source.health+floori(mini(health,loss)*.5))
	health = maxi(0, health - loss)
	feel.landed(source,player,loss,"strike",true,0,guard.timed or absorbed)
	if health == 0:
		cancel()
		player.fall_in_battle()
		_revive = 3.0
		hud.notify("Defeated  ·  Returning to the landing", 3.0)


func _shielding() -> int:
	var total := 0
	for key in skills.SHIELDS:
		total += skills.stacks(key)
	return total


func _pack_turn(delta: float, here: Vector3) -> void:
	if _pack.is_empty() and not target.spawn_pool.is_empty():
		for mate: PopulationActor in get_tree().get_nodes_in_group("island_enemies"):
			if mate != target and mate.species == "gloomfang" and mate.spawn_pool == target.spawn_pool:
				_pack[mate] = Vector2(.7+.24*_pack.size(),0)
	for mate: PopulationActor in _pack:
		if mate.health <= 0 or here.distance_to(mate._home)>14 or mate.global_position.distance_to(mate._home)>14:
			if mate.engaged:
				mate.strike.stop_cast()
				mate.disengage()
			_pack[mate] = Vector2(.7,0)
			continue
		var timer: Vector2 = _pack[mate]
		var close := here.distance_to(mate.global_position)<=mate.attack_reach+mate.body_radius and _clear_sight(here,mate.global_position)
		mate.pursue(here,close or timer.y>0)
		timer.x -= delta
		if timer.y>0:
			timer.y -= delta
			if timer.y<=0:
				if close:
					mate.strike.release(mate.strike.impact,player)
					_receive_hit(mate.attack_damage)
					if health<=0:
						return
				else:
					mate.strike.stop_cast()
		elif close and timer.x<=0:
			mate.strike.begin_local(player)
			timer = Vector2(mate.attack_interval,mate.impact_delay)
		_pack[mate] = timer


func _enemy_turn(delta: float, gap: float, clear: bool) -> void:
	var close := gap <= target.attack_reach and clear
	if skills.stacks("bonk_stun") + skills.stacks("aspis_stun") > 0:
		_windup = 0.0
		if target.strike:
			target.strike.stop_cast()
		if target.frost:
			target.frost.stop_cast()
		target.pursue(player.global_position, true)
		return
	var pace: float = 1.0 - 0.2 * skills.stacks("impale_slow") - 0.1 * skills.stacks("chilled") - 0.18 * skills.stacks("trident_slow") - 0.06 * skills.stacks("spear_slow")
	target.pursue(player.global_position, close or _windup > 0.0 or skills.stacks("nature_root") > 0, pace)
	_retaliation -= delta
	if _windup > 0.0:
		_windup -= delta
		if _windup <= 0.0 and target.frost:
			close = clear and gap <= target.frost.radius-target.body_radius
			target.frost.release(target.frost.impact,target.frost.maw)
		if _windup <= 0.0 and target.strike:
			if target.strike.local_nova:
				close = clear and gap <= target.strike.nova_range-target.body_radius
			if close or target.species == "vesperion" or target.strike.local_nova:
				target.strike.release(target.strike.impact,player)
			else:
				target.strike.stop_cast()
		if _windup <= 0.0 and close:
			_receive_hit(target.attack_damage,target)
	elif close and _retaliation <= 0.0:
		if target.species == "vesperion":
			var furious := target.health*2 <= target.base_health
			target.impact_delay = 1.65 if furious else 2.15
			target.attack_interval = 3.65 if furious else 5.2
		if target.frost:
			target.frost.begin_local()
		elif target.strike:
			if target.species in ["kharoz","veyl","vorrakh"]:
				target.strike.local_nova = target.strike.role=="attack" and target.strike.start>=0
				target.impact_delay = 2. if target.strike.local_nova else 1.55
				target.attack_damage = 118 if target.strike.local_nova else 98
				if target.species=="vorrakh":
					target.attack_damage = 138 if target.strike.local_nova else 106
				if target.species=="veyl":
					target.attack_damage = 224 if target.strike.local_nova else 92
			if target.species in ["azure_dragon","eclipse_seraph"]:
				target.strike.local_nova = not target.strike.local_nova and target.strike.start >= 0
				target.impact_delay = 2.2 if target.strike.local_nova else 1.0
				target.attack_damage = 86 if target.strike.local_nova else 38
				if target.species=="eclipse_seraph":
					target.impact_delay = 2.4 if target.strike.local_nova else 1.59
					target.attack_damage = 126 if target.strike.local_nova else 74
			if target.species=="ossivar":
				target.strike.local_nova = not target.strike.local_nova and target.strike.start >= 0
				target.impact_delay = 2.3 if target.strike.local_nova else (1.25 if target.health*2<=target.base_health else 1.65)
				target.attack_interval = 2.9 if target.health*2<=target.base_health else 3.8
				target.attack_damage = 118 if target.strike.local_nova else 89
			if target.species=="orivane":
				target.strike.local_nova = not target.strike.local_nova and target.strike.start >= 0
				var enraged: bool = target.health*2<=target.base_health
				target.attack_interval = 2.95 if enraged else 3.4
				target.impact_delay = 2.2 if target.strike.local_nova else (.8 if enraged else 1.)
				target.attack_damage = 148 if target.strike.local_nova else 68
			if target.species=="prismarch":
				target.strike.local_nova = not target.strike.local_nova and target.strike.start >= 0
				target.impact_delay = 2.1 if target.strike.local_nova else 1.2
				target.attack_damage = 82 if target.strike.local_nova else 38
			target.strike.begin_local(player)
		else:
			target.combat_pose("attack", target.attack_duration)
		_windup = target.impact_delay
		_retaliation = 3.05 if target.eclipsed() else target.attack_interval


func _hit(damage: int, _index := 0, key := "attack") -> void:
	if prison_left > 0 or target.chest:
		return
	if target.species in ["kharoz","veyl","vorrakh"] and target.health-damage<=target.base_health*2./3:
		if sun_left<=0:
			target.health=floori(target.base_health*2./3)
			sun_boss=target
			sun_left=6.5
			target.strike.sun_seal(true)
			if target.species=="veyl": target.strike.contract_holder(player)
			hud.notify("Bring an ally online to break the contract" if target.species=="veyl" else "Sun Seal · Bring an ally online to break the seal",6.5)
		return
	if target.species == "ossivar" and target.health-damage <= target.base_health*2.0/3:
		prison_boss = target
		target.health = floori(target.base_health*2.0/3)
		prison_left = 7.0
		player.cancel_path()
		player.stop_skill()
		player.bone_bound = true
		preload("res://scripts/bone_prison.gd").show_on(player,true)
		hud.notify("Bone Prison  ·  Bring an ally online to break the seal",7.0)
		return
	var was_eclipsed := target.eclipsed()
	target.health = maxi(0, target.health - damage)
	if target.eclipsed() and not was_eclipsed:
		hud.notify("Total eclipse  ·  The Seraph casts more frequently", 2.4)
	feel.landed(player,target,damage,key,true)
	if target.health > 0:
		if damage > 0 and not target.flinch and _windup <= 0.0:
			target.combat_pose("hit",0.22)
		return
	var enemy := target
	cancel()
	enemy.kill()
	_drop(enemy)
	hud.notify("%s defeated  ·  %s to collect nearby loot" % [enemy.display_name,Controls.tag(KEY_L)])


func _drop(enemy: PopulationActor) -> void:
	RegionState.inventory.enemy_defeated(enemy)


func collect() -> void:
	if health > 0:
		RegionState.inventory.collect()
