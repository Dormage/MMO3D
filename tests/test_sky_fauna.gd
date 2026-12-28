extends SceneTree
## --headless --fixed-fps 60 --script tests/test_sky_fauna.gd -- --region=island --temporary-bag
const SPECIES := ["cloudhart","vesper_owl","spire_drake","tideclaw","aurora_ray"]

const DESERT := ["sun_scarab","opal_cobra","sirocco","glass_stinger","maw_of_dust"]

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var game := load("res://game.tscn").instantiate() as Node
	root.add_child(game)
	current_scene = game
	for i in 400:
		await physics_frame
		if i>100 and NavigationServer3D.map_get_iteration_id(game.nav.map_rid())>0:
			break
	var species := DESERT if OS.get_cmdline_user_args().has("--region=desert") else SPECIES
	var counts := {}
	var target := Node3D.new()
	game.add_child(target)
	for mob: PopulationActor in get_nodes_in_group("island_enemies"):
		if mob.species not in species: continue
		counts[mob.species] = counts.get(mob.species,0)+1
		assert(mob.spawn_pool.size()==8)
		for point: Vector3 in mob.spawn_pool:
			var route: PackedVector3Array = game.nav.path(game.player.global_position,game.nav.closest(point))
			assert(route.size()>1 and route[-1].distance_to(point)<1.,str(point))
		for role in ["idle","walk","run","attack","hit","die"]:
			assert(not mob._clips[role].is_empty(),mob.species+role)
		target.global_position = mob.global_position+Vector3.BACK*1.6
		mob._model_sleeping = false
		mob.strike.begin(0,75,target)
		mob.strike.sample(60)
		assert((mob.strike.spell_fx.drawn() if mob.strike.PACE.has(mob.species) else mob.strike.used)>0)
		mob.strike.release(75,target)
		mob.strike.sample(75)
		assert(mob.strike.landed and absf(mob._player.current_animation_position-mob.strike.contact)<.02)
		mob.strike.sample(76.+mob.strike.recovery*100.)
		assert(not mob.strike.visible)
	print("Fauna ",counts)
	var ok := true
	for key in species:
		ok = ok and counts.get(key)==4
	unload_current_scene()
	OS.delay_msec(350) # Let ambience finish during fixed-step shutdown.
	await process_frame
	quit(0 if ok else 1)
