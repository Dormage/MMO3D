extends "res://tests/test_online_boss.gd"
## CityFixture graveyard --targeting with one crystal serpent.
func run() -> void:
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.8).timeout
	first = game.player.network
	if not await login(first,"graveyard0"):
		return fail("Login")
	for i in 300:
		await physics_frame
		if first.monsters.actors.size()==1:
			break
	await create_timer(.4).timeout
	var mob = first.monsters.actors.values()[0]
	var origin: Vector3 = game.player.global_position
	var goal := origin + Vector3.LEFT*6
	game.player.move_to(goal)
	game.preview_interaction(goal)
	for i in 180:
		await physics_frame
		if origin.distance_to(game.player.global_position)>1:
			break
	var point = game.camera.unproject_position(mob.global_position+Vector3.UP*.65)
	print("Redirect ",game.player.global_position," to ",mob.global_position," ",point)
	if not game.player.walking_route() or game.combat.enemy_at(point)!=mob:
		return fail("Expected visible monster during manual walk")
	var hp = mob.health
	for down in [true,false]:
		var click := InputEventMouseButton.new()
		click.position = point
		click.global_position = point
		click.button_index = MOUSE_BUTTON_LEFT
		click.pressed = down
		root.push_input(click,true)
	if not game._route_active or game._route_path[-1].distance_to(mob.global_position)>1:
		return fail("Expected updated pursuit pins")
	for i in 480:
		await physics_frame
		if mob.health<hp:
			print("PASS monster redirected and damaged ",hp," -> ",mob.health)
			for j in 720:
				await physics_frame
				if not is_instance_valid(mob):
					return fail("Missing death presentation")
				if mob._dead:
					break
			if not mob._dead or mob._death_surfaces.is_empty():
				return fail("Expected monster death fade")
			for j in 24:
				await physics_frame
				game.combat.cycle_target()
				if game.combat.selection()==mob or mob.targetable() or mob.health!=0:
					return fail("Dying monster retargeted")
			print("PASS death fade and repeated targeting")
			first.socket.close()
			unload_current_scene()
			await create_timer(.25).timeout
			root.get_node("GameAudio").shutdown(0)
			return
	fail("No attack after redirect")
