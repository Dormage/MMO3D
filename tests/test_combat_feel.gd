extends SceneTree
## Hit reactions against the preview's mock server.
## --headless --fixed-fps 60 --script tests/test_combat_feel.gd
const ME := 1
var failures := 0
var finished := false
var stage: Node
var combat: Node
var feel: Node
var hero: CharacterBody3D

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	if not ok:
		push_error(message)
		failures += 1

func frames(count: int) -> void:
	for i in count: await process_frame

func fresh(species := "road_breaker") -> PopulationActor:
	stage.clear()
	await frames(4)
	return stage.net.monsters.actors[stage.spawn(species,Vector3(0,0,-.75))]

func run() -> void:
	stage = load("res://tests/combat_feel.tscn").instantiate()
	root.add_child(stage)
	await frames(20)
	combat = stage.combat
	feel = combat.feel
	hero = stage.player
	rules(load("res://scripts/online_combat.gd"),load("res://scripts/combat_tuning.gd"))
	numbers()
	await weapon_impacts()
	await pvp_impacts()
	await stalled_pvp_swing()
	await reactions()
	await crowding()
	await despawns()
	await contacts()
	await defence()
	await options()
	check(finished,"A section stopped early")
	print("COMBAT_FEEL_","PASS" if failures==0 else "FAIL")
	stage.queue_free()
	await process_frame
	root.get_node("GameAudio").shutdown(mini(failures,1))

# ---- pure rules ----------------------------------------------------------
func rules(Online, Tuning) -> void:
	var fx := func(end: int, absorbed := 0) -> Dictionary: return {"end":end,"tier":2,"absorbed":absorbed}
	check(Online._guard_outcome({},{},50).is_empty(),"Block without a shield")
	check(Online._guard_outcome({"timed_block":fx.call(90)},{"timed_block":fx.call(90)},50).is_empty(),"Unused block counted")
	check(Online._guard_outcome({"timed_block":fx.call(50)},{},50).is_empty(),"Expired block counted as a parry")
	check(Online._guard_outcome({"timed_block":fx.call(90)},{"counter_strike":fx.call(150)},50).parry,"Parry missed")
	check(not Online._guard_outcome({"guardian_shield":fx.call(90,5)},{"guardian_shield":fx.call(90,25)},50).broken,"Absorb read as a break")
	check(Online._guard_outcome({"guardian_shield":fx.call(90)},{"guardian_shield":fx.call(90)},50).is_empty(),"Idle shield counted")
	check(Online._guard_outcome({"bulwark_shield":fx.call(90)},{},50).broken,"Broken shield missed")
	check(Online._guard_outcome({"bulwark_shield":fx.call(50)},{},50).is_empty(),"Expired shield counted as broken")
	var skill := ""
	var basic := ""
	for key: String in combat.skills.definitions:
		if combat.skills.definitions[key].has("cooldown_ms"): skill = key
		elif key.begins_with("auto_attack"): basic = key
	check(feel.classify(99,"",40)=="tick","Damage over time not a tick")
	check(feel.classify(99,basic,20)=="basic" and feel.classify(99,skill,100)=="skill","Ability kind")
	check(feel.classify(99,skill,100*Tuning.crit_ratio+1)=="crit" and feel.classify(99,skill,104)=="skill","Crushing blow")
	check(feel.classify(98,skill,900)=="skill","A first hit has no average to beat")
	var saved: Dictionary = combat.last_frame
	var dot := ["hit",1,7,"",3]
	var blow := ["hit",1,7,"",90]
	var other := ["hit",2,7,"",50]
	combat.last_frame = {"events":[dot,["resolve",1,7,skill,0],blow,other]}
	check(combat._hit_key(blow)==skill,"Skill hit lost its ability")
	check(combat._hit_key(dot)=="" and combat._hit_key(other)=="","Damage over time took an ability")
	combat.last_frame = saved

# ---- damage numbers ------------------------------------------------------
func numbers() -> void:
	var hud = combat.hud
	hud.numbers.clear()
	var last := 0.
	for amount in [5,40,150,400]:
		hud.number(Vector3(amount,0,0),amount,false,{"kind":"basic"})
		var entry: Dictionary = hud.numbers.back()
		check(absf(entry.scatter.x) <= 34 and absf(entry.vary-1.) <= .061,"Number scattered too far")
		entry.vary = 1.
		check(hud.number_points(entry) > last,"Bigger damage is not bigger")
		last = hud.number_points(entry)
		var peak := 0.
		for step in 70:
			entry.age = step/60.
			peak = maxf(peak,hud.number_scale(entry))
			check(hud.number_scale(entry) > .4,"Number vanished")
		check(peak > 1.4 and is_equal_approx(hud.number_scale(entry),1.) and hud.number_glow(entry) < .001,"No burst, or it never settles")
	check(hud.number_heat("basic",5) != hud.number_heat("basic",60) and hud.number_heat("basic",60) != hud.number_heat("basic",300),"Colour ignores the damage")
	check(hud.number_heat("basic",99999) == hud.number_heat("basic",900),"Colour runs off the scale")
	last = 0.
	for amount in [5,40,150,400]:
		feel.healed(hero,amount,true)
		var entry: Dictionary = hud.numbers.back()
		entry.vary = 1.
		check(entry.kind == "heal" and not entry.incoming and hud.number_points(entry) > last,"Bigger healing is not bigger")
		last = hud.number_points(entry)
	hud.numbers.clear()
	var healing: Callable = combat.healing
	var full := {"hp":100,"max":200}
	check(healing.call(full,{"hp":130,"max":200},[],7,true) == 30,"Healing missed")
	check(healing.call(full,{"hp":90,"max":200},[["hurt",3,7,"",25]],7,true) == 15,"Healing hidden by damage in the same frame")
	check(healing.call(full,{"hp":75,"max":200},[["hurt",3,7,"",25]],7,true) == 0,"Damage read as healing")
	check(healing.call(full,{"hp":100,"max":200},[["hit",3,7,"",25]],7,true) == 0,"Damage to a monster with the same number counted")
	check(healing.call({"hp":0,"max":200},{"hp":200,"max":200},[],7,true) == 0,"Revival shown as healing")
	check(healing.call(full,{"hp":150,"max":300},[],7,true) == 0,"New gear shown as healing")
	check(healing.call({},full,[],7,true) == 0,"First sight shown as healing")

func weapon_impacts() -> void:
	var mob := await fresh("ossivar")
	var peer = stage._hero(2,Vector3(1,0,1),"great_bow")
	var controls = root.get_node("Controls")
	var enabled: bool = controls.options.particles
	controls.options.particles = true
	for item in combat.catalog.values():
		for tier in item.tiers:
			var row: Dictionary = item.tiers[tier]
			for action in ["attack","skill"]:
				if row.has(action):
					var expected := int(tier) if item.slot=="main_hand" else 0
					check(feel.weapon_tiers.get(row[action],0)==expected,"Wrong impact for "+row[action])
	# Both current loadouts are T3. Delayed reports use the actual cast tiers.
	var fx = feel.fx
	feel.landed(hero,mob,0,"guard_cut_t2",true,1,false,100)
	check(fx.used==0,"Absorbed hit emitted sparks")
	feel.landed(hero,mob,20,"guard_cut_t2",true,1,false,100)
	var count: int = fx.used
	check(count>2,"Missing weapon burst")
	feel.landed(hero,mob,8,"guard_cut_t2",true,1,false,100)
	check(fx.used==count,"Duplicate same-contact burst")
	feel.landed(peer,mob,20,"auto_attack_great_bow_t6",false,2,false,100)
	check(fx.used>count,"Peer impact suppressed by own hit")
	count=fx.used
	feel.landed(peer,mob,20,"auto_attack_great_bow_t6",false,2,false,105)
	check(fx.used>count,"Batched snapshots lost a hit")
	controls.options.particles = false
	count=fx.used
	feel.landed(peer,mob,20,"auto_attack_great_bow_t6",false,2,false,110)
	check(fx.used-count==2,"Particle toggle should leave only the star and thrust")
	controls.options.particles = enabled
	await frames(105)
	check(not fx.visible and fx.used==0,"Weapon effects did not expire")

func pvp_impacts() -> void:
	await fresh()
	var peer = stage._hero(2,Vector3(1,0,1),"arming_sword")
	var second = stage._hero(3,Vector3(-1,0,1),"arming_sword")
	await frames(5)
	var original = feel.fx
	var probe = load("res://tests/impact_probe.gd").new()
	feel.add_child(probe)
	feel.fx = probe
	var controls = root.get_node("Controls")
	var enabled: bool = controls.options.particles
	controls.options.particles = true
	var pieces: Dictionary = probe.pieces
	for tier in range(1,7):
		pieces.clear()
		feel.landed(hero,peer,14,"guard_cut_t"+str(tier),true,ME,false,tier)
		check([probe.weapon_color(tier),tier] in pieces.get(probe.Kind.METAL,[]),"Missing armor color T%d"%tier)
		check(not pieces.has(probe.Kind.DROP),"Armor emitted droplets")
		check(pieces.has(probe.Kind.WAVE)==(tier>=4),"Wrong armor wave T%d"%tier)
		if tier==6:
			check([probe.BLUE,6] in pieces.get(probe.Kind.METAL,[]),"Missing blue T6 sparks")
	pieces.clear()
	feel.landed(peer,hero,3,"",true,2)
	check(not pieces.has(probe.Kind.METAL),"DoT emitted metal")
	pieces.clear()
	# Feed the regular duel event path. A partial parry and a separate
	# attack against the same player share this frame.
	stage.effect(ME,"timed_block",3,1,1.2)
	await frames(6)
	stage.heroes[ME].effects.erase("timed_block")
	stage.effect(ME,"counter_strike",3,1,1.)
	stage.events.append_array([["resolve",2,-ME,"guard_cut_t2",0],["duel_hit",2,ME,"",8],
		["resolve",3,-ME,"guard_cut_t6",0],["duel_hit",3,ME,"",24]])
	await frames(6)
	check(pieces.get(probe.Kind.SHIELD,[]).size()==1,"Parry crest missing or duplicated")
	check(pieces.get(probe.Kind.STAR,[]).size()==1,"Parry masked a second attacker or doubled its own hit")
	check([probe.BLUE,6] in pieces.get(probe.Kind.METAL,[]),"Second weapon lost its color")
	pieces.clear()
	controls.options.particles = false
	feel.guarded(hero,second,3,false,false,"guard_cut_t6")
	feel.guarded(hero,second,3,false,true,"guard_cut_t6")
	check(pieces.size()==1 and pieces.get(probe.Kind.SHIELD,[]).size()==2,"Block feedback with particles disabled")
	if pieces.has(probe.Kind.SHIELD) and pieces[probe.Kind.SHIELD].size()==2:
		check(pieces[probe.Kind.SHIELD][0][1]==0 and pieces[probe.Kind.SHIELD][1][1]==-1,"Break used intact shield")
	controls.options.particles = enabled
	feel.fx = original
	probe.queue_free()
	await frames(90)

# TCP can stall after the windup while Godot keeps advancing animations.
func stalled_pvp_swing() -> void:
	await fresh()
	var peer = stage._hero(2,Vector3(1,0,1),"arming_sword")
	await frames(5)
	stage.cast(2,-ME,"guard_cut_t3",0,[26],.35)
	for i in 35:
		await physics_frame
		if peer._buffered_rate > 0.: break
	check(peer._buffered_rate > 0.,"Melee did not buffer before contact")
	stage.set_physics_process(false)
	var paused: float = peer.attack_progress()
	await frames(16)
	check(is_equal_approx(peer.attack_progress(),paused) and paused < peer.impact_phase(),"Sword ran through a stalled impact")
	stage.set_physics_process(true)
	await frames(50)
	check(not peer._attacking and peer._ap.speed_scale > 0.,"Follow-through stuck after stalled contact")

# ---- one hit -------------------------------------------------------------
func reactions() -> void:
	for species in ["wolf","road_breaker","golem1","ossivar"]:
		var mob: PopulationActor = await fresh(species)
		var spot := mob.global_transform
		var stand := hero.global_position
		var rig := mob.flinch.get_skeleton()
		var overlays := {}
		for part in mob._model.find_children("*","MeshInstance3D",true,false): overlays[part] = part.material_overlay
		var hit := {"push":0.,"flash":false,"swell":0.,"stopped":0,"kick":0.,"before":false}
		var root_bone: int = rig.get_parentless_bones()[0]
		var watch := func():
			if not mob.flinch.shove.is_zero_approx():
				hit.push = maxf(hit.push,mob.flinch.shove.length())
		rig.skeleton_updated.connect(watch)
		stage.strike("skill","longsword")
		for i in 150:
			await process_frame
			var landed: bool = not combat.hud.numbers.is_empty()
			if feel.flashes.has(mob):
				hit.flash = true
				hit.before = hit.before or not landed
			hit.swell = maxf(hit.swell,hero._swell)
			hit.stopped += int(hero._attacking and hero._ap.speed_scale==0 and landed)
			hit.kick = maxf(hit.kick,stage.kick.offset.length())
			check(mob.global_transform.is_equal_approx(spot),species+" moved for real")
			check(hero.global_position.is_equal_approx(stand),"Attacker moved for real")
		check(hit.flash and not hit.before,species+" flash missing or early")
		check(hit.push > .1 and hit.push < .25,"%s pushed %.3f m"%[species,hit.push])
		check(hit.swell > .18,"Weapon did not grow")
		check(hit.stopped >= 1 and hit.stopped <= 5,"Hit-stop lasted %d frames"%hit.stopped)
		check(hit.kick > .05 and hit.kick < .21,"Camera moved %.3f m"%hit.kick)
		# Everything is back at rest.
		check(not mob.flinch.active and mob.flinch.shove==Vector3.ZERO and mob.flinch.held.is_empty(),species+" flinch stuck")
		check(feel.flashes.is_empty() and stage.kick.offset==Vector3.ZERO,"Flash or camera stuck")
		check(hero._ap.speed_scale > 0 and hero._swell==0. and hero._weapon.scale.is_equal_approx(hero._weapon_rest),"Hero stuck in a swing")
		for part in overlays: check(part.material_overlay==overlays[part],species+" overlay not restored")
		check(root_bone >= 0,"No root bone")

# ---- many attackers, chests ----------------------------------------------
func crowding() -> void:
	var Tuning = load("res://scripts/combat_tuning.gd")
	var mob: PopulationActor = await fresh()
	var spot := mob.global_transform
	for round in 20:
		for from in 8:
			feel.landed(hero,mob,30+from,"",false,from)
			mob.flinch.strike(Vector3.FORWARD.rotated(Vector3.UP,from),1.4,.2,.06)
		check(mob.flinch.shove.length() <= Tuning.push_limit+.001,"Pushes pile up")
		await frames(2)
	check(combat.hud.numbers.size() <= combat.hud.MAX_NUMBERS,"Unlimited numbers")
	await frames(90)
	check(mob.global_transform.is_equal_approx(spot) and not mob.flinch.active,"No rest after rapid hits")
	var chest: Node3D = null
	for key: String in stage._roster():
		if key.begins_with("chest_"):
			chest = await fresh(key)
			break
	if not chest:
		chest = PopulationActor.new()
		chest.configure({"key":"chest_wood"})
		stage.add_child(chest)
		chest.set_physics_process(false)
	combat.hud.numbers.clear()
	check(chest.chest and chest.flinch==null,"Chest can flinch")
	feel.landed(hero,chest,50,"",true)
	check(not feel.flashes.has(chest) and combat.hud.numbers.is_empty(),"Chest reacted to damage")
	if not chest.has_meta("server_id"): chest.queue_free()

# ---- deaths and despawns in the middle of an effect ----------------------
func despawns() -> void:
	for delay in [0,1,3,8]:
		var mob: PopulationActor = await fresh()
		feel.landed(hero,mob,200,"",true)
		mob.flinch.strike(Vector3.FORWARD,1.4,.2,.06)
		feel.flash(mob,"crit")
		check(feel.flashes.size()==1,"No flash to interrupt")
		combat.target = null
		stage.heroes[ME].target = 0
		await frames(delay+8)
		feel.landed(hero,mob,200,"",true)
		await frames(delay)
		mob.free()
		stage.net.monsters.actors.clear()
		stage.monsters.clear()
		await frames(20)
		check(feel.flashes.is_empty(),"Flash outlived its body")
	# A source that is gone still hurts.
	var victim: PopulationActor = await fresh()
	var gone := Node3D.new()
	stage.add_child(gone)
	gone.free()
	feel.landed(null,victim,20,"",false)
	# A killing blow flashes, but never makes a corpse flinch.
	victim.health = 0
	feel.landed(hero,victim,20,"",true)
	check(not victim.flinch.active,"Corpse flinched")
	# A hero who falls during hit-stop is released.
	stage.clear()
	await frames(3)
	hero.play_attack("",.4)
	hero.scale_attack_to_impact(.4)
	await frames(10)
	hero.hold_pose(.06)
	hero.stop_skill()
	await frames(10)
	check(hero._ap.speed_scale > 0,"Cancelled swing left the hero frozen")

# ---- the blade meets the target on the damage frame ----------------------
func contacts() -> void:
	for weapon in ["arming_sword","longsword","scythe","long_spear"]:
		await fresh()
		hero.equip_item("main_hand",weapon,3)
		await frames(3)
		hero.play_attack("")
		var seconds := .4
		hero.scale_attack_to_impact(seconds)
		var best := 180.
		var began := Engine.get_process_frames()
		while hero._attacking and Engine.get_process_frames()-began < 200:
			await hero._sk.skeleton_updated
			if absf(hero.attack_progress()-hero.impact_phase()) < .035:
				var tip: Vector3 = hero._holder.global_transform.orthonormalized()*hero._trail._local_tip-hero.global_position
				best = minf(best,rad_to_deg(tip.slide(Vector3.UP).angle_to(hero._pivot.global_basis.z.slide(Vector3.UP))))
			await process_frame
		var total := (Engine.get_process_frames()-began)/60.
		check(best < 50,"%s points %d degrees off at contact"%[weapon,best])
		check(total < seconds*2.2+.1,"%s swing takes %.2f s"%[weapon,total])

# ---- shields -------------------------------------------------------------
func defence() -> void:
	for kind in ["parry","barrier","bulwark"]:
		var mob: PopulationActor = await fresh()
		combat.hud.numbers.clear()
		stage.guard(kind)
		var layer: String = "guard" if kind=="parry" else "ward"
		stage.maul(stage.mob(),ME,60,.9)
		var seen := false
		var words := []
		for i in 80:
			await process_frame
			seen = seen or combat._fx(hero).layers.has(layer)
			for entry in combat.hud.numbers:
				if entry.text and entry.text not in words: words.append(entry.text)
		check(seen,kind+" has no standing effect")
		check(words==[{"parry":"PARRY","barrier":"Blocked","bulwark":"Shield broken"}[kind]],"%s said %s"%[kind,words])
		check(is_instance_valid(mob),"Attacker vanished")
		await frames(60)

# ---- the player's settings -----------------------------------------------
func options() -> void:
	var controls = root.get_node("Controls")
	var saved: Dictionary = controls.options.duplicate()
	controls.options.hit_flash = false
	controls.options.camera_shake = false
	controls.options.particles = false
	var mob: PopulationActor = await fresh()
	feel.landed(hero,mob,200,"",true)
	feel.flash(mob,"crit")
	stage.kick.push(Vector3.RIGHT,1.)
	check(feel.flashes.is_empty(),"Flash ignores its setting")
	check(stage.kick.offset==Vector3.ZERO,"Camera ignores its setting")
	controls.options = saved
	finished = true
