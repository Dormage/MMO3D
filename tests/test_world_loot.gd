extends SceneTree
## godot --headless --path . --script tests/test_world_loot.gd -- --temporary-bag
var failures := 0

func _initialize() -> void:
	_run.call_deferred()

func _check(ok: bool, label: String) -> void:
	if not ok:
		push_error(label)
		failures += 1

func _key(code: Key, down: bool) -> void:
	var event := InputEventKey.new()
	event.keycode = code
	event.pressed = down
	Input.parse_input_event(event)
	await process_frame
	await process_frame

func _run() -> void:
	var inventory = load("res://scripts/inventory_client.gd").new()
	root.add_child(inventory)
	var view = load("res://scripts/world_loot.gd").new()
	view.client = inventory
	root.add_child(view)
	var sword := {"key":"arming_sword","tier":6,"count":1}
	var ore := {"key":"ore","tier":2,"count":7}
	var drops := {1:{"items":[ore,sword],"gold":23,"pos":Vector3.ZERO},
			2:{"items":[],"gold":17,"pos":Vector3.RIGHT}}
	inventory.receive_world(drops,[1])
	var marker: Node3D = view.markers[1]
	var lines: Array = marker.get_meta("loot_lines")
	_check(lines.size()==3 and lines[0][0].ends_with("×7") and lines[2][0]=="23 gold","Mixed bag contents")
	_check(lines[0][1]==inventory.catalog.COLORS[1] and lines[1][1]==inventory.catalog.COLORS[5],"Independent tiers")
	_check(marker.get_node("Pouch").mesh.get_faces().size()>600,"Missing pouch geometry")
	_check(view.markers[2].get_meta("loot_lines")[0][0]=="17 gold","Gold only")
	await _key(KEY_SHIFT,true)
	_check(not view.showing_contents and marker.get_node("Caption").visible,"Shift reserved")
	await _key(KEY_SHIFT,false)
	await _key(KEY_ALT,true)
	_check(view.showing_contents and not marker.get_node("Caption").visible,"Hold to reveal")
	drops[1].items = [ore]
	drops[1].gold = 0
	inventory.receive_world(drops,[1])
	_check(view.markers[1]==marker and marker.get_meta("loot_lines").size()==1,"Partial pickup")
	await _key(KEY_ALT,false)
	_check(not view.showing_contents and marker.get_node("Caption").visible,"Release to restore")
	inventory.receive_world({},[])
	await process_frame
	_check(view.drops.is_empty() and not is_instance_valid(marker),"Pickup cleanup")
	print("WORLD_LOOT failures=",failures)
	quit(int(failures>0))
