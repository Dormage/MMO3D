extends SceneTree
## --headless --fixed-fps 60 --script tests/test_azure_storm.gd -- --region=pines --temporary-bag
## Repeat with --region=island to exercise the other set of terrain and tree meshes.
var failures := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, reason: String) -> void:
	if not ok:
		failures += 1
		push_error(reason)

func run() -> void:
	var game: Node = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	while not game.links_ready:
		await process_frame
	var grid := get_first_node_in_group("azure_surfaces")
	var dragons := get_nodes_in_group("island_enemies").filter(func(a): return a.species=="azure_dragon")
	if not grid or dragons.is_empty() or grid.terrain.is_empty() or grid.trees.is_empty():
		push_error("Missing dragon, terrain or trees")
		quit(1)
		return
	var boss: PopulationActor = dragons[0]
	boss.set_physics_process(false)
	boss._model_sleeping = false
	boss._dragon_stride(1.1,.1)
	check(boss._player.current_animation == "Walk", "Expected planted walk")
	boss._dragon_stride(2.24,.5)
	check(boss._player.current_animation == "Run" and absf(boss._player.speed_scale-.8)<.01, "Chase gait out of sync")
	game.player.global_position = boss.global_position + Vector3.BACK*4.
	var strike = boss.strike
	strike.begin(100,320,game.player,"tempest_break",7.52)
	strike.sample(228)
	var fx = strike.spell_fx
	check(fx.charging and fx.bolts.visible_instance_count>0, "Missing charge")
	strike.stop_cast()
	check(not fx.charging and not fx.charge.playing and grid.discharge.z==0., "Cancelled cast leaked audio or current")
	# The release can arrive without a prior windup, or once per victim.
	strike.release(540,game.player,"tempest_break")
	strike.sample(540)
	check(strike.start==320 and strike.landed and fx.thunder.playing, "Late release missed the impact")
	check(absf(grid.discharge.z-7.52*1.95)<.01, "Wrong aftershock size")
	grid._process(.96)
	strike.release(540,game.player,"tempest_break")
	check(grid.discharge.w>.95, "Duplicate hit restarted the shock")
	strike.sample(621)
	print("AZURE ",game.map.region.region_id," position=",boss.global_position," conductors=",grid.conductors.size())
	check(not strike.visible and grid.forks.multimesh.visible_instance_count>0, "No arcs after recovery")
	check(grid.trees[0].next_pass==grid.coating and grid.terrain[0].get_shader_parameter("discharge")==grid.discharge, "Missing tree or ground response")
	grid._process(3.)
	check(not grid.is_processing() and grid.forks.multimesh.visible_instance_count==0, "Arcs did not dissipate")
	check(grid.trees[0].next_pass==null and grid.terrain[0].get_shader_parameter("discharge")==Vector4.ZERO, "Materials were not restored")
	strike.begin(700,800,game.player,"azure_dragon")
	strike.sample(750)
	strike.release(800,game.player,"azure_dragon")
	check(absf(grid.discharge.z-5.2)<.01 and not fx.charging, "Breath should leave a smaller charge")
	for audio in root.find_children("*","AudioStreamPlayer3D",true,false)+root.find_children("*","AudioStreamPlayer",true,false):
		audio.stop()
	unload_current_scene()
	for i in 30:
		await process_frame
		OS.delay_msec(12)
	print("AZURE_STORM failures=",failures)
	quit(int(failures>0))
