extends SceneTree
## godot --headless --script tests/test_bank.gd
const Client := preload("res://scripts/inventory_client.gd")
const Goods := preload("res://scripts/town_goods.gd")
var client := Client.new()
var failures := 0

class Customer extends CharacterBody3D:
	var defeated := false

func _initialize() -> void:
	_run.call_deferred()

func check(ok: bool, label: String) -> void:
	if not ok:
		failures += 1
		push_error(label)

func move(src: String, dest: String, from: int, to: int) -> Dictionary:
	var snap := client.snapshot
	var item: Dictionary = snap.vault[src] if from else snap.slots[src]
	return {"action":"bank_item","bank":Goods.BANK_ID,"rev":snap.rev,"uid":item.uid,
		"src":src,"dest":dest,"from":from,"to":to}

func gold(amount: int) -> Dictionary:
	return {"action":"bank_gold","bank":Goods.BANK_ID,"rev":client.snapshot.rev,
		"amount":absi(amount),"deposit":amount > 0}

func reject(cmd: Dictionary, label: String) -> void:
	var before := client.snapshot.duplicate(true)
	check(client.bank(cmd) != "" and client.snapshot == before and client.local.state == before,label)

func _run() -> void:
	var actor := Customer.new()
	root.add_child(actor)
	root.add_child(client)
	var path := "user://bank_test_%d.dat" % Time.get_ticks_usec()
	var legacy := Client.Local.new(client.catalog,"").state
	legacy.erase("quests")
	legacy.erase("auction")
	legacy.erase("bank_gold")
	legacy.erase("vault")
	legacy.version = 1
	legacy.gold = 85
	var file := FileAccess.open(path,FileAccess.WRITE)
	file.store_var(legacy)
	file.close()
	client.start(path)
	client.enter_region(actor,"town")
	check(client.snapshot.gold == 85 and client.snapshot.slots == legacy.slots and client.snapshot.vault.is_empty(),"Upgrade old bag")
	reject(gold(42),"No station")
	client.local.stations[Goods.BANKER] = Vector3.ZERO
	actor.position.x = 6
	reject(move("0","",0,1),"Range")
	actor.position.x = 0
	reject(move("main_hand","",0,1),"Equipment is excluded")
	reject(move("0","45",0,1),"Slot limit")
	reject(gold(0),"Zero")
	reject(gold(86),"Overdraw purse")
	var stale := move("1","0",0,1)
	check(client.bank(gold(55)) == "" and client.snapshot.gold == 30 and client.snapshot.bank_gold == 55,"Deposit")
	reject(stale,"Stale request")
	reject(gold(-56),"Overdraw vault")
	check(client.bank(gold(-5)) == "" and client.snapshot.gold == 35 and client.snapshot.bank_gold == 50,"Withdraw")
	var shield: int = client.snapshot.slots["0"].uid
	check(client.bank(move("0","44",0,1)) == "" and client.snapshot.vault["44"].uid == shield,"Deposit shield")
	check(client.bank(move("1","44",0,1)) == "" and client.snapshot.slots["1"].uid == shield,"Swap")
	client.split(client.item_intent("17"),4)
	check(client.bank(move("17","0",0,1)) == "" and client.bank(move("0","0",0,1)) == "" and client.snapshot.vault["0"].count == 9,"Merge")
	check(client.bank(move("0","",1,0)) == "" and client.snapshot.slots["0"].count == 9,"Quick withdraw")
	var saved := Client.Local.new(client.catalog,path)
	check(saved.state == client.snapshot,"Vault, bag and balances survive reload")
	DirAccess.remove_absolute(path)
	client.local.path = ""
	var full := client.snapshot.duplicate(true)
	full.vault["0"] = full.slots["0"]
	check(not client.local._valid(full),"Duplicate instance rejected")
	full.vault.erase("0")
	for i in 44:
		full.vault[str(i)] = client.local._mint(full,"leather_boots",2)
	check(client.local._commit(full) == "","Full vault fixture")
	client.receive_snapshot(client.local.state)
	reject(move("1","",0,1),"Full vault rollback")
	client.enter_region(actor,"island")
	reject(gold(-1),"Station expired")
	var remote := Client.new()
	root.add_child(remote)
	var port := Client.ServerPort.new()
	remote.start("",port)
	port.inventory_received.emit(client.snapshot)
	remote.bank(gold(1))
	check(remote.local == null and remote.snapshot == client.snapshot,"No remote prediction")
	print("BANK failures=",failures)
	root.get_node("GameAudio").shutdown(1 if failures else 0)
