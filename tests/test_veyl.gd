extends SceneTree
## The two cast clocks, wrist ports, coin landings and Blood Contract.

func _initialize() -> void:
	run.call_deferred()

func fail(reason:String) -> void:
	push_error(reason)
	quit(1)

func run() -> void:
	var boss := PopulationActor.new()
	for row in JSON.parse_string(FileAccess.get_file_as_string("res://data/ruins2_monsters.json")).actors:
		if row.key=="veyl":
			boss.configure(row)
	root.add_child(boss)
	boss.set_physics_process(false)
	var hero := Node3D.new()
	root.add_child(hero)
	var fx = boss.strike
	var rig:Skeleton3D = boss._model.find_children("*","Skeleton3D",true,false)[0]
	for joint in ["Lock1","Lock-1","Watch","Head","Plume","Wisp1","Port-1","Port1","Wisp-1","Fob","Train1","Cravat"]:
		if rig.find_bone(joint)<0:
			return fail("Missing "+joint)
	for enraged in [false,true]:
		boss.health = boss.base_health/2 if enraged else boss.base_health
		for big in [false,true]:
			var wind := (110. if enraged else 155.) + (45. if big else 0.)
			var key := "shared_tithe" if big else "veyl"
			var clip := "Nova" if big else "Attack"
			var peak := 2. if big else 46./30.
			hero.position = Vector3(1.,.02,6.)
			fx.begin(10,10+wind,hero,key,6.62)
			var spell = fx.spell_fx
			# Let the idle blend complete before sampling the back draw.
			for step in 7:
				boss._player.advance(.02)
			fx.sample(10+wind*.32)
			if not big:
				for side in 2:
					var grip:Vector3 = spell.joint(spell.ports[side])
					if grip.distance_to(spell.joint(spell.locks[side]))>.6:
						return fail("Hand missed back drum")
			var pitch:float = (200. if big else 155.)/wind
			if not spell.charging or not is_equal_approx(spell.charge.pitch_scale,pitch):
				return fail("Charge sound out of step")
			fx.sample(10+wind*.82)
			if boss._player.current_animation!=clip or absf(boss._player.current_animation_position-peak*.82)>.001:
				return fail(key+" late windup")
			if spell.coins.visible_instance_count!=(8 if big else 2) or spell.links.visible_instance_count<=0:
				return fail(key+" incomplete chains")
			if not is_equal_approx(fx.seal.scale.x,6.62 if big else 1.24):
				return fail(key+" wrong radius")
			if fx.used>fx.pieces.instance_count or spell.field.get_shader_parameter("age")!=-1.:
				return fail(key+" cast did not reset")
			fx.stop_cast()
			if spell.charging or spell.links.visible_instance_count or spell.coins.visible_instance_count:
				return fail("Cancelled cast left links or sound")
			if spell.is_visible_in_tree() or boss._player.current_animation==clip:
				return fail(key+" cancelled cast")
			# Recovery from a missing windup must disregard the last custom radius.
			hero.position = Vector3(-3.,.21,-1.)
			fx.release(700,hero,key)
			fx.sample(700)
			if not is_equal_approx(fx.start,700.-wind) or not is_equal_approx(boss._player.current_animation_position,peak):
				return fail(key+" missed windup")
			if big:
				if not fx.seal.global_basis.x.is_equal_approx(Vector3.RIGHT*7.68):
					return fail("Rotating or stale tithe mark")
				for i in 8:
					var foot:Vector3 = spell.circle.bases[i]+Vector3.UP*.15
					if not foot.is_equal_approx(spell.global_basis*spell.points[i]):
						return fail("Coin off its mark")
			elif spell.links.visible_instance_count<2:
				return fail("Missing strike chains")
			elif spell.points[0].x<2. or spell.points[1].x> -2. or spell.points[0].z<=fx.dest.z:
				return fail("Weights did not cross the target")
			elif spell.joint(spell.ports[0]).x<=0 or spell.joint(spell.ports[1]).x>=0:
				return fail("Lower arms did not cross on contact")
			fx.sample(723)
			if absf(spell.field.get_shader_parameter("age")-.23)>.001 or fx.used>fx.pieces.instance_count:
				return fail(key+" recovery")
			fx.sample(754)
			if not big and (spell.links.visible_instance_count or spell.coins.visible_instance_count):
				return fail("Weapons persisted after follow-through")
			fx.sample(769)
			if fx.visible or boss._player.current_animation==clip:
				return fail(key+" did not settle")
			print("VEYL_OK ",clip," wind=",wind," contact=",peak)
	for restored in [false,true]:
		fx.sun_seal(true)
		fx.contract_holder(hero)
		await create_timer(.41).timeout
		fx.sun_seal(true,false,.25)
		var mat:ShaderMaterial = fx.ward.material_override
		if not fx.ward.visible or mat.get_shader_parameter("remaining")!=.25 or fx.tether.remaining!=.25:
			return fail("Contract countdown")
		var clasp:Vector3 = rig.to_global(rig.get_bone_global_pose(rig.find_bone("Watch")).origin)
		if not fx.tether.global_position.is_equal_approx(clasp) or not fx.tether.visible:
			return fail("Broken watch attachment")
		fx.sun_seal(false,restored)
		fx.contract_holder(null)
		await create_timer(.43).timeout
		if fx.ward.visible or fx.tether.visible or fx.tether.is_processing() or (mat.get_shader_parameter("fracture")>.99)==restored:
			return fail("Contract cleanup")
	print("VEYL_OK contract voided and expired")
	fx.spell_fx.blast.stop()
	boss.free()
	hero.free()
	for i in 30:
		await process_frame
		OS.delay_msec(12)
	quit()
