extends "res://tests/test_network_movement.gd"
## One real survival run: monsters on the minimap, the held result page, and the leaderboard.
## Run with tests/test_online_survival.py. Set OUT to a folder to save pictures (needs a window).
func shot(name: String) -> void:
	var out := OS.get_environment("OUT")
	if out:
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(out+"/"+name+".png")

func key(code: Key) -> void:
	for down in [true,false]:
		var event := InputEventKey.new()
		event.keycode = code
		event.pressed = down
		root.push_input(event,true)
	await process_frame

func click(button: MouseButton, at := Vector2(500,300)) -> void:
	for down in [true,false]:
		var event := InputEventMouseButton.new()
		event.position = at
		event.button_index = button
		event.pressed = down
		root.push_input(event,true)
	await process_frame

func until(test: Callable, seconds: float) -> bool:
	var end := Time.get_ticks_msec()+int(seconds*1000)
	while Time.get_ticks_msec()<end:
		if test.call(): return true
		await process_frame
	return false

func run() -> void:
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(1.).timeout
	var client = game.player.network
	if not await register(client): return fail("Login")
	var arena = client.arena
	var town = game.town_services
	if not await until(func(): return town.approaches.has(118),10.): return fail("No arena manager on this server")
	client.move_to(town.approaches[118])
	if not await until(func(): return town._near(118),20.): return fail("Desk unreachable %s from %s" % [town.approaches[118],game.player.global_position])
	town._open(118)
	if not await until(func(): return arena.dialog.visible,3.): return fail("Desk menu")
	await shot("menu")
	arena._choose("survival")
	arena.dialog.hide()
	if not await until(func(): return arena.active,5.): return fail("Did not enter")
	var map = game.combat.hud.get_node("Minimap")
	var mobs := func(): return get_nodes_in_group("server_monsters").filter(func(m): return map._alive(m))
	if not await until(func(): return map.region=="arena" and mobs.call().size()==10,5.): return fail("Minimap monsters %d" % mobs.call().size())
	if mobs.call().any(func(m): return absf(m.global_position.x)>26 or absf(m.global_position.z)>26): return fail("Town monster on the arena map")
	await create_timer(1.).timeout
	await shot("fight")
	while arena.survival_result.is_empty() and arena.active:
		var near = mobs.call()
		near.sort_custom(func(a,b): return a.global_position.distance_squared_to(game.player.global_position)<b.global_position.distance_squared_to(game.player.global_position))
		if not near.is_empty():
			if near[0].global_position.distance_to(game.player.global_position)>1.7: client.move_to(near[0].global_position)
			client.combat_intent(0,near[0].get_meta("server_id"))
		await create_timer(.4).timeout
	# The last clicks and keys of the fight must not close the page
	await key(KEY_ENTER)
	await click(MOUSE_BUTTON_LEFT)
	if not arena.dialog.visible: return fail("Closed by the last click of the fight")
	var result: Dictionary = arena.survival_result.duplicate()
	print("RESULT ",result)
	await create_timer(.9).timeout
	await shot("result")
	for code in [KEY_SPACE,KEY_1,KEY_W,KEY_E,KEY_TAB,KEY_Q,KEY_I]:
		await key(code)
		if not arena.dialog.visible or arena.survival_result.is_empty(): return fail("Closed by "+OS.get_keycode_string(code))
	await click(MOUSE_BUTTON_WHEEL_DOWN)
	if not arena.dialog.visible: return fail("Closed by the wheel")
	if not result.has_all(["highest_hit","damage_taken","place"]): return fail("Short statistics")
	if result.damage<=0 or result.highest_hit<=0 or result.highest_hit>result.damage or result.damage_taken<=0: return fail("Implausible statistics")
	await click(MOUSE_BUTTON_LEFT)
	if not arena.dialog.visible: return fail("Closed by a click beside the button")
	if OS.get_environment("CLOSE")=="click":
		var button: Button = arena.dialog.stack.get_child(-1)
		if button.text!="Return to world" or not arena.dialog.scroll.get_global_rect().encloses(button.get_global_rect()): return fail("Return button")
		await click(MOUSE_BUTTON_LEFT,button.get_global_rect().get_center())
	else: await key(KEY_ESCAPE if OS.get_environment("CLOSE")=="escape" else KEY_ENTER)
	if arena.dialog.visible: return fail("Not closed")
	if not await until(func(): return not arena.active,3.): return fail("No return to town")
	await create_timer(.5).timeout
	arena._choose("survival_ranking")
	if not await until(func(): return arena.dialog.visible and "Top 50" in arena.dialog.heading.text,3.): return fail("No leaderboard")
	await create_timer(.3).timeout
	await shot("ranking")
	var icons = arena.dialog.stack.find_children("*","TextureRect",true,false).size()
	if icons==0 and not game.player.equipment.is_empty(): return fail("No gear shown")
	var frame: Rect2 = arena.dialog.window.get_global_rect()
	for part in arena.dialog.stack.get_children():
		if part.get_global_rect().end.x>frame.end.x: return fail("Leaderboard wider than its window")
	arena.dialog.stack.get_child(-1).grab_focus()
	await create_timer(.2).timeout
	await shot("ranking_end")
	await key(KEY_ESCAPE)
	print("SURVIVAL LIVE PASS")
	client.set_physics_process(false)
	client.socket.close()
	root.get_node("GameAudio").music.stop()
	await create_timer(.3).timeout
	quit()
