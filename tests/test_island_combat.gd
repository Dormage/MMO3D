extends SceneTree
## Run with --headless --fixed-fps 60 --script tests/test_island_combat.gd -- --region=island
class PartyView extends Node:
	var chat := {"social":{"party":[]}}

var game: Node3D
var failures := 0
const ArmorEffect := preload("res://scripts/armor_effect.gd")
const Melee := preload("res://scripts/melee_impact.gd")
const Impact := preload("res://scripts/element_impact.gd")


func _initialize() -> void:
	call_deferred("_run")


func _check(condition: bool, description: String) -> void:
	if not condition:
		push_error(description)
		failures += 1


func _click(enemy: PopulationActor) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = MOUSE_BUTTON_LEFT
	event.pressed = true
	event.position = game.camera.unproject_position(enemy.global_position + Vector3.UP * 0.65)
	game._input(event)
	_check(game.combat.selection() == enemy and game.combat.target == null, "First click should only inspect")
	game.combat.click(event.position)
	_check(game.combat.target == enemy, "Second click should attack")


func _check_party_stealth() -> void:
	var online = load("res://scripts/online_combat.gd")
	var minimap = load("res://scripts/minimap.gd")
	var view := PartyView.new()
	var peer = load("res://player.tscn").instantiate()
	peer.preview_only = true
	game.add_child(peer)
	peer.equip_item("main_hand","scythe",6)
	var fx = load("res://scripts/skill_fx.gd").new()
	fx.player = peer
	game.add_child(fx)
	var state := {"name":"Mira","hp":500}
	var buffs := {"stealth":{"count":1,"tier":1}}
	for members in [["Other"],["Mira"],[]]:
		view.chat.social.party = members
		online._sync_peer_visibility(view,peer,fx,state,buffs)
		fx.sync(buffs)
		var ally: bool = members.has("Mira")
		_check(peer.visible == ally and fx.visible == ally and minimap.shows_peer(peer) == ally,"Party stealth visibility")
		_check((peer.collision_layer != 0) == ally,"Party stealth hit testing")
		_check(fx.layers.veil.node.hidden_fx.size() >= 2,"Hide scythe aura during stealth")
	online._sync_peer_visibility(view,peer,fx,state,{})
	fx.sync({})
	_check(peer.visible and minimap.shows_peer(peer) and not fx.layers.has("veil"),"Reveal after stealth")
	fx.free()
	peer.free()
	view.free()

func _run() -> void:
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 100:
		await physics_frame
	var combat: Node3D = game.combat
	var player: CharacterBody3D = game.player
	var spirits := get_nodes_in_group("island_enemies").filter(func(actor): return actor.species == "aetherling")
	_check(spirits.size()==8,"Aetherling population")
	for spirit in spirits:
		_check(spirit.health==60 and spirit._player!=null,"Aetherling stats and rig")
		for role in ["idle","walk","run","attack","hit","die"]:
			_check(not spirit._clips[role].is_empty(),"Aetherling clip "+role)
	if combat == null or spirits.size()!=8:
		push_error("Expected Floating Island and eight Aetherlings")
		quit(1)
		return
	_check_party_stealth()
	var fx = combat.skills.fx
	player.set_look(1)
	var body = player._sk.get_node("Body")
	var outfit = body.material_override.shader
	var costume = body.material_override.get_shader_parameter("costume")
	var spiral := MeshInstance3D.new()
	spiral.mesh = PlaneMesh.new()
	player._pivot.add_child(spiral)
	var before = [body.material_override,body.material_overlay,body.cast_shadow]
	fx.resolve("tunic_vanish",1,player.global_position,null)
	combat.skills.buffs.stealth = {"count":1,"tier":1,"time":2.0,"tick":1.0,"interval":1.0}
	fx.sync(combat.skills.buffs)
	_check(combat.has_node("VanishCloud") and player.visible and body.material_override.shader != outfit,"Vanish smoke and translucent local hero")
	_check(spiral.layers == 0 and spiral.material_override == null,"Weapon FX planes stay hidden")
	_check(body.material_override.get_shader_parameter("costume") == costume,"Keep outfit texture")
	for i in 45:
		await physics_frame
	_check(not combat.has_node("VanishCloud") and fx.layers.has("veil"),"Smoke dissipates while stealth remains")
	combat.skills.buffs.clear()
	fx.sync({})
	_check([body.material_override,body.material_overlay,body.cast_shadow] == before,"Stealth restores materials and shadows")
	_check(spiral.layers == 1 and body.material_override.shader == outfit,"Restore weapon FX and outfit")
	spiral.queue_free()
	var spirit_target: PopulationActor = spirits[0]
	var part = spirit_target._model.find_children("*","MeshInstance3D",true,false)[0]
	var original = part.get_active_material(0)
	spirit_target._home = player.global_position + Vector3(4,0,0)
	spirit_target._has_target = false
	spirit_target.global_position = spirit_target._home
	spirit_target._wait = 60.0
	spirit_target.velocity = Vector3.ZERO
	await process_frame
	await physics_frame
	var inventory = root.get_node("RegionState").inventory
	inventory.equip(inventory.item_intent("1"))
	_check(player.equipment.main_hand == ["great_bow",3] and combat.reach == 10.0, "Owned bow updates reach")
	_click(spirit_target)
	for i in 25:
		await physics_frame
		if combat.skills.fx.arrow and combat.skills.fx.arrow.released:
			break
	_check(combat.skills.fx.arrow != null and combat.skills.fx.arrow.released, "Basic arrow in flight")
	combat.cancel()
	_check(combat.skills.fx.arrow == null, "Cancel removes arrow")
	spirit_target._wait = 60.0
	for i in 70:
		await physics_frame
	_check(spirit_target.health == spirit_target.max_health, "Cancelled attack applied damage")
	var start := player.global_position
	_click(spirit_target)
	for i in 45:
		await physics_frame
	_check(spirit_target.health < spirit_target.max_health and start.distance_to(player.global_position) < 0.2, "Bow hit from range")
	combat.cancel()
	spirit_target._wait = 60.0
	inventory.equip(inventory.item_intent("1"))
	_check(player.equipment.main_hand == ["arming_sword",1], "Original sword restored")
	await process_frame
	_click(spirit_target)
	var first_hit := -1
	for i in 700:
		await physics_frame
		if spirit_target.health == 0:
			break
		if first_hit < 0 and spirit_target.health < spirit_target.max_health:
			first_hit = i
		if first_hit >= 0 and i == first_hit + 120:
			_check(not combat._pending and not player._attacking, "No automatic second swing")
		if first_hit >= 0 and i >= first_hit + 120 and i % 75 == 0:
			combat.skills.use(0)
	_check(combat.health < combat.maximum, "Aetherling should retaliate")
	_check(spirit_target.health == 0 and spirit_target.collision_layer == 0 and combat.drops.size() == 1, "Death and drop")
	_check(not spirit_target.targetable() and part.get_active_material(0)==original,"Death preserves material and targeting lock")
	spirit_target.health = spirit_target.base_health
	combat.selected = spirit_target
	_check(combat.selection()==null and not combat._on_screen(spirit_target),"Late HP cannot retarget corpse")
	spirit_target.health = 0
	combat.collect()
	combat.collect()
	_check(combat.drops.is_empty() and root.get_node("RegionState").inventory.snapshot.gold == 5, "Single pickup")
	for i in 920:
		await physics_frame
		if i==45:
			_check(spirit_target.visible and part.get_active_material(0)==original,"Stable death animation")
	_check(part.get_active_material(0)==original,"Original material retained")
	_check(spirit_target.health == spirit_target.max_health and spirit_target.visible and spirit_target.collision_layer == 4, "Aetherling respawn")
	_check(spirit_target.targetable(),"Respawn restores visuals and selection")
	_check(spirit_target.spawn_pool.any(func(p): return p.distance_to(spirit_target._home)<.2),"Respawn in Aetherling pool")
	spirit_target._home = player.global_position + Vector3(3,0,0)
	spirit_target.global_position = spirit_target._home
	spirit_target._has_target = false
	spirit_target._wait = 60.0
	await physics_frame
	combat.health = 1
	_click(spirit_target)
	for i in 350:
		await physics_frame
		if player.defeated:
			break
	_check(player.defeated and combat.target == null, "Player defeat clears combat")
	for i in 200:
		await physics_frame
	_check(not player.defeated and combat.health == combat.maximum, "Player should recover")
	_check(player.global_position.distance_to(game.map.spawn_point()) < 1.0, "Return to landing")
	_check_accessories(player, combat, spirit_target)
	_check_layered_shields(combat.skills)
	_check_hotbar(player, combat, spirit_target)
	await _check_all_tiers(player, combat, spirit_target)
	_check_boss(combat, "prismarch", 720, 1.0, 1.2)
	_check_boss(combat, "azure_dragon", 840, 2.8, 1.0)
	_check_boss(combat, "eclipse_seraph", 1800, 2.1, 1.59)
	for audio in root.find_children("*","AudioStreamPlayer",true,false):
		audio.stop()
	unload_current_scene()
	# Fixed-FPS simulation advances faster than the mixer releases the two ambient tracks.
	var release_until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec() < release_until:
		await process_frame
		OS.delay_msec(5)
	print("ISLAND_COMBAT failures=", failures)
	quit(1 if failures else 0)


func _check_hotbar(player: CharacterBody3D, combat: Node3D, spirit_target: PopulationActor) -> void:
	var skills: RefCounted = combat.skills
	for key in ["round_shield", "cloth_hood", "cloth_robe", "plate_leggings", "leather_boots"]:
		player.equip_item(combat.catalog[key].slot, key, 1)
	_check(skills.actions == ["guard_cut_t1", "rend_t1", "round_bash_t1", "chood_focus_t1",
			"robe_time_skip_t1", "pleggings_brace_t1", "lboots_dash_t1"], "Gear slot mapping")
	var event := InputEventKey.new()
	event.keycode = KEY_4
	event.pressed = true
	game._input(event)
	_check(skills.stacks("focus_attack_power") == 2, "Head skill applied both stacks")
	_check(is_instance_valid(skills.fx.enchant) and skills.fx.enchant.get_parent() == player._weapon, "Focus attaches to equipped model")
	skills.use(5)
	_check(not skills.fx.layers.has("ward"), "Rejected cast produces no ward")
	_check(skills.stacks("bulwark_shield") == 0, "Global cooldown blocks another active")
	skills.update(0.6)
	player.move_to(player.global_position + Vector3.RIGHT*3.)
	var click := InputEventMouseButton.new()
	click.position = combat.hud._hotbar_origin() + Vector2(380, 30)
	click.button_index = MOUSE_BUTTON_LEFT
	click.pressed = true
	game._input(click)
	_check(skills.stacks("bulwark_shield") == 80 and skills.incoming() == 0, "Hotbar shield absorbs damage")
	_check(not player.is_path_active(), "Shield stops active walk")
	skills.update(0.6)
	_check(skills.fx.layers.has("ward") and skills.fx.layers.has("power"), "Ward and weapon buff coexist")
	skills.use(4)
	_check(is_instance_valid(skills.fx.charge), "Show windup while casting")
	combat.cancel()
	_check(skills.player.armor_motion.action.is_empty(), "Interrupt clears armor gesture")
	_check(skills.fx.charge == null and skills.fx.bolt == null, "Interrupt clears windup")
	_check(skills.casting.is_empty() and not skills.cooldowns.has("robe_time_skip_t1"), "Interrupted cast")
	skills.use(4)
	skills.update(2.1)
	_check(skills.cooldowns.size() == 1 and skills.cooldowns.has("robe_time_skip_t1"), "Time Skip reset")
	skills.update(6.0)
	_check(skills.buffs.is_empty(), "Effects expired")
	_check(skills.fx.layers.is_empty() and not is_instance_valid(skills.fx.enchant), "Expired effects removed")
	combat.select_enemy(spirit_target)
	spirit_target.base_health = 500
	spirit_target.max_health = spirit_target.base_health
	spirit_target.health = spirit_target.max_health
	skills.strike("guard_cut_t1")
	skills.strike("rend_t1")
	_check(skills.stacks("guard_cut") == 0 and skills.stacks("torn_guard") == 1, "Rend conversion")
	skills.strike("firebolt_t1")
	var before := spirit_target.health
	skills.update(1.0)
	_check(spirit_target.health == before - 4, "Burn tick")
	before = spirit_target.health
	for count in [14,28,42,50]:
		skills.strike("curse_t6")
		_check(skills.stacks("curse_dot") == count and spirit_target.health == before, "Curse stacks without impact damage")
	skills.debuffs.clear()
	spirit_target.health = 500
	skills.strike("poisoned_cut_t6")
	skills.strike("poisoned_cut_t6")
	_check(skills.stacks("poison_stack") == 14, "Poison reapplies above seven")
	before = spirit_target.health
	skills.strike("flurry_t1")
	_check(skills.stacks("poison_stack") == 0 and before - spirit_target.health >= 105, "Flurry unrolls remaining ticks")
	spirit_target.health = 500
	skills.strike("auto_attack_scimitar_t6")
	skills.strike("gouge_t1")
	before = spirit_target.health
	skills.update(1.0)
	_check(before - spirit_target.health == 22, "Deep Wound doubles max HP bleed")
	skills.debuffs.clear()
	skills.strike("auto_attack_longsword_t6")
	_check(skills.stacks("measured_swing") == 1, "One swing per attack at T6")
	skills.strike("auto_attack_longsword_t6")
	skills.strike("auto_attack_longsword_t6")
	_check(skills.stacks("execution_window") == 1, "Third swing opens Execute")
	var start := player.global_position
	player.face_point(start + Vector3.LEFT)
	player.move_to(start + Vector3.LEFT*3.)
	player.move_to(start + Vector3.RIGHT*3.)
	skills.use(6)
	_check(player.global_position.x > start.x + 2.0, "Immediate dash follows new path before turn")
	player.global_position = start


func _check_impact(skills: RefCounted, kind: String, tier: int) -> void:
	for i in range(skills.fx.get_child_count()-1,-1,-1):
		var impact = skills.fx.get_child(i)
		if impact is Impact:
			_check(impact.kind == kind and impact.tier == tier,"Expected %s impact at tier %d" % [kind,tier])
			return
	_check(false,"Missing " + kind + " impact")


func _check_all_tiers(player: CharacterBody3D, combat: Node3D, spirit_target: PopulationActor) -> void:
	var skills: RefCounted = combat.skills
	var start := player.global_position
	var tested := {}
	spirit_target.base_health = 100000
	spirit_target.max_health = spirit_target.base_health
	spirit_target.health = spirit_target.max_health
	for key in combat.catalog:
		var item: Dictionary = combat.catalog[key]
		if item.slot not in skills.SLOTS or not item.tiers["1"].has("skill"):
			continue
		if item.slot == "off_hand":
			player.equip_item("main_hand", "arming_sword", 1)
		for tier in range(1, 7):
			combat.cancel()
			skills.buffs.clear()
			skills.cooldowns.clear()
			skills.global_cd = 0.0
			player.global_position = start
			player.equip_item(item.slot, key, tier)
			spirit_target.global_position = start + Vector3(1.3, 0, 0)
			combat.select_enemy(spirit_target)
			var index: int = 1 if item.slot == "main_hand" else skills.SLOTS.find(item.slot)
			var expected: String = item.tiers[str(tier)].skill
			_check(skills.actions[index] == expected, "Slot for " + expected)
			if index == 1:
				skills.strike(skills.actions[0])
				if key == "s_staff":
					_check_impact(skills,"frost",tier)
					_check(skills.stacks("chilled") == 1,"Nature Touch chills")
				elif key == "loop_staff":
					_check_impact(skills,"fire",tier)
			skills.use(index)
			var id := expected.left(-3)
			if index >= 3:
				_check(player.armor_motion.action == id, "Armor gesture " + expected)
			if index == 2:
				_check(player.shield_motion.action == id and not player._attacking,"Use shield instead of main-hand swing "+expected)
				skills.update(0.31)
				_check(player.shield_motion.raised > 0.94,"Raise shield "+expected)
				if key == "aspis":
					_check(player.shield_motion.push > 0.95 and skills.stacks("aspis_stun") == 1,"Slam and stun "+expected)
				else:
					skills.incoming()
					_check(player.shield_motion.recoil > 0.9,"Recoil on guarded hit "+expected)
					if key == "round_shield":
						_check(skills.stacks("counter_strike") == 1,"Timed block grants counter "+expected)
			if id in player.melee_motion.ACTIONS:
				_check(player.melee_motion.action == id,"Melee motion for "+expected)
			if key in ["s_staff","loop_staff"]:
				_check(player.cast_motion.style == ("nature" if key == "s_staff" else "fire"), "Elemental gesture")
				_check(is_equal_approx(player.cast_motion.release / player.impact_phase() * skills.duration,
					skills.duration - skills.fx.FLIGHT),"Release at projectile launch")
			if key in ["great_bow","recurve_bow"]:
				_check(player.melee_motion.action == id,"Bow gesture for "+expected)
				skills.update(skills.duration*0.78)
				var arrow = skills.fx.arrow
				_check(arrow != null and arrow.released and arrow.tier == tier and arrow.trail.get_surface_count() == 2,"Skill arrow with trail "+expected)
			for step in 22:
				skills.update(0.1)
				if key == "s_staff" and step == 10:
					_check(skills.stacks("chilled") == 0 and skills.stacks("nature_root") == 1,"Root consumes chill")
			_check(skills.cooldowns.has(expected), "Cast completed for " + expected)
			_check(skills.fx.COLORS.has(expected.left(-3)), "Visual mapping for " + expected)
			for layer in skills.fx.layers.values():
				_check(layer.tier == tier, "Visual tier for " + expected)
			if key == "s_staff":
				_check_impact(skills,"nature",tier)
				skills.debuffs.clear()
				skills.strike(expected)
				_check_impact(skills,"frost",tier)
				_check(skills.stacks("chilled") == 1 and skills.stacks("nature_root") == 0,"Unprimed cast chills")
			elif key == "loop_staff":
				_check_impact(skills,"fire",tier)
				_check(skills.stacks("burn") > 0,"Firebolt burns")
			if id in player.melee_motion.ACTIONS:
				var found := false
				for child in skills.fx.get_children():
					if child is Melee and child.action == id and child.tier == tier:
						found = child.get_child_count() > 0
				_check(found,"Melee impact for "+expected)
			_check(skills.fx.arrow == null,"Projectile retired after "+expected)
			if index >= 3:
				var has_effect: bool = id == "tunic_vanish" and skills.fx.layers.has("veil") and combat.has_node("VanishCloud")
				for child in skills.fx.get_children():
					if child is ArmorEffect and child.action == id and child.tier == tier and child.get_child_count() > 0:
						has_effect = true
				_check(has_effect, "Armor effect " + expected)
			tested[expected] = true
			skills.incoming()
			for step in 65:
				skills.update(0.1)
			if index >= 3:
				_check(player.armor_motion.action.is_empty(), "Release armor pose " + expected)
			if index == 2:
				_check(player.shield_motion.raised == 0.0,"Lower shield on expiry "+expected)
		await process_frame
	_check(tested.size() == 210, "Expected 35 active abilities across six tiers")


func _check_boss(combat: Node3D, species: String, hp: int, gap: float, impact: float) -> void:
	var bosses := get_nodes_in_group("island_enemies").filter(func(actor): return actor.species == species)
	_check(bosses.size() == 1, species + " should spawn once")
	if bosses.size() != 1:
		return
	var boss: PopulationActor = bosses[0]
	_check(boss.health == hp and boss.max_health == hp, "Boss health")
	var clips := boss.anim_check()
	_check(not clips.contains("MISSING") and not clips.contains("BROKEN"), clips)
	# End the preceding fixture before starting a new encounter.
	combat.cancel()
	combat.select_enemy(boss)
	combat._enemy_turn(1.0, gap, true)
	var attack := "Prism/Cross" if species=="prismarch" else "Attack"
	_check(boss._player.current_animation == attack, species + " starts the spell")
	var before: int = combat.health
	combat._enemy_turn(impact-.2, gap, true)
	_check(combat.health == before, "Spell telegraph precedes damage")
	combat._enemy_turn(.21, gap, true)
	_check(combat.health < before, species + " hits on release")
	if species == "eclipse_seraph":
		var cadence: float = combat._retaliation
		combat._hit(900)
		_check(boss.eclipsed(), "Eclipse starts at half health")
		combat._retaliation = 0.0
		combat._enemy_turn(.01, gap, true)
		_check(combat._retaliation < boss.attack_interval and cadence > 0.0, "Faster eclipse casts")
		_check(boss.strike.role=="nova" and is_equal_approx(combat._windup, 2.4), "Crown of Totality retains its warning")
	if species=="azure_dragon":
		combat._retaliation = 0.0
		combat._enemy_turn(.01,gap,true)
		_check(boss._player.current_animation=="Nova" and is_equal_approx(combat._windup,2.2),
				"Tempest Break gets the full wing-spread windup")
		_check(is_equal_approx(boss.strike.nova_range,7.52),"Tempest includes the boss radius")
		before = combat.health
		combat._enemy_turn(2.1,gap,true)
		_check(combat.health==before,"Tempest telegraph precedes damage")
		combat._enemy_turn(.11,gap,true)
		_check(boss.strike.landed and combat.health<before,"Tempest hits on release")
	if species=="prismarch":
		combat._retaliation = 0.0
		combat._enemy_turn(.01,gap,true)
		_check(boss._player.current_animation=="Prism/Slam" and is_equal_approx(combat._windup,2.1),
				"Faultline Crown has a longer overhead windup")
		_check(is_equal_approx(boss.strike.nova_range,6.28),"Crown includes the boss radius")
		before = combat.health
		combat._enemy_turn(2.,gap,true)
		_check(combat.health==before,"Crown telegraph precedes damage")
		combat._enemy_turn(.11,gap,true)
		_check(boss.strike.landed and combat.health<before,"Crown deals damage on release")
	combat._hit(boss.health)
	_check(boss._player.current_animation == "Death" and boss.health == 0, species + " collapse")


func _check_layered_shields(skills: RefCounted) -> void:
	for tier in range(1,7):
		skills.buffs.clear()
		skills._source_tier = tier
		skills._self_skill("mail_hauberk_revenge",tier)
		skills._self_skill("pleggings_brace",tier)
		skills._self_skill("tower_wall",tier)
		var bubble: int = skills.stacks("tower_bubble")
		var revenge: int = skills.stacks("revenge_stack")
		_check(skills.incoming(skills.stacks("bulwark_shield")+5)==0,"Layered protection")
		_check(skills.stacks("bulwark_shield")==0 and skills.stacks("tower_bubble")==bubble-5,"Spend oldest shield first")
		_check(skills.stacks("revenge_stack")==revenge,"No Revenge on full absorption")
		_check(skills.incoming(bubble+1)>0 and skills.stacks("revenge_stack")==2*revenge,"Revenge on overflow")
	skills.buffs.clear()


func _check_accessories(player: CharacterBody3D, combat: Node3D, spirit_target: PopulationActor) -> void:
	var skills: RefCounted = combat.skills
	var proc = skills.accessories
	var original: Dictionary = player.equipment.duplicate(true)
	player.equip_item("helmet","cloth_hood",1)
	player.equip_item("chest","cloth_robe",1)
	for tier in range(1,7):
		var ratio := (10+5*tier)*0.01
		for id in ["sunward_amulet","veilstitch_amulet","verdant_amulet","nullstone_amulet","stormglass_amulet"]:
			player.equip_item("neck",id,tier)
			skills.buffs.clear()
			skills.global_cd = 0.0
			skills.cooldowns.clear()
			combat.health = 100
			skills.use(4)
			skills.interrupt()
			_check(combat.health == 100 and proc.remaining == 0,"No passive on interrupted cast")
			var speed: float = skills.attack_speed()
			if id == "nullstone_amulet":
				skills.buffs.stun = {"cc":true,"debuff":true}
				skills.buffs.weak = {"debuff":true}
				skills.buffs.poison = {"debuff":true}
			var before: int = skills.fx.get_child_count()
			if id == "stormglass_amulet":
				_check(is_equal_approx(proc.attack(spirit_target),ratio),"Stormglass bonus")
			else:
				skills.use(3)
				_check(combat.health==100 and proc.remaining==0 and (id!="nullstone_amulet" or skills.buffs.has("weak")),"No amulet on helmet")
				skills.buffs.erase("focus_skill_power")
				proc.cast()
			_check(skills.fx.get_child_count() > before,"Passive visual "+id)
			match id:
				"sunward_amulet": _check(combat.health == 100+floori(skills.stats.skill_power*ratio),"Sunward heal")
				"veilstitch_amulet": _check(is_equal_approx(skills.attack_speed(),speed+ratio),"Veilstitch haste")
				"verdant_amulet": _check(is_equal_approx(proc.run_bonus,ratio),"Verdant movement")
				"nullstone_amulet": _check(skills.buffs.has("stun") and not skills.buffs.has("weak") and skills.buffs.has("poison"),"One non-CC cleanse")
			proc.tick(2.0)
			_check(proc.run_bonus == 0 and proc.speed_bonus == 0,"Passive expiry")
		player.equip_item("neck","",1)
		for id in proc.TRIGGER:
			var slot := "ring2" if tier%2 == 0 else "ring"
			player.equip_item(slot,id,tier)
			var before: int = skills.fx.get_child_count()
			proc.rings(proc.TRIGGER[id])
			_check(skills.fx.get_child_count() == before+1,"Hand effect "+id)
			player.equip_item(slot,"",1)
		player.equip_item("back","cape",tier)
		player.equip_item("gloves","gloves",tier)
		var count: int = skills.fx.get_child_count()
		proc.attack(spirit_target)
		_check(skills.fx.get_child_count() == count+2,"Both glove effects")
		player.equip_item("gloves","",1)
	player.equip_item("ring","ashen_oath_ring",3)
	player.equip_item("ring2","hollow_moon_ring",6)
	var base: int = skills.stats.attack_power
	var simultaneous: int = skills.fx.get_child_count()
	proc.rings("hit")
	_check(skills.fx.get_child_count() == simultaneous+2,"Both ring slots pulse together")
	player.equip_item("ring2","",1)
	_check(base > skills.stats.attack_power,"Percentage ring modifies attack")
	player.equip_item("neck","verdant_amulet",6)
	proc.cast()
	player.equip_item("neck","",1)
	_check(proc.run_bonus == 0.0 and proc.remaining == 0.0,"Unequipping clears speed")
	player.apply_inventory(original)
	skills.buffs.clear()
	skills.cooldowns.clear()
	skills.global_cd = 0.0
	combat.health = combat.maximum
