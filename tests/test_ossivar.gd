extends SceneTree
## Exercise the exported rig, interrupted casts, missed windups and rescue.
const Prison := preload("res://scripts/bone_prison.gd")

func _initialize() -> void:
	run.call_deferred()

func fail(reason:String) -> void:
	push_error(reason)
	quit(1)

func run() -> void:
	var boss := PopulationActor.new()
	for row in JSON.parse_string(FileAccess.get_file_as_string("res://data/wetlands_monsters.json")).actors:
		if row.key=="ossivar":
			boss.configure(row)
	root.add_child(boss)
	boss.set_physics_process(false)
	var hero := Node3D.new()
	root.add_child(hero)
	hero.position = Vector3(1.,.2,3.)
	var fx = boss.strike
	var rig:Skeleton3D = boss._model.find_children("*","Skeleton3D",true,false)[0]
	for joint in ["Mask","Phylactery","Chest","Train","Sash-1","Claws1","Forearm-1","Sword","Edge"]:
		if rig.find_bone(joint)<0:
			return fail("Missing "+joint)
	for wind in [165.,125.,230.]:
		var big:bool = wind==230.
		boss.health = boss.base_health*.5 if wind==125. else boss.base_health
		var key := "bone_cathedral" if big else "ossivar"
		var clip := "Nova" if big else "Attack"
		var peak := 2.3 if big else 50./30.
		var count := 12 if big else 6
		var size := 6.62 if big else 1.17
		fx.begin(10,10+wind,hero,key,size)
		boss._player.advance(.1) # Complete the idle-to-attack blend.
		fx.sample(10+wind*.70)
		var spell = fx.spell_fx
		if spell.joint(spell.sword).y<6.2 or spell.joint(spell.edge).y<10.:
			return fail("Sword did not rise above crown")
		if not spell.charge.playing or not is_equal_approx(spell.charge.pitch_scale,(230. if big else 165.)/wind):
			return fail("Wrong charge speed")
		for mat in boss.boss_motion.eyes:
			if mat.get_shader_parameter("pulse").y<.38:
				return fail("Eyes did not brighten")
		fx.sample(10+wind*.82)
		if boss._player.current_animation!=clip or absf(boss._player.current_animation_position-peak*.82)>.001:
			return fail(key+" late windup")
		if not spell.skull.visible or spell.ribs.visible_instance_count!=count or spell.field.get_shader_parameter("cathedral")!=big:
			return fail(key+" casting visuals")
		if not is_equal_approx(fx.seal.scale.x,size):
			return fail(key+" ignored server radius")
		if fx.used>fx.pieces.instance_count or spell.field.get_shader_parameter("age")!=-1.:
			return fail(key+" cast did not reset")
		fx.stop_cast()
		if spell.charge.playing or spell.ribbon.get_surface_count():
			return fail("Cancelled cast left audio or trail")
		if spell.is_visible_in_tree() or boss._player.current_animation==clip:
			return fail(key+" cancelled cast")
		fx.release(700,hero,key)
		fx.sample(700)
		if not spell.blast.playing or not is_equal_approx(fx.start,700.-wind):
			return fail("Missed windup timing or impact sound")
		if not is_equal_approx(fx.contact,peak) or not is_equal_approx(boss._player.current_animation_position,peak):
			return fail(key+" contact")
		if big and (not is_equal_approx(fx.start,470.) or not is_equal_approx(fx.seal.scale.x,8.55)):
			return fail(key+" missed nova")
		if spell.skull.visible or not fx.seal.visible or (not big and not spell.skull.position.is_equal_approx(fx.dest)):
			return fail(key+" missed target")
		if not big:
			var blade: Vector3 = spell.joint(spell.edge)
			if blade.y>1.3 or blade.z<6. or absf(blade.x)>1.:
				return fail("Cut missed target line")
			var prev: float = rig.get_bone_global_pose(rig.find_bone("Root")).basis.get_euler().y
			var turn := 0.
			for i in range(1,33):
				fx.sample(700+i*2)
				var yaw := rig.get_bone_global_pose(rig.find_bone("Root")).basis.get_euler().y
				turn += angle_difference(prev,yaw)
				prev = yaw
				if i==6 and spell.ribbon.get_surface_count()!=1:
					return fail("No sword trail")
			if absf(absf(turn)-TAU)>.14 or boss.global_position!=Vector3.ZERO:
				return fail("Incomplete turn or displaced boss")
		fx.sample(765)
		if absf(spell.field.get_shader_parameter("age")-.65)>.001 or fx.used>fx.pieces.instance_count:
			return fail(key+" recovery")
		fx.sample(769)
		if fx.visible or boss._player.current_animation==clip:
			return fail(key+" did not settle")
		print("OSSIVAR_OK ",clip," wind=",wind," vaults=",count," contact=",peak)
	Prison.show_on(hero,true,.08)
	var cage:MeshInstance3D = hero.get_node("BonePrison")
	if cage.scale.y>=.5:
		return fail("Early lock")
	Prison.show_on(hero,true,4.2)
	if not cage.scale.is_equal_approx(Vector3.ONE) or cage.mesh.get_surface_count()!=1:
		return fail("Late prison")
	Prison.show_on(hero,false)
	if hero.has_node("BonePrison"):
		return fail("Rescue")
	await create_timer(.76).timeout
	if hero.get_child_count()!=0:
		return fail("Lingering debris")
	fx.spell_fx.blast.stop()
	boss.free()
	hero.free()
	for i in 30:
		await process_frame
		OS.delay_msec(12)
	quit()
