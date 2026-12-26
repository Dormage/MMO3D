extends SceneTree
## Offline click-to-open inside the real game scene.
##   godot --headless --path . --fixed-fps 60 --script tests/test_chest_click.gd -- --region=island --temporary-bag
var game: Node3D


func _initialize() -> void:
	run.call_deferred()


func fail(text: String) -> void:
	push_error(text)
	quit(1)


func run() -> void:
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	var battle: Node
	for i in 400:
		await physics_frame
		battle = game.combat
		if battle and game.player.is_on_floor() and i>90: break
	if not battle or game.player.network:
		return fail("Expected offline combat")
	var player: CharacterBody3D = game.player
	var spot := Vector3.INF
	for i in 24:
		var goal: Vector3 = game.nav.closest(player.global_position+Vector3.BACK.rotated(Vector3.UP,i*TAU/24)*5.)
		if goal.distance_to(player.global_position)>4. and battle._clear_sight(player.global_position,goal) and game.nav.path(player.global_position,goal).size()>1:
			spot = goal
			break
	if not spot.is_finite():
		return fail("No open ground near the player")
	var roster: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/chest_monsters.json"))
	var actor := PopulationActor.new()
	actor.configure(roster.actors[4])
	actor.respawn_seconds = 12.
	actor.add_to_group("island_enemies")
	actor.position = spot
	game.add_child(actor)
	for i in 30: await physics_frame
	battle.click(battle.camera.unproject_position(actor.global_position+Vector3.UP*.4))
	if battle.target!=actor:
		return fail("One click must be enough to open a chest")
	for i in 400:
		await physics_frame
		if actor._dead: break
	if not actor._dead:
		return fail("The chest did not open: "+battle.hud.message)
	if player._attacking or battle.target or battle.selection():
		return fail("The hero attacked the chest")
	while actor.chest.age<actor.chest.burst_at()+1.2:
		await physics_frame
	if not battle.drops.any(func(drop): return is_instance_valid(drop) and drop.visible and drop.global_position.distance_to(spot)<2.):
		return fail("No loot on the ground")
	for i in 900:
		await physics_frame
		if actor.targetable(): break
	if not actor.targetable() or actor._player.current_animation!="Idle" or actor.chest.fx:
		return fail("The chest did not come back closed")
	print("CHEST_CLICK_OK")
	quit()
