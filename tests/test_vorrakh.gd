extends SceneTree
## Check the shipped clips and terrain alignment across both cast speeds.

func _initialize() -> void:
	run.call_deferred()

func fail(reason:String) -> void:
	push_error(reason)
	quit(1)

func run() -> void:
	var boss := PopulationActor.new()
	for row in JSON.parse_string(FileAccess.get_file_as_string("res://data/sobioor_monsters.json")).actors:
		if row.key=="vorrakh":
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
	for joint in ["Cranium","Mandible","Maxilla","Solar vortex","PennantMid.L","PennantTip.R","Coil5"]:
		if rig.find_bone(joint)<0:
			return fail("Missing "+joint)
	for enraged in [false,true]:
		boss.health = boss.base_health/2 if enraged else boss.base_health
		for big in [false,true]:
			var wind := (110. if enraged else 155.) + (45. if big else 0.)
			var key := "eclipse_nova" if big else "vorrakh"
			var clip := "Nova" if big else "Attack"
			var peak := 2. if big else 46./30.
			hero.position = Vector3(1.,-.42,3.)
			fx.begin(10,10+wind,hero,key,6.62)
			var spell = fx.spell_fx
			for i in 7:
				boss._player.advance(.02)
			fx.sample(10+wind*.24)
			var low := rig.get_bone_global_pose(spell.socket).origin
			fx.sample(10+wind*.58)
			var high := rig.get_bone_global_pose(spell.socket).origin
			if big and (high.y-low.y<4. or not spell.streams.visible):
				return fail("Nova missing dive, rear or heat streams")
			if not big and (absf(high.x)<1. or spell.streams.visible):
				return fail("Solar Maw missing lateral draw")
			var pitch:float = (200. if big else 155.)/wind
			if not spell.charging or not is_equal_approx(spell.intake.pitch_scale,pitch):
				return fail(key+" audio timing")
			fx.sample(10+wind*.82)
			if boss._player.current_animation!=clip or absf(boss._player.current_animation_position-peak*.82)>.001:
				return fail(key+" late windup")
			if not spell.sun.visible or spell.corona.get_shader_parameter("eclipse")!=big or spell.fangs.visible_instance_count!=(16 if big else 6):
				return fail(key+" casting visuals")
			if not is_equal_approx(fx.seal.scale.x,6.62 if big else 1.24):
				return fail(key+" wrong radius")
			if fx.used>fx.pieces.instance_count or spell.field.get_shader_parameter("age")!=-1.:
				return fail(key+" cast did not reset")
			if big:
				hero.position = Vector3(-3.,.14,-1.)
				fx.sample(10+wind*.89)
				if not fx.seal.global_basis.x.is_equal_approx(Vector3.RIGHT*6.62):
					return fail("Rotating warning on target change")
				for foot:Vector3 in spell.circle.bases:
					if absf(foot.y+tan(dune.rotation.x)*foot.z-.07)>.01:
						return fail("Fang off slope")
			fx.stop_cast()
			if spell.charging or spell.is_visible_in_tree() or boss._player.current_animation==clip:
				return fail(key+" cancelled cast")
			# A fresh observer may see the impact without a cast packet.
			fx.release(700,hero,key)
			fx.sample(700)
			if not is_equal_approx(fx.start,700.-wind) or not is_equal_approx(boss._player.current_animation_position,peak):
				return fail(key+" missed windup")
			if fx.seal.visible or not spell.scar.visible or not spell.batch.visible:
				return fail("Missing impact")
			var jaw := rig.get_bone_global_pose(spell.socket).origin
			if jaw.z-high.z<2. or jaw.y>4. or spell.streams.visible:
				return fail(key+" missing jaw strike")
			var scar_position:Vector3 = spell.scar.global_position
			if big and not is_equal_approx(fx.seal.scale.x,7.68):
				return fail("Missed nova radius")
			if not big and not spell.sun.position.is_equal_approx(fx.dest):
				return fail("Solar Maw missed victim")
			boss.global_position.x += .2
			fx.sample(723)
			if not scar_position.is_equal_approx(spell.scar.global_position):
				return fail("Scar followed the boss")
			boss.global_position.x -= .2
			if absf(spell.field.get_shader_parameter("age")-.23)>.001 or fx.used>fx.pieces.instance_count:
				return fail(key+" recovery")
			fx.sample(769)
			if fx.visible or boss._player.current_animation==clip:
				return fail(key+" did not settle")
			print("VORRAKH_OK ",clip," wind=",wind," contact=",peak)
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
	if fx.spell_fx.scar.visible:
		return fail("Scorch did not cool")
	print("VORRAKH_OK seal broken and expired")
	dune.free()
	fx.spell_fx.blast.stop()
	boss.free()
	hero.free()
	for i in 30:
		await process_frame
		OS.delay_msec(12)
	quit()
