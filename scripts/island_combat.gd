extends Node3D
## Single-player island encounter. World nodes and timers belong to this region.
const Hud := preload("res://scripts/combat_hud.gd")
const LEASH := 30.0
var player: CharacterBody3D
var camera: Camera3D
var nav: Node3D
var hud: Control
var target: PopulationActor
var health := 500
var maximum := 500
var skills: RefCounted
var defense := 10
var reach := 1.65
var drops: Array[Node3D] = []
var catalog: Dictionary
var _pending := false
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
	var instructions := get_parent().map.find_child("HudLayer", true, false) as CanvasLayer
	if instructions != null:
		instructions.hide()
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


func enemy_at(point: Vector2) -> PopulationActor:
	var origin := camera.project_ray_origin(point)
	var ray := PhysicsRayQueryParameters3D.create(origin, origin + camera.project_ray_normal(point) * 800.0, 7)
	ray.exclude = [player.get_rid()]
	var hit := get_world_3d().direct_space_state.intersect_ray(ray)
	var actor := hit.get("collider") as PopulationActor
	if actor != null and actor.is_in_group("island_enemies") and actor.health > 0:
		return actor
	return null


func click(point: Vector2) -> bool:
	if health <= 0:
		return true
	var enemy := enemy_at(point)
	if enemy == null:
		return false
	select_enemy(enemy)
	return true


func select_nearest() -> void:
	var nearest: PopulationActor
	var best := 18.0
	for enemy: PopulationActor in get_tree().get_nodes_in_group("island_enemies"):
		var distance := player.global_position.distance_to(enemy.global_position)
		if enemy.health > 0 and distance < best and _clear_sight(player.global_position, enemy.global_position):
			nearest = enemy
			best = distance
	if nearest != null:
		select_enemy(nearest)
	else:
		hud.notify("No nearby enemy")


func select_enemy(enemy: PopulationActor) -> void:
	if enemy == target:
		return
	cancel()
	player.cancel_path()
	get_parent()._clear_route()
	target = enemy
	_retaliation = 0.85
	_route_delay = 0.0
	_approach_time = 0.0
	skills.buffs.erase("stealth")


func cancel() -> void:
	skills.interrupt()
	skills.debuffs.clear()
	if is_instance_valid(target):
		target.max_health = target.base_health
		if target.strike:
			target.strike.stop_cast()
		if target.frost:
			target.frost.stop_cast()
		target.disengage()
		player.cancel_path()
	target = null
	_pending = false
	_windup = 0.0


func _clear_sight(a: Vector3, b: Vector3) -> bool:
	var ray := PhysicsRayQueryParameters3D.create(a + Vector3.UP, b + Vector3.UP, 3)
	return get_world_3d().direct_space_state.intersect_ray(ray).is_empty()


func _physics_process(delta: float) -> void:
	if player.inspection_freeze:
		return
	var moving := not get_tree().has_group("rpg_modal") and (Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_D))
	if moving and (target != null or not skills.casting.is_empty()):
		cancel()
	skills.update(delta)
	if health <= 0:
		_revive -= delta
		if _revive <= 0.0:
			health = maximum
			player.revive_at(_spawn)
			hud.notify("Returned to the landing")
		return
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
	if here.distance_to(target._home) > LEASH or there.distance_to(target._home) > LEASH:
		cancel()
		hud.notify("Out of range")
		return
	var gap := here.distance_to(there) - target.body_radius
	var visible_enemy := gap <= maxf(reach, target.attack_reach) and _clear_sight(here, there)
	var clear := gap <= reach and visible_enemy
	if target.engaged or clear:
		_enemy_turn(delta, gap, visible_enemy)
		if health <= 0:
			return
	if not skills.casting.is_empty():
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
	if player._attacking or player._settle_timer > 0.0:
		return
	if clear:
		_approach_time = 0.0
		player.face_point(there)
		player.play_attack(skills.actions[0].left(-3))
		player._ap.speed_scale *= skills.attack_speed()
		_pending = true
	else:
		_approach(delta, here, there)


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
	var pace: float = 1.0 - 0.2 * skills.stacks("impale_slow") - 0.1 * skills.stacks("chilled")
	target.pursue(player.global_position, close or _windup > 0.0 or skills.stacks("nature_root") > 0, pace)
	_retaliation -= delta
	if _windup > 0.0:
		_windup -= delta
		if _windup <= 0.0 and target.frost:
			target.frost.release(100)
		if _windup <= 0.0 and target.strike:
			if close:
				target.strike.release(target.strike.impact,player)
			else:
				target.strike.stop_cast()
		if _windup <= 0.0 and close:
			var loss: int = skills.incoming(target.attack_damage)
			health = maxi(0, health - loss)
			hud.number(player.global_position + Vector3.UP * 2.0, loss, true)
			if health == 0:
				cancel()
				player.fall_in_battle()
				_revive = 3.0
				hud.notify("Defeated  ·  Returning to the landing", 3.0)
	elif close and _retaliation <= 0.0:
		if target.frost:
			target.frost.begin_local()
		elif target.strike:
			target.strike.begin_local(player)
		else:
			target.combat_pose("attack", target.attack_duration)
		_windup = target.impact_delay
		_retaliation = 3.05 if target.eclipsed() else target.attack_interval


func _hit(damage: int, hit_index := 0) -> void:
	var was_eclipsed := target.eclipsed()
	target.health = maxi(0, target.health - damage)
	if target.eclipsed() and not was_eclipsed:
		hud.notify("Total eclipse  ·  The Seraph casts more frequently", 2.4)
	hud.number(target.global_position + Vector3.UP * target.model_height + camera.global_basis.x * hit_index * 0.8, damage, false)
	if target.health > 0:
		if _windup <= 0.0:
			target.combat_pose("hit", 0.5 if target.species == "eclipse_seraph" else 0.22)
		return
	var enemy := target
	cancel()
	enemy.kill()
	_drop(enemy)
	hud.notify("%s defeated  ·  L to collect nearby loot" % enemy.display_name)


func _drop(enemy: PopulationActor) -> void:
	RegionState.inventory.enemy_defeated(enemy)


func collect() -> void:
	if health > 0:
		RegionState.inventory.collect()
