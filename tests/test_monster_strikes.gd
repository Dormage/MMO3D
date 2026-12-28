extends SceneTree

const AREA_ATTACKS := {
	"orivane":["lantern_corona",6.],
	"prismarch":["faultline_crown",5.], "azure_dragon":["tempest_break",6.],
	"eclipse_seraph":["crown_of_totality",6.], "ossivar":["bone_cathedral",7.],
	"kharoz":["eclipse_nova",6.], "vorrakh":["eclipse_nova",6.],
	"veyl":["shared_tithe",6.], "vesperion":["vesperion",4.25],
	"rimefang":["winters_maw",5.],
}

func _check_area(mob: PopulationActor, hero: Node3D) -> bool:
	var attack: Array = AREA_ATTACKS[mob.species]
	var reach: float = mob.body_radius + attack[1]
	# A live server may tune an item differently from the offline default.
	var cast: Dictionary = {"start": 10, "end": 210, "reach": 6.287}
	cast.key = attack[0]
	if cast.start is not int or not is_equal_approx(cast.reach,6.287):
		return false
	var fx = mob.strike
	var chime := mob.species == "vesperion"
	if mob.frost:
		mob.frost.sample(160,cast)
	else:
		fx.begin(cast.start,cast.end,hero,cast.key,cast.reach)
		fx.sample(160)
		if fx.skill_audio and not chime and not fx.skill_audio.charge.playing:
			return false
		if fx.role != ("attack" if chime else "nova"):
			return false
	var seal = mob.frost.get_child(0) if mob.frost else fx.seal
	if mob.species not in ["prismarch","orivane"]:
		var expected := "Attack" if chime else "Nova"
		if mob._player.current_animation != expected:
			return false
		var surfaces := int({"ossivar":5,"kharoz":3,"veyl":3,"vorrakh":5,"vesperion":5}.get(mob.species,2))
		if mob.boss_motion.accents.size() != surfaces:
			return false
		for mat in mob.boss_motion.accents:
			if mat.get_shader_parameter("pulse").y <= 0.:
				return false
	# Orivane draws the damage boundary at 89% of the warning plane.
	var edge := .89 if mob.species=="orivane" else 1.
	if not is_equal_approx(seal.scale.x*edge,6.287):
		return false
	# Drop an entire windup. A late impact must not reuse the previous reach.
	if mob.frost:
		mob.frost.stop_cast()
		mob.frost.release(490,true)
		mob.frost.sample(495,{})
		mob.frost.stop_cast()
	else:
		fx.stop_cast()
		if fx.skill_audio and fx.skill_audio.charge.playing:
			return false
		fx.release(490,hero,cast.key)
		if fx.skill_audio:
			var sound = fx.skill_audio.blast
			if not sound.playing or fx.skill_audio.charge.playing or not sound.stream.resource_path.ends_with(mob.species+"_"+fx.role+".wav"):
				return false
		fx.sample(495)
		fx.stop_cast()
	var correct := is_equal_approx(seal.scale.x*edge,reach)
	if mob.boss_motion:
		for mat in mob.boss_motion.accents:
			if mat.get_shader_parameter("pulse") != Vector2.ZERO:
				return false
	print("AREA ",mob.species," expected=",reach," radius=",seal.scale.x*edge)
	return correct

## Both shots start at his mouth and arrive on the damage tick, leaving an aura on
## the victim. Only the skill wraps him first and leaves fractals on the ground.
func _check_howl(mob: PopulationActor, hero: Node3D) -> bool:
	var fx = mob.strike
	var show = fx.spell_fx
	for cast in [["auto_attack_great_bow_t2","attack",false],["gbow_confident_shot_t2","charge",true]]:
		show.curse.hide()
		show.storm.hide()
		fx.begin(600,730,hero,cast[0])
		mob._player.play(mob._clips[fx.role],0.,0.) # Skip the blend from idle.
		fx.sample(660)
		var mouth: Vector3 = show._point(show.crown,show.MOUTH)
		if fx.role != cast[1] or show.own.visible != cast[2] or show.ball.position.distance_to(mouth) > .6:
			return false
		fx.sample(729.5)
		if show.ball.position.distance_to(fx.dest) > .25 or show.curse.visible:
			return false
		fx.release(730,hero,cast[0])
		if not show.curse.visible or show.curse.wearer != hero or show.storm.visible != cast[2]:
			return false
		fx.sample(840)
		if fx.visible or show.own.visible or mob._model.position != Vector3.UP*mob.foot_offset:
			return false
	return true

## Her fangs reach the victim on the damage tick. For the skill, light climbs her
## body and the bite leaves lightning on the ground; the plain bite leaves none.
func _check_bite(mob: PopulationActor, hero: Node3D) -> bool:
	var fx = mob.strike
	var show = fx.spell_fx
	for cast in [["poisoned_cut_t2","attack",false],["flurry_t2","charge",true]]:
		fx.begin(600,675,hero,cast[0])
		mob._player.play(mob._clips[fx.role],0.,0.) # Skip the blend from idle.
		fx.sample(630)
		var low: float = show.charge_ink.get_shader_parameter("front") if cast[2] else 0.
		if fx.role != cast[1] or show.glowing.visible != cast[2]:
			return false
		fx.sample(674.9)
		if cast[2] and (low > .8 or show.charge_ink.get_shader_parameter("front") < 1.):
			return false
		if show._point(show.bones[-1],show.FANGS).distance_to(fx.dest) > .75:
			return false
		fx.release(675,hero,cast[0])
		if show.storm.visible != cast[2]:
			return false
		fx.sample(780)
		if fx.visible or show.glowing.visible or mob._model.position != Vector3.UP*mob.foot_offset:
			return false
	return true

## The sword meets the victim on the damage tick; the greatsword's point meets the
## ground there, with both hands on its grip, and leaves its crystals behind.
func _check_blades(mob: PopulationActor, hero: Node3D) -> bool:
	var fx = mob.strike
	var show = fx.spell_fx
	fx.begin(600,685,hero,"reaping_edge_t4")
	mob._player.play(mob._clips[fx.role],0.,0.) # Skip the blend from idle.
	fx.sample(684.9)
	var way: Vector3 = show.sword.body.transform.basis.y
	if fx.role != "attack" or not show.sword.visible or show.great.visible or absf(way.x) > .15 or way.z < .8:
		return false
	fx.release(685,hero,"reaping_edge_t4")
	fx.sample(760)
	if fx.visible or show.sword.visible:
		return false
	fx.begin(900,985,hero,"harvest_t4")
	mob._player.play(mob._clips[fx.role],0.,0.) # Skip the blend from idle.
	fx.sample(984.9)
	var hold: Transform3D = show.great.body.transform
	var tip: Vector3 = hold*Vector3(0,show.great.length,0)
	var spot := Vector3(0,fx.height,show.LAND+show._shift())
	if fx.role != "smash" or show.sword.visible or not show.great.visible or tip.distance_to(spot) > .15:
		return false
	for side in [".L",".R"]:
		if show._joint(show.rig.find_bone("Palm"+side)).distance_to(hold*Vector3(0,-.14,0)) > .25:
			return false
	fx.release(985,hero,"harvest_t4")
	fx.sample(1060)
	return not fx.visible and show.crash.visible

## The ball grows in front of him, leaves before the damage tick and lands on it.
func _check_charge(mob: PopulationActor, hero: Node3D, skill: String, basic: String) -> bool:
	var fx = mob.strike
	fx.begin(600,730,hero,skill)
	fx.sample(640)
	var small: float = fx.spell_fx.ball.scale.x
	fx.sample(695)
	var held: Vector3 = fx.spell_fx.ball.position
	if fx.role != "charge" or mob._player.current_animation != mob._clips.charge or fx.spell_fx.ball.scale.x < small*1.5:
		return false
	fx.sample(727)
	var gap: float = fx.spell_fx.ball.position.distance_to(fx.dest)
	if fx.spell_fx.tail_count != 3 or gap > .2*held.distance_to(fx.dest):
		return false
	fx.release(730,hero,skill)
	fx.sample(840)
	if fx.visible or mob._model.position != Vector3.UP*mob.foot_offset:
		return false
	fx.begin(900,1030,hero,basic)
	fx.sample(1025)
	var shots: MultiMesh = fx.spell_fx.arrows if mob.species=="aurora_ray" else fx.spell_fx.gems
	return fx.role == "attack" and not fx.spell_fx.ball.visible and shots.visible_instance_count == (5 if mob.species=="aurora_ray" else 1)

## Both fists land on the damage tick, and what they leave outlives the swing.
func _check_smash(mob: PopulationActor, hero: Node3D) -> bool:
	var fx = mob.strike
	fx.begin(600,635,hero,"bonk_t5")
	fx.sample(630)
	if fx.role != "smash" or mob._player.current_animation != mob._clips.smash or fx.used == 0:
		return false
	fx.stop_cast()
	if fx.spell_fx.crash.visible: # Interrupted before it landed.
		return false
	fx.begin(700,735,hero,"bonk_t5")
	fx.release(735,hero,"bonk_t5")
	fx.sample(735)
	for hand in fx.spell_fx.fists:
		if fx.spell_fx._joint(hand).y > 1.:
			return false
	fx.sample(735+110)
	if fx.visible or not fx.spell_fx.crash.visible or mob._model.position != Vector3.UP*mob.foot_offset:
		return false
	fx.begin(900,935,hero,"rattle_t5")
	return fx.role == "attack"

## His skill turns the whole model twice, with a hand on the victim at contact,
## and must leave him facing forward however it ends.
func _check_spin(mob: PopulationActor, hero: Node3D) -> bool:
	var fx = mob.strike
	fx.begin(600,635,hero,"bonk_t5")
	fx.sample(630)
	if fx.role != "spin" or mob._player.current_animation != mob._clips.spin or fx.used == 0:
		return false
	fx.stop_cast()
	if mob._model.rotation.y != 0.:
		return false
	fx.begin(700,735,hero,"bonk_t5")
	fx.release(735,hero,"bonk_t5")
	fx.sample(735)
	if absf(mob._model.rotation.y-PI/2.) > .02:
		return false
	fx.sample(735+68)
	if absf(mob._model.rotation.y-2.*TAU) > .02 and absf(mob._model.rotation.y) > .02:
		return false
	fx.sample(735+110)
	if fx.visible or mob._model.rotation.y != 0.:
		return false
	fx.begin(900,935,hero,"rattle_t5")
	return fx.role == "attack"

## Every creature in PACE has a second, stronger attack with its own clip and effects,
## and must be back in place, shown and upright however either one ends.
func _check_moves(mob: PopulationActor, hero: Node3D) -> bool:
	var fx = mob.strike
	var show = fx.spell_fx
	if not show or mob._clips.charge == mob._clips.attack:
		return false
	fx.stop_cast()
	var rest: Transform3D = mob._model.transform
	for clip in ["walk","run","die"]:
		if not mob._player.has_animation(mob._clips[clip]):
			return false
	for cast in [["rattle_t2","attack"],["bonk_t2","charge"]]:
		for cut in [30,70,95,100]:
			fx.begin(600,700,hero,cast[0])
			mob._player.play(mob._clips[fx.role],0.,0.) # Skip the blend from idle.
			if fx.role != cast[1]:
				return false
			for t in range(0,cut,5):
				fx.sample(600+t)
			if cut > 70 and show.drawn() == 0:
				return false
			if cut < 100:
				fx.stop_cast()
			else:
				fx.release(700,hero,cast[0])
				for t in range(0,99,3):
					fx.sample(700+t)
					if t == 15 and show.drawn() < 20:
						return false
				fx.sample(800)
			if fx.visible or not mob._model.visible or not mob._model.transform.is_equal_approx(rest):
				print(mob.species," ",cast[1]," ",cut," ",mob._model.transform," ",rest)
				return false
	return true

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var hero := CharacterBody3D.new()
	root.get_node("GameAudio").hero = hero
	root.add_child(hero)
	hero.position = Vector3(1,0,2)
	preload("res://scripts/bone_prison.gd").show_on(hero,true)
	if not hero.has_node("BonePrison"):
		return fail("Missing prison")
	preload("res://scripts/bone_prison.gd").show_on(hero,false)
	var tested := 0
	for region in ["cave2","island","desert","graveyard","wetlands","ruins2","sobioor"]:
		var roster = JSON.parse_string(FileAccess.get_file_as_string("res://data/"+region+"_monsters.json"))
		for entry in roster.actors:
			if region=="cave2" and entry.key!="orivane":
				continue
			var mob := PopulationActor.new()
			mob.configure(entry)
			root.add_child(mob)
			mob.set_physics_process(false)
			if entry.key in AREA_ATTACKS and not _check_area(mob,hero):
				return fail(entry.key+" incorrect warning or missed windup")
			if entry.key == "rimefang":
				mob.queue_free()
				await process_frame
				continue
			var fx = mob.strike
			if entry.count > 1:
				for role in ["idle","walk","run","attack"]:
					if mob._clips[role] != "Motion/"+role:
						return fail(entry.key+" missing motion "+role)
			if not fx:
				fail(entry.key+" missing animation")
				return
			fx.begin(10,110,hero)
			fx.sample(60)
			if not fx.visible or not (mob._player.current_animation_position>0 and mob._player.current_animation_position<fx.contact):
				fail(entry.key+" late windup")
				return
			fx.stop_cast()
			if fx.visible or mob._player.current_animation==mob._clips.attack:
				fail(entry.key+" interrupted")
				return
			fx.begin(200,300,hero)
			if entry.count > 1:
				fx.sample(280)
				var early := mob._player.current_animation_position
				fx.sample(290)
				var late := mob._player.current_animation_position
				if fx.contact-late <= late-early:
					return fail(entry.key+" missing acceleration")
			fx.sample(295)
			# The effects kit draws mostly meshes, so count those as well as the shards.
			var kit: bool = fx.PACE.has(entry.key)
			var before: int = fx.spell_fx.drawn() if kit else fx.used
			fx.release(300,hero)
			if preload("res://scripts/monster_attack_audio.gd").PAIRS.has(entry.key):
				for layer in ["Contact","Accent"]:
					var voice = mob.get_node_or_null(layer)
					if not voice or not voice.playing:
						return fail(entry.key+" missing contact layer "+layer)
					voice.stop()
				fx.release(300,hero)
				if mob.get_node("Contact").playing:
					return fail(entry.key+" repeated contact")
			fx.sample(300)
			if not fx.landed or absf(mob._player.current_animation_position-fx.contact)>.01:
				fail(entry.key+" contact")
				return
			if fx.skill_audio and not fx.skill_audio.blast.stream.resource_path.ends_with(entry.key+"_attack.wav"):
				return fail("Missing boss attack audio")
			fx.sample(315)
			var after: int = fx.spell_fx.drawn() if kit else fx.used
			if before==0 or after<20 or fx.used>fx.pieces.instance_count:
				fail(entry.key+" particles")
				return
			print("ATTACK ",entry.key," ",fx.move[0]," charge=",before," impact=",after)
			fx.sample(400)
			if fx.visible:
				fail(entry.key+" recovery")
				return
			fx.release(500,hero)
			fx.sample(506)
			if not fx.landed or not fx.visible:
				fail(entry.key+" missed start")
				return
			if entry.key=="orivane":
				fx.begin(510,590,hero)
				fx.release(590,hero)
				if not fx.skill_audio.blast.stream.resource_path.ends_with("orivane_reap.wav"):
					return fail("Missing Orivane reap sound")
			if entry.key=="cindermaw" and not _check_spin(mob,hero):
				return fail("Cindermaw spin")
			if entry.key=="aurora_ray" and not _check_charge(mob,hero,"gbow_confident_shot_t3","auto_attack_great_bow_t3"):
				return fail("aurora_ray charge")
			if entry.key=="glass_stinger" and not _check_charge(mob,hero,"gbow_confident_shot_t2","auto_attack_great_bow_t2"):
				return fail("glass_stinger charge")
			if fx.PACE.has(entry.key) and not _check_moves(mob,hero):
				return fail(entry.key+" moves")
			if entry.key=="aetherling" and not _check_howl(mob,hero):
				return fail("aetherling howl")
			if entry.key=="opal_cobra" and not _check_bite(mob,hero):
				return fail("opal_cobra bite")
			if entry.key=="vampire_countess" and not _check_blades(mob,hero):
				return fail("vampire_countess blades")
			if entry.key in ["golem1","golem2","golem3"] and not _check_smash(mob,hero):
				return fail(entry.key+" smash")
			mob._dead = true
			mob.combat_pose("die",0)
			fx.sample(510)
			if fx.visible or mob._player.current_animation!="Death":
				fail(entry.key+" death")
				return
			mob.queue_free()
			await process_frame
			tested += 1
	hero.queue_free()
	await process_frame
	quit(0 if tested==44 else 1)

func fail(reason: String) -> void:
	push_error(reason)
	quit(1)
