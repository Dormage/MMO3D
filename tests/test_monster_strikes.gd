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
			var before: int = fx.used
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
			if before==0 or fx.used<20 or fx.used>fx.pieces.instance_count:
				fail(entry.key+" particles")
				return
			print("ATTACK ",entry.key," ",fx.move[0]," charge=",before," impact=",fx.used)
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
