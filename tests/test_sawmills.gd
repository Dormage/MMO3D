extends SceneTree
## --script tests/test_sawmills.gd -- --temporary-bag
const Goods := preload("res://scripts/town_goods.gd")
var failures := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, reason: String) -> void:
	if not ok:
		push_error(reason)
		failures += 1

func run() -> void:
	if not OS.get_cmdline_user_args().has("--temporary-bag"):
		quit(1)
		return
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 300:
		await physics_frame
		if game.links_ready and game.equipment_panel and NavigationServer3D.map_get_iteration_id(game.nav.map_rid())>0:
			break
		OS.delay_msec(3)
	var town = game.town_services
	await workshop(game,town.mill,Goods.SAWMILL)
	await workshop(game,town.smelter,Goods.FURNACE)
	await workshop(game,town.extractor,Goods.ESSENCE)
	print("REFINING failures=",failures)
	root.get_node("GameAudio").shutdown(1 if failures else 0)

func workshop(game, panel, recipe: Dictionary) -> void:
	var town = game.town_services
	var client = panel.client
	var local = client.local
	var d: Dictionary = local.state.duplicate(true)
	d.gold = 0
	# Reserve space for all six-grade rolls in this disposable bag.
	for slot in range(16):
		d.slots.erase(str(slot))
	check(local._store(d.slots,local._mint(d,recipe.input,1,3)),"Fit input")
	check(local._commit(d)=="","Seed refining materials")
	client.receive_snapshot(local.state)
	check(client.trade({"action":recipe.action,"rev":d.rev,"station":recipe.first})!="","Remote access")
	for id in range(recipe.first,recipe.first+3):
		var body: StaticBody3D = town.bodies[id]
		var point: Vector3 = body.global_position+body.global_basis.z*(1.30 if id >= Goods.EXTRACTOR else 1.72)
		var path = game.nav.path(game.player.global_position,game.nav.closest(point))
		check(game.player.move_along(path),"Path to station %d" % id)
		for frame in 1500:
			await physics_frame
			if town._near(id):
				break
		check(town._near(id),"Reach station %d" % id)
		town._open(id)
		check(panel.visible and panel.station==id and panel.quantities.size()==6,"Six grades")
		var rev: int = client.snapshot.rev
		panel.refine()
		panel.refine()
		await create_timer(2.15).timeout
		check(client.snapshot.rev==rev+1 and not panel.busy,"One charge per press: "+panel.status.text)
		check(Goods.count(client.snapshot.slots,recipe.input)==recipe.first+2-id,"Raw material cost")
		check(client.snapshot.gold==0,"Gold cost")
		if not client.snapshot.has(recipe.result):
			return
		for i in 6:
			check(panel.quantities[i].text=="×%d" % client.snapshot[recipe.result][i],"Displayed yield")
			check(is_equal_approx(panel.icons[i+1].modulate.a,1.0 if client.snapshot[recipe.result][i] else .3),"Yield visibility")
		panel.cancel()
