extends RefCounted
## Local rules for the Floating Island encounter. Slots are zero-based here.
const SLOTS := ["main_hand", "main_hand", "off_hand", "helmet", "chest", "legs", "boots"]
const SHIELDS := ["tower_bubble", "patch_up_shield", "guardian_shield", "bulwark_shield"]
const STACKS := [0, 2, 3, 4, 5, 6, 8]

var battle: Node3D
var player: CharacterBody3D
var definitions: Dictionary
var monster_defense: Dictionary
var actions: Array[String] = []
var cooldowns := {}
var global_cd := 0.0
var basic_interval := 0.0
var basic_remaining := 0.0
var pressed_slot := -1
var buffs := {}
var debuffs := {}
var casting := ""
var left := 0.0
var duration := 0.0
var execution_seconds := 0.0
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
	monster_defense = JSON.parse_string(FileAccess.get_file_as_string("res://data/monster_defense.json"))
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
	battle.pending_skill = 0
	interrupt()


func interrupt() -> void:
	GameAudio.cancel_skill()
	fx.interrupt()
	if not casting.is_empty():
		player.armor_motion.action = ""
		if player.shield_motion.action == casting.left(-3):
			player.shield_motion.reset()
		casting = ""
		left = 0.0
		player.stop_skill()


func executing() -> bool:
	return not casting.is_empty() and left <= execution_seconds

func use(index: int) -> void:
	if battle.health <= 0 or player.inspection_freeze or player.bone_bound:
		return
	var key := actions[index]
	if key.is_empty():
		battle.hud.notify("Equip gear in this slot first")
		return
	if index == 0:
		if battle.selection():
			battle.activate_selection()
		elif battle.target == null:
			battle.select_nearest()
		return
	if player.network != null:
		if _needs_target(key):
			var actor: Node3D = battle.selection()
			var intended := 0
			if actor:
				intended = -int(actor.get_meta("peer_id")) if actor.has_meta("peer_id") else int(actor.get_meta("server_id",0))
			player.network.combat_intent(index,intended)
		else:
			var row: Dictionary = definitions[key]
			player.network.combat_intent(index,null,row.cast_time_ms + row.execution_time_ms <= 0)
		return
	if battle._pending or executing() or global_cd > 0.0 or cooldowns.has(key):
		battle.hud.notify("Ability is not ready", 0.8)
		return
	var row: Dictionary = definitions[key]
	var overlay := not casting.is_empty()
	if overlay and row.cast_time_ms + row.execution_time_ms > 0:
		return
	if _needs_target(key):
		if battle.target == null:
			battle.activate_selection()
		if battle.target == null:
			battle.hud.notify("Select an enemy first")
			return
		battle._basic_requested = false
		if not _in_range(row.trigger_range if row.trigger_range > 0 else 10):
			if not overlay:
				battle.pending_skill = index
				battle.manual = false
				battle._ambushed = false
				battle._route_delay = 0.
				player.consume_walk_input()
			return
		player.face_point(battle.target.global_position)
	battle._basic_requested = false
	battle.manual = false
	battle.pending_skill = 0
	battle.gathering.stop_local()
	player.consume_walk_input()
	buffs.erase("stealth")
	if not overlay:
		fx.clear_arrow()
	battle._pending = false
	player.cancel_path()
	if overlay:
		var active := casting
		casting = key
		if index >= 3:
			player.armor_motion.begin(key.left(-3),0.)
		elif index == 2:
			player.shield_motion.begin(key.left(-3),0.,battle.target)
		_commit(key)
		_finish(true)
		if not key.begins_with("tunic_vanish"):
			casting = active
		return
	player.stop_skill()
	casting = key
	var speed := attack_speed()
	execution_seconds = row.execution_time_ms / (1000.0 * speed)
	duration = row.cast_time_ms / (1000.0 * speed) + execution_seconds
	left = duration
	GameAudio.start_skill(duration,key.left(-3))
	player.armor_motion.action = ""
	if index >= 3:
		player.armor_motion.begin(key.left(-3),duration)
	elif index == 2:
		player.shield_motion.begin(key.left(-3),duration,battle.target)
	elif _needs_target(key):
		player.play_attack(key.left(-3),duration,true)
		if duration > 0.0:
			player.scale_attack_to_impact(duration)
	if row.cast_time_ms == 0:
		_commit(key)
	if duration <= 0.0:
		_finish()
	else:
		fx.windup(key.left(-3),int(key.right(1)),0.0,left,battle.target)


func _needs_target(key: String) -> bool:
	return definitions[key].trigger_range > 0


func _in_range(limit: float) -> bool:
	var a := player.global_position
	var b: Vector3 = battle.target.global_position
	return a.distance_to(b) <= limit + battle.target.body_radius and battle._clear_sight(a, b)


func _commit(key: String) -> void:
	var reduction := clampf(stats.cooldown_reduction_percent * 0.01 + stacks("cooldown_focus") * 0.05, 0.0, 0.90)
	cooldowns[key] = definitions[key].cooldown_ms * 0.001 * (1.0 - reduction)
	global_cd = 0.5 * (1.0 - reduction)


func _finish(overlay := false) -> void:
	if not overlay or casting.begins_with("tunic_vanish"):
		fx.interrupt()
	if not overlay:
		GameAudio.release_skill()
	var key := casting
	casting = ""
	var row: Dictionary = definitions[key]
	if _needs_target(key) and (battle.target == null or not _in_range(row.resolve_range if row.resolve_range > 0 else 10)):
		if player.shield_motion.action == key.left(-3):
			player.shield_motion.reset()
		battle.hud.notify("Target out of reach")
		return
	var tier := int(key.right(1))
	var id := key.left(-3)
	_source_tier = tier
	var start := player.global_position
	var victim = battle.target if _needs_target(key) else null
	if id == "kite_guarded_advance":
		if battle.target:
			player.face_point(battle.target.global_position)
			_move(player, minf(3.0, maxf(0.0, player.global_position.distance_to(battle.target.global_position) - 1.4)))
		else:
			_move(player, 3.0, true)
		_apply("kite_guard", tier, 6)
	elif _needs_target(key):
		if id == "waraxe_blood_rush":
			_move(player, maxf(0.0, player.global_position.distance_to(battle.target.global_position) - 1.4))
			if not _in_range(2.0):
				battle.hud.notify("Charge blocked")
				return
		GameAudio.resolve_skill(id)
		if id not in ["firebolt","dstaff_entangling_roots"]:
			fx.resolve(id,tier,start,victim)
		accessories.cast(key == actions[1])
		strike(key)
		fx.sync(buffs)
		return
	else:
		_self_skill(id, tier)
	GameAudio.resolve_skill(id)
	accessories.cast(key == actions[1])
	fx.resolve(id,tier,start,victim)
	fx.sync(buffs)


func _move(body: CharacterBody3D, distance: float, use_heading := false) -> void:
	var direction: Vector3 = player.movement_heading() if use_heading else player._pivot.global_basis.z.normalized()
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
			_apply("tower_bubble", 40 + 2 * _armor())
			_apply("wall_slow")
			_apply("displacement_immune")
		"chood_focus":
			_apply("focus_attack_power", count, 8)
			_apply("focus_skill_power", count, 8)
		"lhelmet_hunters_speed":
			_apply("hunters_speed", count, 8)
		"coif_cleanse":
			buffs.erase("wall_slow")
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
			_apply("guardian_shield", 20 + tier * 5 + floori(_armor() * (12 + 3 * tier) / 10.0))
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
			_move(player, 4.0, true)
			_apply("blink_focus")
		"lboots_dash":
			_move(player, 3.0, true)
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
	GameAudio.effect(row.target != "enemy",row.target == "enemy")
	if key == "poison_stack":
		seconds = float(old.get("tick",interval)) + mini(cap, stacks(key)+count) - 1
	if key == "measured_swing":
		seconds = 0.0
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
	player.gear_speed = 1.0 + stats.move_speed_percent*0.01 + accessories.run_bonus + 0.5 * stacks("run_away") + 0.05 * stacks("ramp_run") - 0.5 * stacks("wall_slow")
	if not casting.is_empty():
		var was_executing := executing()
		left -= delta
		GameAudio.advance_skill(left)
		if not was_executing and executing():
			_commit(casting)
		if left <= 0.0:
			_finish()
		else:
			fx.windup(casting.left(-3),int(casting.right(1)),1.0-left/duration,left,battle.target)


func _tick(group: Dictionary, delta: float) -> void:
	for key in group.keys():
		if not group.has(key):
			continue
		var state: Dictionary = group[key]
		if key == "measured_swing":
			continue
		state.tick -= minf(delta, state.time)
		state.time -= delta
		if state.tick <= 0.00001:
			state.tick += state.interval
			var amount: int = state.count
			var hit := 0
			match key:
				"bleed":
					if battle.target != null:
						hit = (maxi(1,floori(battle.target.max_health * .01)) + amount) * (2 if debuffs.has("deep_wound") else 1)
				"burn": hit = 2 * amount
				"curse_dot": hit = amount + floori(_attack_power() * float(state.scaling))
				"poison_stack":
					hit = amount
					state.count -= 1
				"touch_of_nature": _heal(5 * amount)
				"druid_regen": _heal(6)
				"ramp_run": state.count = mini(12, amount + 1)
			if hit > 0 and battle.target != null:
				battle._hit(hit,0,"")
		if state.time <= 0.00001 or state.count <= 0:
			if key == "life_decay" and battle.target != null:
				battle.target.max_health = battle.target.base_health
			if key == "bulwark_shield":
				_heal(floori(state.absorbed * 0.3))
			group.erase(key)


func attack_speed() -> float:
	return 1.0 + accessories.speed_bonus + stats.combat_speed_percent * 0.01 + 0.05 * (stacks("hunters_speed") + stacks("trained_shot")) + (0.30 if buffs.has("flow") else 0.0)


func _attack_power() -> int:
	var raw := int(stats.attack_power) + 2 * stacks("revenge_stack") + 3 * stacks("confident_shot")
	return floori(raw * (100 + 5 * stacks("focus_attack_power")) / 100.0)


func _armor() -> int:
	var raw := int(battle.defense) + 6 * stacks("kite_guard") + 30 * stacks("tower_wall")
	return floori(raw * (100 + 5 * stacks("iron_will")) / 100.0)


func incoming(power := 48) -> int:
	accessories.rings("defend")
	var loss: int = power
	var guard: String = player.shield_motion.action
	if guard in ["tower_wall","kite_guarded_advance"] and buffs.has(player.shield_motion.GUARDS[guard]):
		fx.shield_block(guard,buffs[player.shield_motion.GUARDS[guard]].tier)
	if buffs.erase("timed_block"):
		loss = floori(loss * (38 - _block_tier * 3) / 100.0)
		_source_tier = _block_tier
		fx.shield_block("round_bash",_block_tier)
		_apply("counter_strike", 1, 1)
	for key in buffs:
		if key not in SHIELDS:
			continue
		var state: Dictionary = buffs[key]
		var absorbed := mini(loss, state.count)
		loss -= absorbed
		state.count -= absorbed
		state.absorbed += absorbed
		if absorbed > 0 and not (key == "tower_bubble" and guard == "tower_wall"):
			fx.blocked(state.tier)
	loss = 0 if loss == 0 else maxi(1,floori(loss * 100.0 / (100 + _armor())))
	if loss>0 and loss<battle.health and buffs.has("revenge_stack"):
		_source_tier = buffs.revenge_stack.tier
		_apply("revenge_stack", STACKS[_source_tier], 50)
	return loss


func strike(key: String) -> void:
	var enemy: PopulationActor = battle.target
	if enemy == null:
		return
	var row: Dictionary = definitions[key]
	var basic := not row.has("cooldown_ms")
	var tier := maxi(1, int(key.right(1)))
	var id := key.left(-3) if key != "melee_auto_attack" else key
	_source_tier = tier
	var attack := _attack_power()
	var skill_power := floori(stats.skill_power * (100 + 5 * stacks("focus_skill_power")) / 100.0)
	var power := float(row.base_power) + attack * float(row.attack_power_multiplier) + skill_power * float(row.skill_power_multiplier)
	var fraction := float(enemy.health) / enemy.max_health
	var gap := player.global_position.distance_to(enemy.global_position) - enemy.body_radius
	var reduction := stacks("guard_cut") * 3 + stacks("torn_guard") * 10 + stacks("shattered_defense") * 15
	var armor := maxi(0, int(monster_defense.get(enemy.species, 10)) - reduction)
	if id == "auto_attack_waraxe" and buffs.has("blood_rush"):
		_apply("guard_cut", 1, 10)
	match id:
		"guard_cut": _apply("guard_cut", 1, 10)
		"rend":
			var count := stacks("guard_cut")
			if debuffs.erase("guard_cut"):
				_apply("torn_guard", count, 10)
		"poisoned_cut": _apply("poison_stack", tier + 1, 50)
		"flurry": _apply("flow", 1, 1)
		"auto_attack_longsword":
			_apply("measured_swing", 1, 3)
			if stacks("measured_swing") == 3:
				buffs.erase("measured_swing")
				power += 3 * tier
				_apply("execution_window", 1, 1)
		"execute":
			if buffs.erase("execution_window"):
				power += tier * 5
			if fraction < 0.4:
				power += tier * 5
		"auto_attack_scimitar": _apply("bleed", tier, 50)
		"gouge": _apply("deep_wound", 1, 1)
		"shatter": _apply("shattered_defense", 1, 1)
		"rattle": _apply("rattled", 1, 1)
		"bonk":
			var interrupted: bool = battle._windup > 0.0
			if debuffs.erase("rattled") or interrupted:
				_apply("bonk_stun", 1, 1, minf(tier, 5))
			if interrupted:
				_apply("silenced", 1, 1)
				battle._windup = 0.0
		"waraxe_blood_rush": _apply("blood_rush", 1, 1)
		"auto_attack_trident", "auto_attack_long_spear", "impale", "lunge":
			power = maxf(1, floorf(roundf(power) * clampf(0.5 + gap * 0.75, 0.5, 2.0)))
			if id == "auto_attack_trident":
				_apply("trident_slow",1,1)
			elif id == "auto_attack_long_spear":
				_apply("spear_slow",1,1)
			elif id == "impale" and gap >= 2.0:
				_apply("impale_slow",1,1)
		"reaping_edge":
			if fraction < 0.5:
				power += 2
		"curse":
			_apply("curse_dot", 2 + tier * 2, 50)
			debuffs.curse_dot.scaling = 0.05 * (tier + 1)
			return
		"kindle","firebolt":
			fx.elemental("fire",tier,enemy,basic)
			_apply("burn", (1 if id == "kindle" else 2) + int((tier - 1) / 2.0), 5)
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
		"gbow_confident_shot":
			var trained := stacks("trained_shot")
			power += (tier + 1) * trained
			if buffs.erase("trained_shot"):
				_apply("confident_shot", trained)
		"auto_attack_recurve_bow":
			fx.arrow_hit(enemy)
			_apply("disrupt", 1, 3)
		"rbow_silencing_arrow":
			var marks := stacks("disrupt")
			if debuffs.erase("disrupt"):
				_apply("silenced", 1, 1, .2 + .5 * marks)
				battle._windup = 0.0
		"aspis_shield_slam":
			var before: Vector3 = enemy.global_position
			_move(enemy, 3.0)
			if not enemy.global_position.is_equal_approx(before):
				debuffs.erase("nature_root")
			_apply("aspis_stun", 1, 1)
	var bonus := 0
	if basic:
		var ratio := accessories.attack(enemy)
		bonus = ceili(roundf(power) * ratio - 0.000001)
	var outgoing := 100
	if buffs.erase("counter_strike"):
		outgoing += 180 + 20 * _block_tier
	if not basic and buffs.erase("blink_focus"):
		outgoing += 20
	GameAudio.weapon_contact(player,false,"" if basic else id)
	var hits := 3 if id in ["impale", "auto_attack_trident"] else 1
	for i in hits:
		if battle.target == null:
			break
		var hit := floori(roundf(power) * (outgoing if i==0 else 100) / 100.0)
		if id != "lunge":
			hit = floori(hit * 100.0 / (100 + armor))
		var dealt := mini(enemy.health, maxi(1, hit))
		_heal(floori(dealt * stacks("lifesteal") / 20.0))
		battle._hit(dealt, i, key)
	if bonus>0 and battle.target==enemy:
		battle._hit(bonus,hits,key)
	if battle.target != enemy:
		return
	match id:
		"flurry":
			var poison := stacks("poison_stack")
			debuffs.erase("poison_stack")
			for tick in range(poison, 0, -1):
				if battle.target != enemy:
					break
				battle._hit(tick,0,"")
		"reaping_edge":
			if fraction < 0.5:
				_heal(10)
		"harvest":
			_heal(50 if fraction < 0.4 else 30)
		"life_fracture":
			if enemy.species in ["kharoz","veyl","vorrakh","ossivar"]:
				return
			_apply("life_decay", 1, 10)
			enemy.max_health = maxi(1,floori(enemy.base_health * (100 - 8 * stacks("life_decay")) / 100.0))
			enemy.health = mini(enemy.health, enemy.max_health)
