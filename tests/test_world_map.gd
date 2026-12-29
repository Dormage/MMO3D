extends SceneTree
## Needs a window: a headless client builds no menus. --shots DIR also saves
## pictures of the map.
var failures := 0
func check(ok: bool, message: String) -> void:
	if not ok:
		failures += 1
		push_error(message)

func _initialize() -> void:
	run.call_deferred()

func key(code: int) -> void:
	var event := InputEventKey.new()
	event.keycode = code
	event.pressed = true
	root.push_input(event)

func run() -> void:
	var args := OS.get_cmdline_user_args()
	var folder: String = args[args.find("--shots")+1] if args.has("--shots") else ""
	if folder:
		root.mode = Window.MODE_WINDOWED
		root.size = Vector2i(1600,900)
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	while not game.links_ready or not game.world_map:
		await physics_frame
	var map = game.world_map
	var chart = load("res://scripts/world_chart.gd")
	check(not map.visible,"Map open at the start")
	var began := Time.get_ticks_msec()
	key(KEY_M)
	print("WORLD_MAP_OPEN ms=",Time.get_ticks_msec()-began)
	await process_frame
	check(map.visible and map.is_in_group("rpg_modal"),"M did not open the map")
	check(chart.ATLAS == load("res://assets/ui/origins/world-map.webp"),"Wrong atlas")
	check(is_equal_approx(chart.ATLAS.get_size().aspect(),chart.WORLD.size.aspect()),"Stretched atlas")
	var picker = load("res://scripts/origin_picker.gd")
	for city in picker.CITIES:
		check(chart.place(city,0,0) == picker.CITIES[city].point,"City pin drifted: "+city)
	for region in root.get_node("RegionState").regions:
		if region.id == "dragon_lair" or region.get("review",false):
			check(not chart.tile(region.id).has_area(),"On the map: "+region.id)
		else:
			check(chart.tile(region.id).has_area() and chart.WORLD.encloses(chart.tile(region.id)),"Not on the map: "+region.id)
	for id in map.portals:
		var gate: Dictionary = map.portals[id]
		if not chart.TILES.has(gate.region):
			continue
		var spot: Vector2 = chart.place(gate.region,gate.position[0],gate.position[2])
		check(chart.tile(gate.region).has_point(spot),"Portal off its region: "+id)
		if not chart.TILES.has(gate.to):
			continue
		var way: Vector2 = chart.tile(gate.to).get_center()-chart.tile(gate.region).get_center()
		var side: Vector2 = {"N":Vector2.UP,"S":Vector2.DOWN,"E":Vector2.RIGHT,"W":Vector2.LEFT}[gate.side]
		if way.normalized().dot(side) < .5:
			print("PORTAL_BENDS ",id)
	check(map._name_at(map._to_view("pines",4.5,88)) == "Portal to Greenmarch","Portal name")
	for id in ["cave2_N","cave2_W","graveyard_S","wetlands_E"]:
		check(map.portals.has(id),"Lantern Deep road missing: "+id)
	var folk: Array = map.folk()
	check(folk.any(func(row): return row[0] == "town"),"No people in the current region")
	var view: Control = map.view
	var before: Vector2 = (view.size*.3-map.corner)/map.zoom
	map.zoom_at(view.size*.3,3.)
	check(((view.size*.3-map.corner)/map.zoom).distance_to(before) < .01,"Zoom drifted")
	map.zoom_at(view.size*.3,.0001)
	check(is_equal_approx(map.zoom,map._least()),"Zoomed out past the world")
	if folder:
		for i in 10: await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(folder+"/map_all.png")
		map.zoom_at(map._to_view("town",0,0),3.2)
		map.corner += view.size*.5-map._to_view("town",0,0)
		map._bound()
		for i in 10: await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(folder+"/map_near.png")
	key(KEY_M)
	await process_frame
	check(not map.visible and not map.is_in_group("rpg_modal"),"M did not close the map")
	key(KEY_M)
	key(KEY_ESCAPE)
	await process_frame
	check(not map.visible,"Esc did not close the map")
	# Keys that belong to game masters.
	var controls = root.get_node("Controls")
	var press := InputEventKey.new()
	press.keycode = KEY_W
	press.physical_keycode = KEY_W
	press.pressed = true
	Input.parse_input_event(press)
	Input.flush_buffered_events()
	controls.gm = false
	check(not controls.held(KEY_W) and game.player.keyboard_heading().is_zero_approx(),"A normal player walks with W")
	controls.gm = true
	check(controls.held(KEY_W) and not game.player.keyboard_heading().is_zero_approx(),"A game master cannot walk with W")
	controls.gm = false
	key(KEY_F)
	check(not game.free_cam,"Free camera open to a normal player")
	controls.gm = true
	key(KEY_F)
	check(game.free_cam,"Free camera closed to a game master")
	controls.gm = false
	check(not game.free_cam,"Free camera kept after losing the role")
	print("WORLD_MAP_TEST_","PASS" if failures == 0 else "FAIL")
	root.get_node("GameAudio").shutdown(mini(failures,1))
