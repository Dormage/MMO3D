extends SceneTree
## Check the shipped clips and terrain alignment across both cast speeds.

func _initialize() -> void:
	run.call_deferred()

func fail(reason:String) -> void:
	push_error(reason)
	quit(1)

func run() -> void:
	var boss := PopulationActor.new()
	for row in JSON.parse_string(FileAccess.get_file_as_string("res://data/graveyard_monsters.json")).actors:
		if row.key=="vesperion":
			boss.configure(row)
	root.add_child(boss)
	boss.set_physics_process(false)
	var hero := Node3D.new()
	root.add_child(hero)
	var slope := StaticBody3D.new()
	var surface := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(30.,1.,30.)
	surface.shape = box
	surface.position.y = -.5
	slope.add_child(surface)
	slope.rotation.x = .14
	root.add_child(slope)
	await physics_frame
	var fx = boss.strike
	var rig:Skeleton3D = boss._model.find_children("*","Skeleton3D",true,false)[0]
	for joint in ["Wheel0","Wheel1","Vestment17","Mask","Elbow-1_1","Palm1_0"]:
		if rig.find_bone(joint)<0:
			return fail("Missing "+joint)
	for enraged in [false,true]:
		boss.health = boss.base_health/2 if enraged else boss.base_health
		var wind := 165. if enraged else 215.
		hero.position = Vector3(1.,-.42,3.)
		fx.begin(10,10+wind,hero,"vesperion",6.62)
		fx.sample(10+wind*.82)
		var spell = fx.spell_fx
		if boss._player.current_animation!="Attack" or absf(boss._player.current_animation_position-64./30.*.82)>.001:
			return fail("Requiem late windup")
		if not fx.tolled or absf(fx.bell.pitch_scale*wind-215.)>.001:
			return fail("Requiem audio timing")
		if spell.bells.visible_instance_count!=6 or spell.sockets.has(-1):
			return fail("Missing summoned bell or wrist socket")
		if fx.used>fx.pieces.instance_count or spell.field.get_shader_parameter("age")!=-1.:
			return fail("Requiem cast did not reset")
		# The final modifier must see recoil without interrupting the attack.
		var swords = spell.swords
		boss.flinch.strike(Vector3.BACK,1.)
		await process_frame
		await process_frame
		if not boss.flinch.conductor or not boss.flinch.bending or not swords.active:
			return fail("Missing recoil layer")
		if swords.palms.has(-1) or swords.blades.visible_instance_count!=6 or swords.grips[0].is_zero_approx():
			return fail("Missing blade or unbound grip")
		for i in 6:
			for j in i:
				if swords.grips[i].distance_to(swords.grips[j])<.25:
					return fail("Overlapping grips")
		if boss._player.current_animation!="Attack" or not is_equal_approx(boss._player.current_animation_position,64./30.*.82):
			return fail("Recoil interrupted Requiem")
		boss.flinch.reset()
		hero.position = Vector3(-3.,.14,-1.)
		fx.sample(10+wind*.89)
		if not fx.seal.global_basis.x.is_equal_approx(Vector3.RIGHT*6.62):
			return fail("Rotating warning on target change")
		for foot:Vector3 in spell.circle.bases:
			if absf(foot.y+tan(slope.rotation.x)*foot.z-.07)>.01:
				return fail("Bell off slope")
		fx.stop_cast()
		if spell.is_visible_in_tree() or fx.bell.playing or boss._player.current_animation=="Attack":
			return fail("Requiem cancellation")
		if swords.active or swords.blades.visible_instance_count!=0 or spell.wake.visible:
			return fail("Cancelled cast left a sword or crystals behind")
		# A fresh observer may see the impact without a cast packet.
		fx.release(700,hero,"vesperion")
		fx.sample(700)
		if not is_equal_approx(fx.start,700.-wind) or not is_equal_approx(boss._player.current_animation_position,64./30.):
			return fail("Missed windup timing")
		if not is_equal_approx(fx.seal.scale.x,6.):
			return fail("Reused previous radius")
		for i in 6:
			var foot:Vector3 = spell.circle.bases[i]
			# Headless Godot has no instance transform readback.
			var local_pos:Vector3 = spell.centres[i]
			if DisplayServer.get_name()!="headless":
				local_pos = spell.bells.get_instance_transform(i).origin
			if (spell.global_basis*local_pos).distance_to(foot)>.001:
				return fail("Bell missed its marked landing")
		var wake = spell.wake
		var placement: Transform3D = wake.global_transform
		if not wake.visible or not placement.basis.z.is_equal_approx(hero.position.slide(Vector3.UP).normalized()):
			return fail("Crystal wave missed the target direction")
		if wake.terrain==null or wake.shards.visible_instance_count<1000:
			return fail("Crystal field missing")
		fx.sample(723)
		if absf(spell.field.get_shader_parameter("age")-.23)>.001 or fx.used>fx.pieces.instance_count:
			return fail("Requiem recovery")
		fx.sample(769)
		if fx.visible or boss._player.current_animation=="Attack":
			return fail("Requiem did not settle")
		boss.position.x += 1.
		boss.rotation.y += .7
		await process_frame
		if not wake.visible or not placement.is_equal_approx(wake.global_transform) or wake.age<.23:
			return fail("Crystal wake moved with caster or vanished during recovery")
		boss.position = Vector3.ZERO
		wake.sample(wake.LIFE)
		if wake.visible or wake.is_processing():
			return fail("Crystal wake did not expire")
		print("VESPERION_OK six chimes, wind=",wind," downbeat=",64./30.)
	slope.free()
	boss.free()
	hero.free()
	# Give the audio thread time to retire the final impact voices.
	await create_timer(.2).timeout
	OS.delay_msec(150)
	quit()
