extends SceneTree
## Check the shipped clips and terrain alignment across both cast speeds.

func _initialize() -> void:
	run.call_deferred()

func fail(reason:String) -> void:
	push_error(reason)
	quit(1)

func run() -> void:
	var boss := PopulationActor.new()
	for row in JSON.parse_string(FileAccess.get_file_as_string("res://data/desert_monsters.json")).actors:
		if row.key=="kharoz":
			boss.configure(row)
	root.add_child(boss)
	boss.set_physics_process(false)
	var hero := Node3D.new()
	root.add_child(hero)
	var dune := StaticBody3D.new()
	var surface := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(30.,1.,30.)
	surface.shape = box
	surface.position.y = -.5
	dune.add_child(surface)
	dune.rotation.x = .14
	root.add_child(dune)
	await physics_frame
	var fx = boss.strike
	var rig:Skeleton3D = boss._model.find_children("*","Skeleton3D",true,false)[0]
	for joint in ["Jaw","Muzzle","Dial","Ear1","Flight-1","Elbow1","Talons-1","Kilt1"]:
		if rig.find_bone(joint)<0:
			return fail("Missing "+joint)
	for enraged in [false,true]:
		boss.health = boss.base_health/2 if enraged else boss.base_health
		for big in [false,true]:
			var wind := (110. if enraged else 155.) + (45. if big else 0.)
			var key := "eclipse_nova" if big else "kharoz"
			var clip := "Nova" if big else "Attack"
			var peak := 2. if big else 46./30.
			hero.position = Vector3(1.,-.42,3.)
			fx.begin(10,10+wind,hero,key,6.62)
			fx.sample(10+wind*.82)
			var spell = fx.spell_fx
			if not spell.charging or spell.wind.multimesh.visible_instance_count<=0 or not spell.charge.playing:
				return fail(key+" missing sand or charge")
			if not is_equal_approx(spell.charge.pitch_scale,(200. if big else 155.)/wind):
				return fail(key+" wrong charge duration")
			if boss._player.current_animation!=clip or absf(boss._player.current_animation_position-peak*.82)>.001:
				return fail(key+" late windup")
			if not spell.sun.visible or spell.jet.visible==big or spell.pillars.visible_instance_count!=(12 if big else 0):
				return fail(key+" casting visuals")
			if not is_equal_approx(fx.seal.scale.x,6.62 if big else 1.15):
				return fail(key+" wrong radius")
			if fx.used>fx.pieces.instance_count or spell.field.get_shader_parameter("age")!=-1.:
				return fail(key+" cast did not reset")
			if big:
				hero.position = Vector3(-3.,.14,-1.)
				fx.sample(10+wind*.89)
				if not fx.seal.global_basis.x.is_equal_approx(Vector3.RIGHT*6.62):
					return fail("Rotating warning on target change")
				for foot:Vector3 in spell.bases:
					if absf(foot.y+tan(dune.rotation.x)*foot.z-.07)>.01:
						return fail("Obelisk off slope")
			fx.stop_cast()
			if spell.charging or spell.wind.multimesh.visible_instance_count>0 or spell.charge.playing:
				return fail(key+" windup persisted after cancellation")
			if spell.is_visible_in_tree() or boss._player.current_animation==clip:
				return fail(key+" cancelled cast")
			# A fresh observer may see the impact without a cast packet.
			fx.release(700,hero,key)
			fx.sample(700)
			if not spell.blast.playing or spell.charging:
				return fail(key+" missing impact audio")
			if not is_equal_approx(fx.start,700.-wind) or not is_equal_approx(boss._player.current_animation_position,peak):
				return fail(key+" missed windup")
			if big and not is_equal_approx(fx.seal.scale.x,7.68):
				return fail("Missed nova radius")
			if not big and not spell.sun.position.is_equal_approx(fx.dest):
				return fail("Verdict missed victim")
			fx.sample(723)
			if absf(spell.field.get_shader_parameter("age")-.23)>.001 or fx.used>fx.pieces.instance_count:
				return fail(key+" recovery")
			fx.sample(769)
			if fx.visible or boss._player.current_animation==clip:
				return fail(key+" did not settle")
			print("KHAROZ_OK ",clip," wind=",wind," contact=",peak)
	for restored in [false,true]:
		fx.sun_seal(true)
		await create_timer(.4).timeout
		fx.sun_seal(true,false,.25)
		var mat:ShaderMaterial = fx.ward.material_override
		if not fx.ward.visible or mat.get_shader_parameter("remaining")!=.25 or not fx.ward.scale.is_equal_approx(Vector3.ONE):
			return fail("Sun Seal countdown")
		fx.sun_seal(false,restored)
		await create_timer(.43).timeout
		if fx.ward.visible or (mat.get_shader_parameter("fracture")>.99)==restored:
			return fail("Sun Seal cleanup")
	print("KHAROZ_OK seal broken and expired")
	dune.free()
	fx.spell_fx.blast.stop()
	boss.free()
	hero.free()
	for i in 30:
		await process_frame
		OS.delay_msec(12)
	quit()
