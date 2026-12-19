extends SceneTree
## Exercise late arrival, interruption and recovery using the shipped rig.
func _initialize() -> void:
	run.call_deferred()

func fail(reason:String) -> void:
	push_error(reason)
	quit(1)

func run() -> void:
	var boss := PopulationActor.new()
	for row in JSON.parse_string(FileAccess.get_file_as_string("res://data/pines_monsters.json")).actors:
		if row.key=="eclipse_seraph":
			boss.configure(row)
	root.add_child(boss)
	boss.set_physics_process(false)
	var hero := Node3D.new()
	root.add_child(hero)
	hero.position = Vector3(1.,.2,3.)
	var fx = boss.strike
	var rig:Skeleton3D = boss._model.find_children("*","Skeleton3D",true,false)[0]
	for joint in ["DayFan","NightFan","Epicycle","Hem","Pennon.R","Pennon.L"]:
		if rig.find_bone(joint)<0:
			return fail("Missing "+joint)
	for big in [false,true]:
		var key := "crown_of_totality" if big else "eclipse_seraph"
		var clip := "Nova" if big else "Attack"
		var peak := 2.4 if big else 1.6
		var wind := 240. if big else 160.
		var count := 12 if big else 3
		var size := 6.62 if big else 1.28
		boss.health = boss.base_health/2 if big else boss.base_health
		fx.begin(10,10+wind,hero,key,size)
		fx.sample(10+wind*.82)
		var spell = fx.spell_fx
		if boss._player.current_animation!=clip or absf(boss._player.current_animation_position-peak*.82)>.001:
			return fail(key+" late windup")
		if spell.sun.visible!=big or spell.blades.visible_instance_count!=count or spell.field.get_shader_parameter("eclipse")!=big:
			return fail(key+" casting visuals")
		if not is_equal_approx(fx.seal.scale.x,size):
			return fail(key+" ignored server radius")
		fx.stop_cast()
		if spell.is_visible_in_tree() or boss._player.current_animation==clip:
			return fail(key+" cancelled cast")
		# A fresh impact received with no preceding windup uses the normal reach.
		fx.release(700,hero,key)
		fx.sample(700)
		if not is_equal_approx(fx.contact,peak) or not is_equal_approx(boss._player.current_animation_position,peak):
			return fail(key+" contact")
		if big and (fx.start!=460 or not is_equal_approx(fx.seal.scale.x,7.53)):
			return fail(key+" missed nova")
		var center:Vector3 = fx.seal.position
		for i in count:
			var raised:Transform3D = spell.blade_pose(i,big,center,fx.seal.scale.x,.8,0.)
			var hit:Transform3D = spell.blade_pose(i,big,center,fx.seal.scale.x,1.,0.)
			if raised.origin.y<center.y+1.6 or not is_equal_approx(hit.origin.y,center.y):
				return fail(key+" blade missed contact")
			if big and not is_equal_approx(hit.origin.distance_to(center),7.53*spell.RING):
				return fail("Blade missed its diamond")
		fx.sample(723)
		if absf(spell.field.get_shader_parameter("age")-.23)>.001 or fx.used>fx.pieces.instance_count:
			return fail(key+" recovery")
		fx.sample(769)
		if fx.visible or boss._player.current_animation==clip:
			return fail(key+" did not settle")
		print("SERAPH_OK ",clip," swords=",count," contact=",peak)
	boss.free()
	hero.free()
	quit()
