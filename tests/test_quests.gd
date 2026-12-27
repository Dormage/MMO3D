extends SceneTree
## godot --headless --script tests/test_quests.gd
const Goods := preload("res://scripts/town_goods.gd")
const Quests := preload("res://scripts/quests.gd")
var Client
var client
var failures := 0

class Adventurer extends CharacterBody3D:
	var defeated := false

func _initialize() -> void:
	Client = load("res://scripts/inventory_client.gd")
	client = Client.new()
	_run.call_deferred()

func check(ok: bool, label: String) -> void:
	if not ok:
		failures += 1
		push_error(label)

func reject(label: String, accept := false, npc := Goods.HUNTER, key := Quests.HUNT, revision := -1) -> void:
	var before: Dictionary = client.snapshot.duplicate(true)
	var error: String = client.quest(npc,key,accept,before.rev if revision < 0 else revision)
	check(error != "" and client.snapshot == before and client.local.state == before,label)

func _run() -> void:
	var actor := Adventurer.new()
	root.add_child(actor)
	root.add_child(client)
	var path := "user://quest_test_%d.dat" % Time.get_ticks_usec()
	var legacy: Dictionary = Client.Local.new(client.catalog,"").state
	legacy.version = 3
	legacy.erase("quests")
	legacy.bank_gold = 51
	var file := FileAccess.open(path,FileAccess.WRITE)
	file.store_var(legacy)
	file.close()
	client.start(path)
	client.enter_region(actor,"town")
	check(client.snapshot.version == 4 and client.snapshot.quests.is_empty() and client.snapshot.bank_gold == 51 and client.snapshot.auction == legacy.auction,"Migrate version 3")
	reject("Wrong region",true)
	client.local.stations = {Goods.HUNTER:Vector3.ZERO,Goods.BANKER:Vector3.ZERO}
	reject("Cannot skip acceptance")
	reject("Wrong NPC",true,Goods.GUIDE)
	reject("Unknown quest",true,Goods.HUNTER,"missing")
	actor.position.x = 5
	reject("Out of range",true)
	actor.position.x = 0
	check(client.quest(Goods.HUNTER,Quests.HUNT,true,0) == "","Accept")
	reject("Duplicate accept",true)
	reject("Stale revision",false,Goods.HUNTER,Quests.HUNT,0)
	check(Quests.ready_to_finish(client.snapshot,Quests.HUNT),"Owned materials count")
	client.split(client.item_intent("17"),6)
	var deposit: Dictionary = client.item_intent("19").merged({"action":"bank_item","bank":Goods.BANK_ID,"from":0,"to":1,"dest":"0"})
	check(client.bank(deposit) == "" and not Quests.ready_to_finish(client.snapshot,Quests.HUNT),"Exclude banked items")
	reject("Missing items")
	check(Client.Local.new(client.catalog,path).state == client.snapshot,"Active quest survives reload")
	var withdraw := {"action":"bank_item","bank":Goods.BANK_ID,"from":1,"to":0,"src":"0","dest":"19","uid":deposit.uid,"rev":client.snapshot.rev}
	check(client.bank(withdraw) == "" and Quests.ready_to_finish(client.snapshot,Quests.HUNT),"Ready again")
	# Ensure consumption leaves no free slot and the fang cannot merge.
	var packed: Dictionary = client.snapshot.duplicate(true)
	packed.slots["17"].count = 9
	packed.slots["18"].count = 99
	while client.local._free(packed.slots) != "":
		client.local._store(packed.slots,client.local._mint(packed,"leather_boots",2))
	var normal: Dictionary = client.snapshot.duplicate(true)
	check(client.local._commit(packed) == "","Prepare full bag")
	client.receive_snapshot(client.local.state)
	reject("No reward space rolls back turn-in")
	normal.rev = client.snapshot.rev
	check(client.local._commit(normal) == "","Restore split bag")
	client.receive_snapshot(client.local.state)
	actor.defeated = true
	reject("Defeated")
	actor.defeated = false
	check(client.quest(Goods.HUNTER,Quests.HUNT,false,client.snapshot.rev) == "","Complete")
	check(Goods.count(client.snapshot.slots,"straight_guard") == 4 and Goods.count(client.snapshot.slots,"razor_fang") == 5 and client.snapshot.gold == 25,"Consume split stacks and pay reward")
	reject("No repeat reward")
	reject("No repeat acceptance",true)
	var saved = Client.Local.new(client.catalog,path)
	check(saved.state == client.snapshot and saved.state.quests[Quests.HUNT] == Quests.State.COMPLETED,"Completed quest persists")
	DirAccess.remove_absolute(path)
	var online = Client.new()
	root.add_child(online)
	var port = Client.ServerPort.new()
	online.start("",port)
	port.inventory_received.emit(legacy)
	var refused: String = online.quest(Goods.HUNTER,Quests.HUNT,true,legacy.rev)
	check(online.local == null and online.snapshot == legacy and refused != "","Online legacy quest path disabled")
	print("QUESTS failures=",failures)
	root.get_node("GameAudio").shutdown(1 if failures else 0)
