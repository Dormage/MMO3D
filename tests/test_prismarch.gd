extends SceneTree
## --headless --fixed-fps 60 --script tests/test_prismarch.gd -- --region=island --temporary-bag
## Also run on Pines, which uses a different set of terrain and foliage materials.
var failures := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok:bool, reason:String) -> void:
	if not ok:
		failures += 1
		push_error(reason)

func run() -> void:
	var game:Node = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	while not game.links_ready:
		await process_frame
	var grid := get_first_node_in_group("prism_surfaces")
	var blue := get_first_node_in_group("azure_surfaces")
	var boss:PopulationActor = get_nodes_in_group("island_enemies").filter(func(a):return a.species=="prismarch")[0]
	boss.set_physics_process(false)
	boss._model_sleeping = false
	var hero:Node3D = game.player
	hero.global_position = boss.global_position+Vector3.BACK*2.7
	boss._dragon_stride(1.1,.1)
	check(boss._player.current_animation=="Prism/Walk","Missing walk")
	boss._dragon_stride(2.24,.5)
	check(boss._player.current_animation=="Prism/Run" and absf(boss._player.speed_scale-.8)<.01,"Unpaced run")
	var strike = boss.strike
	strike.begin(100,310,hero,"faultline_crown",6.28)
	var fx = strike.spell_fx
	for frame in 15:
		boss._player.advance(1./60.)
	strike.sample(256)
	var lifted:Vector3 = fx.joint(fx.hands[0])
	strike.sample(271)
	var held:Vector3 = fx.joint(fx.hands[0])
	strike.sample(299)
	var falling:Vector3 = fx.joint(fx.hands[0])
	check(held.y>4.,"Windup did not lift the fists over the shoulders "+str(held))
	strike.stop_cast()
	check(not fx.echo.visible and grid.discharge.z==0.,"Cancelled cast discharged")
	# Impact received without windup. Both fists must land on the same tick.
	strike.release(540,hero,"faultline_crown")
	strike.sample(540)
	for hand in fx.hands:
		var point:Vector3 = fx.joint(hand)
		check(point.y<.72 and point.z>1.3,"Bad slam contact "+str(point))
		check(falling.distance_to(point)>2.*lifted.distance_to(held),"Slam failed to accelerate")
	var echo = fx.echo
	echo._process(.11)
	var first:int = echo.used
	echo._process(.25)
	check(first>0 and first<echo.used and echo.used==echo.stones.instance_count,"Spiral did not propagate")
	check(echo.bolts.active>0 and grid.discharge.z>strike.nova_range,"No violet arcs or ground surge")
	var space := echo.global_transform as Transform3D
	for i in 12:
		echo._physics_process(.016)
	for site in echo.sites:
		check(Vector2(site.x,site.z).length()<=strike.nova_range,"Spiral outside advertised range")
	grid._process(.82)
	strike.release(540,hero,"faultline_crown")
	strike.sample(610)
	boss.position.x += .4
	check(grid.discharge.w>.8 and echo.global_transform==space and not strike.visible and echo.visible,"Aftershock moved, vanished or restarted")
	blue.energize(boss.global_position,7.)
	grid._process(3.)
	check(grid.terrain[0].get_shader_parameter("prism_discharge")==Vector4.ZERO and grid.trees[0].next_pass==blue.coating,"Azure charge overwritten")
	blue._process(4.)
	check(grid.trees[0].next_pass==null,"Tree pass leaked")
	echo._process(2.)
	check(not echo.visible and not echo.is_processing(),"Spiral did not clear")
	strike.begin(700,820,hero)
	for frame in 15:
		boss._player.advance(1./60.)
	strike.sample(800)
	strike.release(820,hero)
	strike.sample(820)
	for hand in fx.hands:
		var point:Vector3 = fx.joint(hand)
		check(absf(point.x)<.8 and point.z>1.7,"Fists missed the pincer strike "+str(point))
	check(echo.used==49 and echo.origins[3].y>4. and grid.discharge.z==0.,"Wrong back volley")
	echo._process(.57)
	check(echo.bolts.active>0,"No landing sparks")
	echo._process(.72)
	check(not echo.visible,"Shards did not dissipate")
	for audio in root.find_children("*","AudioStreamPlayer3D",true,false)+root.find_children("*","AudioStreamPlayer",true,false):
		audio.stop()
	unload_current_scene()
	for i in 30:
		await process_frame
		OS.delay_msec(12)
	print("PRISMARCH failures=",failures)
	quit(int(failures>0))
