extends SceneTree
## godot --headless --fixed-fps 60 --script tests/test_travel.gd -- --temporary-bag
const Goods := preload("res://scripts/town_goods.gd")
var registry: Node
var original: Dictionary
var failures := 0

func _initialize() -> void:
	_run.call_deferred()

func _ready_at(id: String) -> bool:
	for i in 1800:
		await physics_frame
		if current_scene and current_scene._region_switch_ready() and registry.current_id() == id \
				and NavigationServer3D.map_get_iteration_id(current_scene.nav.map_rid()) > 0 \
				and current_scene.town_services.bodies.has(Goods.PORTAL) \
				and current_scene.nav.closest(current_scene.player.global_position).distance_to(current_scene.player.global_position) < 1.0:
			return true
	push_error("Region not ready: "+id)
	return false

func _visit(destination: String) -> bool:
	for i in 3:
		await process_frame
	var game = current_scene
	var town = game.town_services
	var gate = town.bodies[Goods.PORTAL]
	print("TRAVEL from=",registry.current_id()," spawn=",game.player.global_position," gate=",gate.global_position)
	var input := InputEventMouseButton.new()
	input.position = town.labels[Goods.PORTAL].get_global_rect().get_center()
	input.button_index = MOUSE_BUTTON_LEFT
	input.pressed = true
	if not town.handle(input):
		push_error("Could not select gate")
		return false
	for i in 300:
		await physics_frame
		if town.menu.visible:
			break
	if not town.menu.visible or town.menu.station != Goods.PORTAL:
		push_error("Gate unreachable from "+str(game.player.global_position))
		return false
	for i in town.menu.options.size():
		if town.menu.options[i].id == "travel/"+destination:
			town.menu.choose(i)
			if DisplayServer.get_name() != "headless":
				var loading = registry.splash
				if not loading or not loading.tray.visible or not loading.caption.text.contains(registry.current_name()):
					push_error("Missing travel splash for " + destination)
					return false
				await RenderingServer.frame_post_draw
				if not is_instance_valid(loading) or loading.progress >= 100:
					push_error("Travel did not present an in-progress frame")
					return false
			if not await _ready_at(destination):
				return false
			if registry.splash != null:
				push_error("Travel splash still active after arrival")
				return false
			if original != registry.inventory.snapshot:
				push_error("Travel changed the character snapshot")
				return false
			print("ARRIVED ",destination)
			return true
	push_error("Missing route "+destination)
	return false

func _run() -> void:
	if not OS.get_cmdline_user_args().has("--temporary-bag"):
		quit(1)
		return
	registry = root.get_node("RegionState")
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	if not await _ready_at("town"):
		quit(1)
		return
	var client = registry.inventory
	var fixture: Dictionary = client.snapshot.duplicate(true)
	fixture.gold = 137
	const Quests := preload("res://scripts/quests.gd")
	fixture.quests[Quests.HUNT] = Quests.State.IN_PROGRESS
	if client.local._commit(fixture) != "":
		quit(1)
		return
	client.receive_snapshot(client.local.state)
	original = client.snapshot.duplicate(true)
	for region in registry.regions:
		if region.id == "town":
			continue
		if not await _visit(region.id) or not await _visit("town"):
			failures += 1
			break
	print("TRAVEL failures=",failures)
	quit(1 if failures else 0)
