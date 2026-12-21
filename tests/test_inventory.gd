extends SceneTree
## godot --headless --script tests/test_inventory.gd
const Client := preload("res://scripts/inventory_client.gd")
const Local := preload("res://scripts/local_inventory.gd")
var failures := 0

class TestPlayer extends CharacterBody3D:
	var defeated := false

func _initialize() -> void:
	call_deferred("_run")

func check(ok: bool, label: String) -> void:
	if not ok:
		push_error(label)
		failures += 1

func _run() -> void:
	var bag := Client.new()
	root.add_child(bag)
	var save := "user://bag_test_%d.dat" % Time.get_ticks_usec()
	bag.start(save)
	bag.feedback.connect(func(text): print("REPLY ",text))
	var actor := TestPlayer.new()
	actor.collision_layer = 0
	root.add_child(actor)
	bag.enter_region(actor)
	await physics_frame
	check(bag.local._valid(bag.snapshot),"Starter inventory")
	var origin := bag.snapshot.duplicate(true)
	var online := Client.new()
	root.add_child(online)
	var port := Client.ServerPort.new()
	online.start(save,port)
	check(online.snapshot.is_empty() and online.local == null,"No offline inventory in remote mode")
	port.inventory_received.emit(origin)
	online.equip(online.item_intent("0"))
	check(online.snapshot == origin,"Server stub cannot grant gear")
	var stale := bag.item_intent("0")
	bag.move(stale,"1")
	if bag.snapshot.rev == 0:
		push_error("Cannot commit the first inventory move. Check user directory write access.")
		quit(1)
		return
	check(bag.snapshot.slots["0"].key == "great_bow" and bag.snapshot.slots["1"].key == "round_shield","Swap")
	bag.equip(stale)
	check(bag.snapshot.rev == 1,"Stale drag rejected")
	bag.receive_snapshot(origin)
	check(bag.snapshot.rev == 1,"Stale snapshot ignored")
	bag.equip(bag.item_intent("1"))
	bag.equip(bag.item_intent("0"))
	check(bag.snapshot.slots.off_hand.key == "round_shield","Bow retains shield")
	bag.unequip(bag.item_intent("off_hand"),"1")
	bag.equip(bag.item_intent("1"))
	check(bag.snapshot.slots.has("off_hand"),"Shield accepted with bow")
	bag.unequip(bag.item_intent("off_hand"),"1")
	bag.equip(bag.item_intent("13"))
	bag.equip(bag.item_intent("14"))
	check(bag.snapshot.slots.ring.key == "ashen_oath_ring" and bag.snapshot.slots.ring2.key == "mossbound_ring","Separate rings")
	bag.unequip(bag.item_intent("ring2"),"26")
	check(not bag.snapshot.slots.has("ring2") and bag.snapshot.slots["26"].uid == origin.slots["14"].uid,"Unequip to slot")
	bag.split(bag.item_intent("18"),4)
	check(bag.snapshot.slots["13"].count == 4 and bag.snapshot.slots["18"].count == 5,"Split")
	bag.move(bag.item_intent("13"),"18")
	check(bag.snapshot.slots["18"].count == 9 and not bag.snapshot.slots.has("13"),"Merge")
	bag.drop(bag.item_intent("26"))
	var id: int = bag.ground.keys()[0]
	actor.position.x = 9
	var rev: int = bag.snapshot.rev
	bag.pickup(id)
	check(bag.snapshot.rev == rev and bag.ground.has(id),"Distance enforced")
	actor.position.x = 0
	bag.pickup(id)
	bag.pickup(id)
	check(bag.snapshot.rev == rev+1 and bag.ground.is_empty() and bag.snapshot.slots["13"].uid == origin.slots["14"].uid,"Recover same instance only once")
	bag.local.defeat("prismarch",Vector3.ZERO)
	bag.local.defeat("azure_dragon",Vector3.ZERO)
	bag.local.defeat("eclipse_seraph",Vector3.ZERO)
	bag._sync_ground()
	bag.collect()
	check(bag.snapshot.gold == 235 and bag.ground.is_empty(),"Boss bundles")
	var restored := Local.new(bag.catalog,save)
	check(restored.state == bag.snapshot,"Saved equipment, quantities and wallet")
	check(DirAccess.remove_absolute(save)==OK,"Delete isolated test save")
	var full := Local.new(bag.catalog,"")
	full.player = actor
	full.request({"action":"equip","rev":0,"uid":2,"src":"0"})
	var d: Dictionary = full.state
	for i in preload("res://scripts/item_catalog.gd").CAPACITY:
		if not d.slots.has(str(i)):
			d.slots[str(i)] = full._mint(d,"arming_sword",1)
	var before := d.duplicate(true)
	full.request({"action":"equip","rev":d.rev,"uid":d.slots["1"].uid,"src":"1"})
	check(full.state.slots.has("off_hand") and full.state.slots.main_hand.key=="great_bow","Full bag retains shield")
	d = full.state
	before = d.duplicate(true)
	var drop := full.defeat("eclipse_seraph",Vector3.ZERO)
	full.request({"action":"pickup","drop_id":drop,"rev":d.rev})
	check(full.state.gold == 0 and full.world.has(drop) and full.state.slots == before.slots,"Full bag rollback")
	full.state.slots["18"].count = 98
	full.state.slots["19"] = full._mint(full.state,"straight_guard",1,7)
	full.request({"action":"move","src":"19","dest":"18","uid":full.state.slots["19"].uid,"rev":d.rev})
	check(full.state.slots["19"].count == 6 and full.state.slots["18"].count == 99,"Stack limit")
	print("INVENTORY failures=",failures)
	root.get_node("GameAudio").shutdown(1 if failures else 0)
