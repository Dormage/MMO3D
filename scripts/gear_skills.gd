extends RefCounted
## Local rules for the Floating Island encounter. Slots are zero-based here.
const SLOTS := ["main_hand", "main_hand", "off_hand", "helmet", "chest", "legs", "boots"]
const SHIELDS := ["tower_bubble", "patch_up_shield", "guardian_shield", "bulwark_shield"]
const STACKS := [0, 2, 3, 4, 5, 6, 8]

var battle: Node3D
var player: CharacterBody3D
var definitions: Dictionary
var actions: Array[String] = []
var cooldowns := {}
var global_cd := 0.0
var buffs := {}
var debuffs := {}
var casting := ""
var left := 0.0
var duration := 0.0
var stats: Dictionary
var accessories := preload("res://scripts/accessory_passives.gd").new()
var _block_tier := 1
var _source_tier := 1
var fx := preload("res://scripts/skill_fx.gd").new()


func _init(owner: Node3D) -> void:
	battle = owner
	player = owner.player
	fx.player = player
	battle.add_child(fx)
	definitions = JSON.parse_string(FileAccess.get_file_as_string("res://data/abilities.json"))


func refresh(values: Dictionary) -> void:
	stats = values
	accessories.refresh(self)
	actions.clear()
	for i in SLOTS.size():
		var pair: Array = player.equipment.get(SLOTS[i], [])
		var entry := {}
		if not pair.is_empty():
			entry = battle.catalog[pair[0]].tiers[str(pair[1])]
		actions.append(entry.get("attack", "melee_auto_attack") if i == 0 else entry.get("skill", ""))
	interrupt()


func interrupt() -> void:
	fx.interrupt()
	if not casting.is_empty():
		player.armor_motion.action = ""
		if player.shield_motion.action == casting.left(-3):
			player.shield_motion.reset()
		casting = ""
		left = 0.0
		player.stop_skill()


func use(index: int) -> void:
	if battle.health <= 0 or player.inspection_freeze or player.bone_bound:
		return
	var key := actions[index]
	if key.is_empty():
		battle.hud.notify("Equip gear in this slot first")
		return
	if index == 0:
		if battle.target == null:
			battle.select_nearest()
		return
	if player.network != null:
		player.network.combat_intent(index)
		return
	if not casting.is_empty() or global_cd > 0.0 or cooldowns.has(key):
		battle.hud.notify("Ability is not ready", 0.8)
		return
	var row: Dictionary = definitions[key]
	if _needs_target(key):
		if battle.target == null:
			battle.hud.notify("Select an enemy first")
			return
		if not _in_range(row.trigger_range if row.trigger_range > 0 else 10):
			battle.hud.notify("Move closer or clear your line of sight")
			return
		player.face_point(battle.target.global_position)
	buffs.erase("stealth")
	fx.clear_arrow()
	battle._pending = false
	player.cancel_path()
	player.stop_skill()
	casting = key
	duration = (row.cast_time_ms + row.execution_time_ms) / 1000.0
	left = duration
	player.armor_motion.action = ""
	if index >= 3:
		player.armor_motion.begin(key.left(-3),duration)
	elif index == 2:
		player.shield_motion.begin(key.left(-3),duration,battle.target)
	elif _needs_target(key):
		player.play_attack(key.left(-3),duration)
		if duration > 0.0:
			player.scale_attack_to_impact(duration)
	if duration <= 0.0:
		_finish()
	else:
		fx.windup(key.left(-3),int(key.right(1)),0.0,left,battle.target)


func _needs_target(key: String) -> bool:
	return definitions[key].trigger_range > 0 or key.begins_with("kite_guarded_advance")


func _in_range(limit: float) -> bool:
	var a := player.global_position
	var b: Vector3 = battle.target.global_position
	return a.distance_to(b) <= limit + battle.target.body_radius and battle._clear_sight(a, b)


func _finish() -> void:
	fx.interrupt()
	var key := casting
	casting = ""
	var row: Dictionary = definitions[key]
	if _needs_target(key) and (battle.target == null or not _in_range(row.resolve_range if row.resolve_range > 0 else 10)):
		if player.shield_motion.action == key.left(-3):
			player.shield_motion.reset()
		battle.hud.notify("Target out of reach")
		return
	var reduction := clampf(stats.cooldown_reduction_percent * 0.01 + stacks("cooldown_focus") * 0.05, 0.0, 0.75)
	cooldowns[key] = row.cooldown_ms * 0.001 * (1.0 - reduction)
	global_cd = 0.5
	var tier := int(key.right(1))
	var id := key.left(-3)
	_source_tier = tier
	var start := player.global_position
	var victim = battle.target if _needs_target(key) else null
	if id == "kite_guarded_advance":
		_move(player, minf(3.0, maxf(0.0, player.global_position.distance_to(battle.target.global_position) - 1.4)))
		_apply("kite_guard", STACKS[tier])
	elif _needs_target(key):
		if id == "waraxe_blood_rush":
			_move(player, maxf(0.0, player.global_position.distance_to(battle.target.global_position) - 1.4))
			if not _in_range(2.0):
				battle.hud.notify("Charge blocked")
				return
		if id not in ["firebolt","dstaff_entangling_roots"]:
			fx.resolve(id,tier,start,victim)
		accessories.cast()
		strike(key)
		fx.sync(buffs)
		return
	else:
		_self_skill(id, tier)
	accessories.cast()
	fx.resolve(id,tier,start,victim)
	fx.sync(buffs)


func _move(body: CharacterBody3D, distance: float) -> void:
	var direction: Vector3 = player._pivot.global_basis.z.normalized()
	var start := body.global_position
	var destination: Vector3 = battle.nav.closest(start + direction * distance)
	if destination.distance_to(start + direction * distance) > 0.65:
		return
	var path: PackedVector3Array = battle.nav.path(start, destination)
	if path.size() < 2 or path[-1].distance_to(destination) > 0.5:
		return
	var length := 0.0
	for i in range(1, path.size()):
		length += path[i - 1].distance_to(path[i])
	if length <= distance + 0.5 and battle._clear_sight(start, destination):
		body.move_and_collide((destination - start).slide(Vector3.UP))


func _self_skill(id: String, tier: int) -> void:
	var count: int = STACKS[tier]
	match id:
		"round_bash":
			_block_tier = tier
			_apply("timed_block")
		"tower_wall":
			_apply("tower_wall")
			_apply("tower_bubble", 40 + 12 * tier)
			_apply("displacement_immune")
		"chood_focus":
			_apply("focus_attack_power", count, 8)
			_apply("focus_skill_power", count, 8)
		"lhelmet_hunters_speed":
			_apply("hunters_speed", count, 8)
		"coif_cleanse":
			buffs.erase("lunge_recovery")
		"phelmet_iron_will":
			_apply("iron_will", count, 8)
			_apply("iron_will_cc_guard")
		"robe_time_skip":
			for action in actions:
				if not action.begins_with("robe_time_skip"):
					cooldowns.erase(action)
		"tunic_vanish":
			battle.cancel()
			_apply("stealth")
		"mail_hauberk_revenge":
			_apply("revenge_stack", count, 50)
		"plate_chestplate_guardian":
			_apply("guardian_shield", 50 + tier * 20)
			_apply("interrupt_guard")
		"pants_haste":
			_apply("touch_of_nature", count, 50)
			_apply("cooldown_focus", count, 8)
		"life_charge":
			_apply("lifesteal", count, 8)
		"leggings_kick":
			_heal(20 + 10 * tier)
			_apply("patch_up_shield", 20 + 10 * tier)
		"pleggings_brace":
			_apply("bulwark_shield", 56 + 24 * tier)
		"shoes_blink":
			_move(player, 4.0)
			_apply("blink_focus", 1, 1, 4.0)
		"lboots_dash":
			_move(player, 3.0)
		"mboots_run_away":
			_apply("run_away")
		"pboots_charge":
			_apply("ramp_run")


func stacks(key: String) -> int:
	return buffs.get(key, debuffs.get(key, {})).get("count", 0)


func _apply(key: String, count := 1, cap := 1000, seconds := 0.0) -> void:
	var row: Dictionary = definitions[key]
	var group := debuffs if row.target == "enemy" else buffs
	if seconds <= 0.0:
		seconds = row.duration_ms / 1000.0
	var interval := 3.0 if key == "curse_dot" else (0.5 if key == "ramp_run" else 1.0)
	var old: Dictionary = group.get(key, {})
	group[key] = {"tier": _source_tier, "count": mini(cap, stacks(key) + count), "time": seconds,
			"tick": old.get("tick", interval), "interval": interval, "absorbed": old.get("absorbed", 0)}


func _heal(amount: int) -> void:
	battle.health = mini(battle.maximum, battle.health + amount)


func rest_tick() -> void:
	if battle.health < battle.maximum:
		accessories.rings("rest")
	_heal(10 + stats.base_regen)


func update(delta: float) -> void:
	global_cd = maxf(0.0, global_cd - delta)
	for key in cooldowns.keys():
		cooldowns[key] -= delta
		if cooldowns[key] <= 0.0:
			cooldowns.erase(key)
	accessories.tick(delta)
	if battle.health <= 0:
		player.armor_motion.action = ""
		player.shield_motion.reset()
		buffs.clear()
		fx.sync(buffs)
		player.gear_speed = 1.0
		return
	_tick(buffs, delta)
	_tick(debuffs, delta)
	player.shield_motion.tick(delta,buffs,casting)
	player.armor_motion.tick(delta)
	fx.sync(buffs)
	player.gear_speed = 1.0 + stats.move_speed_percent*0.01 + accessories.run_bonus + 0.5 * stacks("run_away") + 0.05 * stacks("ramp_run")
	if not casting.is_empty():
		left -= delta
		if left <= 0.0:
			_finish()
		else:
			fx.windup(casting.left(-3),int(casting.right(1)),1.0-left/duration,left,battle.target)


func _tick(group: Dictionary, delta: float) -> void:
	for key in group.keys():
		if not group.has(key):
			continue
		var state: Dictionary = group[key]
		state.tick -= minf(delta, state.time)
		state.time -= delta
		if state.tick <= 0.00001:
			state.tick += state.interval
			var amount: int = state.count
			var hit := 0
			match key:
				"bleed": hit = (1 + amount) * (2 if debuffs.has("deep_wound") else 1)
				"burn": hit = 2 * amount
				"curse_dot": hit = amount + roundi(stats.attack_power * float(state.scaling))
				"poison_stack":
					hit = amount
					state.count -= 1
				"touch_of_nature": _heal(5 * amount)
				"druid_regen": _heal(6)
				"ramp_run": state.count = mini(12, amount + 1)
			if hit > 0 and battle.target != null:
				battle._hit(hit)
		if state.time <= 0.00001 or state.count <= 0:
			if key == "life_decay" and battle.target != null:
				battle.target.max_health = battle.target.base_health
			if key == "bulwark_shield":
				_heal(roundi(state.absorbed * 0.3))
			group.erase(key)


func attack_speed() -> float:
	return 1.0 + accessories.speed_bonus + stats.combat_speed_percent * 0.01 + 0.05 * (stacks("hunters_speed") + stacks("trained_shot")) + (0.30 if buffs.has("flow") else 0.0)


func incoming(power := 48) -> int:
	accessories.rings("defend")
	var armor := roundi(battle.defense * (1.0 + 0.05 * stacks("iron_will")))
	armor += 6 * stacks("kite_guard") + 10 * stacks("tower_wall")
	var loss := maxi(5, power - armor)
	var guard: String = player.shield_motion.action
	if guard in ["tower_wall","kite_guarded_advance"] and buffs.has(player.shield_motion.GUARDS[guard]):
		fx.shield_block(guard,buffs[player.shield_motion.GUARDS[guard]].tier)
	if buffs.erase("timed_block"):
		loss = roundi(loss * (0.38 - _block_tier * 0.03))
		_source_tier = _block_tier
		fx.shield_block("round_bash",_block_tier)
		_apply("counter_strike", 1, 1)
	if buffs.has("revenge_stack"):
		_source_tier = buffs.revenge_stack.tier
		_apply("revenge_stack", 2, 50)
	for key in SHIELDS:
		if not buffs.has(key):
			continue
		var state: Dictionary = buffs[key]
		var absorbed := mini(loss, state.count)
		loss -= absorbed
		state.count -= absorbed
		state.absorbed += absorbed
		if absorbed > 0 and not (key == "tower_bubble" and guard == "tower_wall"):
			fx.blocked(state.tier)
	return loss


func strike(key: String) -> void:
	var enemy: PopulationActor = battle.target
	if enemy == null:
		return
	var row: Dictionary = definitions[key]
	var basic := key == actions[0]
	var tier := maxi(1, int(key.right(1)))
	var id := key.left(-3) if key != "melee_auto_attack" else key
	_source_tier = tier
	var attack := (float(stats.attack_power) + 2 * stacks("revenge_stack")) * (1.0 + 0.05 * stacks("focus_attack_power"))
	var magic := float(stats.skill_power) * (1.0 + 0.05 * stacks("focus_skill_power"))
	var power := float(row.base_power) + attack * float(row.attack_power_multiplier) + magic * float(row.skill_power_multiplier)
	var fraction := float(enemy.health) / enemy.max_health
	var gap := player.global_position.distance_to(enemy.global_position) - enemy.body_radius
	power += stacks("guard_cut") * 3 + stacks("torn_guard") * 10 + stacks("shattered_defense") * 5
	if buffs.erase("counter_strike"):
		power *= 2.8 + 0.2 * _block_tier
	if not basic and buffs.erase("blink_focus"):
		power *= 1.2
	if basic and buffs.has("execution_window"):
		buffs.erase("execution_window")
		power += 5 * tier
	if basic and buffs.has("blood_rush"):
		_apply("guard_cut", 1, 10)
	match id:
		"guard_cut": _apply("guard_cut", 1, 10)
		"rend":
			var count := stacks("guard_cut")
			if debuffs.erase("guard_cut"):
				_apply("torn_guard", count, 10)
		"poisoned_cut": _apply("poison_stack", tier + 1, 7)
		"flurry": _apply("flow", 1, 1)
		"auto_attack_longsword":
			_apply("measured_swing", tier, 3, 60.0)
			if stacks("measured_swing") == 3:
				buffs.erase("measured_swing")
				power += 3 * tier
				_apply("execution_window", 1, 1)
		"execute":
			if buffs.erase("execution_window"):
				power += tier * 5
			if fraction < 0.4:
				power += tier * 5
		"auto_attack_scimitar": _apply("bleed", tier, 10)
		"gouge": _apply("deep_wound", 1, 1)
		"shatter": _apply("shattered_defense", 1, 10)
		"rattle": _apply("rattled", 1, 1)
		"bonk":
			var interrupted: bool = battle._windup > 0.0
			if debuffs.erase("rattled") or interrupted:
				_apply("bonk_stun", 1, 1, minf(tier, 5))
			if interrupted:
				_apply("silenced", 1, 1)
				battle._windup = 0.0
		"waraxe_blood_rush": _apply("blood_rush", 1, 1)
		"auto_attack_trident", "auto_attack_long_spear":
			power *= clampf(0.5 + gap * 0.65, 0.5, 2.0)
		"impale":
			if gap >= 2.0:
				_apply("impale_slow", 1, 1)
		"reaping_edge":
			if fraction < 0.5:
				power += 2
				_heal(roundi(minf(power, enemy.health) * 0.10))
		"harvest": _heal(50 if fraction < 0.4 else 30)
		"curse":
			_apply("curse_dot", 2 + tier * 2, 14)
			debuffs.curse_dot.scaling = 0.05 * (tier + 1)
			return
		"life_fracture":
			if enemy.species in ["kharoz","veyl"]: return
			_apply("life_decay", 1, 10)
			enemy.max_health = roundi(enemy.base_health * (1.0 - 0.08 * stacks("life_decay")))
			enemy.health = mini(enemy.health, enemy.max_health)
		"kindle","firebolt":
			fx.elemental("fire",tier,enemy,basic)
			_apply("burn", (1 if id == "kindle" else 2) + int((tier - 1) / 2.0), 5, 4.0)
		"auto_attack_s_staff":
			fx.elemental("frost",tier,enemy,basic)
			_apply("chilled", 1, 1)
		"dstaff_entangling_roots":
			if debuffs.erase("chilled"):
				fx.elemental("nature",tier,enemy,basic)
				_apply("nature_root", 1, 1)
			else:
				fx.elemental("frost",tier,enemy,basic)
				_apply("chilled", 1, 1)
			_apply("druid_regen", 1, 1)
		"auto_attack_great_bow":
			fx.arrow_hit(enemy)
			_apply("trained_shot", 1, 5)
			power += 3 * stacks("confident_shot")
		"gbow_confident_shot":
			power += (tier + 1) * stacks("trained_shot")
			buffs.erase("trained_shot")
			_apply("confident_shot")
		"auto_attack_recurve_bow":
			fx.arrow_hit(enemy)
			_apply("disrupt", 1, 3)
		"rbow_silencing_arrow":
			debuffs.erase("disrupt")
			_apply("silenced", 1, 1)
		"aspis_shield_slam":
			_move(enemy, 3.0)
			_apply("aspis_stun", 1, 1)
	if basic:
		power *= 1.0 + accessories.attack(enemy)
	var hits := 3 if id in ["impale", "auto_attack_trident"] else 1
	for i in hits:
		if battle.target == null:
			break
		var dealt := mini(enemy.health, maxi(1, roundi(power)))
		_heal(roundi(dealt * 0.05 * stacks("lifesteal")))
		battle._hit(dealt, i)
