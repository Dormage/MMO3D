extends SceneTree
const Client := preload("res://scripts/inventory_client.gd")
const Goods := preload("res://scripts/town_goods.gd")
var client := Client.new()
var failures := 0

class Shopper extends CharacterBody3D:
	var defeated := false

func _initialize() -> void:
	_run.call_deferred()

func check(ok: bool, label: String) -> void:
	if not ok:
		failures += 1
		push_error(label)

func reject(cmd: Dictionary, label: String) -> void:
	var before: Dictionary = client.snapshot.duplicate(true)
	check(client.trade(cmd) != "" and client.local.state == before and client.snapshot == before,label)

func _run() -> void:
	var actor := Shopper.new()
	root.add_child(actor)
	root.add_child(client)
	var path := "user://trade_test_%d.dat" % Time.get_ticks_usec()
	client.start(path)
	client.enter_region(actor,"town")
	var buy := {"station":Goods.MARKET,"action":"buy","offer":"guard","rev":0}
	var sell := client.item_intent("19").merged({"station":Goods.MARKET,"action":"sell"})
	var remote := Client.new()
	root.add_child(remote)
	var port := Client.ServerPort.new()
	remote.start(path,port)
	port.inventory_received.emit(client.snapshot)
	remote.trade(sell)
	check(remote.local == null and remote.snapshot == client.snapshot,"No optimistic online sales")
	reject(sell,"No station registered")
	client.local.stations = {Goods.MARKET:Vector3.ZERO,Goods.BENCH:Vector3.ZERO}
	actor.position.x = 5
	reject(sell,"Out of range")
	actor.position.x = 0
	reject(buy,"Missing funds")
	reject(client.item_intent("main_hand").merged({"action":"sell","station":Goods.MARKET}),"No equipped sales")
	reject({"action":"craft","station":Goods.BENCH,"offer":"cape","rev":0},"Missing ingredient")
	reject({"action":"craft","station":Goods.MARKET,"offer":"gloves","rev":0},"Wrong station")
	reject({"action":"buy","station":Goods.MARKET,"offer":"bogus","rev":0},"Unknown offer")
	check(client.trade(sell) == "" and client.snapshot.gold == 4,"Sell one")
	reject(sell,"Stale sale")
	buy.rev = 1
	buy.price = -500
	check(client.trade(buy) == "" and client.snapshot.gold == 0,"Ignore supplied price")
	client.split(client.item_intent("18"),9)
	var craft := {"action":"craft","station":Goods.BENCH,"offer":"gloves","rev":client.snapshot.rev}
	check(client.trade(craft) == "" and Goods.count(client.snapshot.slots,"straight_guard") == 8,"Consume across stacks")
	var saved := Client.Local.new(client.catalog,path)
	check(saved.state == client.snapshot,"Trade persisted")
	DirAccess.remove_absolute(path)
	client.local.path = ""
	var d: Dictionary = client.local.state.duplicate(true)
	d.gold = 200
	while client.local._free(d.slots) != "":
		client.local._store(d.slots,client.local._mint(d,"gloves",2))
	check(client.local._commit(d) == "","Full bag fixture")
	client.receive_snapshot(client.local.state)
	buy.rev = client.snapshot.rev
	buy.offer = "amulet"
	reject(buy,"Full bag refunds gold")
	craft.rev = client.snapshot.rev
	reject(craft,"Full bag refunds materials")
	client.local.stations[Goods.SMITH] = Vector3.ZERO
	var order := {"station":Goods.SMITH,"action":"buy","offer":"guard","rev":client.snapshot.rev,"price":0}
	reject(order,"Missing shop id")
	order.shop = Goods.SHOP_ID
	order.dest = "main_hand"
	reject(order,"No purchase into gear")
	order.dest = "2"
	reject(order,"No overwriting gear")
	order.dest = ""
	order.offer = "sword"
	reject(order,"Full bag refunds merchant purchase")
	order.offer = "guard"
	for id in d.slots:
		if d.slots[id].key == "straight_guard":
			order.dest = id
			break
	check(order.dest != "" and client.trade(order) == "" and client.snapshot.gold == 150,"Shop charges 50 for guard into matching stack")
	reject(order,"Reject replay")
	var sale := client.item_intent(order.dest).merged({"action":"sell","station":Goods.SMITH,"shop":Goods.SHOP_ID})
	check(client.trade(sale) == "" and client.snapshot.gold == 152 and Goods.count(client.snapshot.slots,"straight_guard") == 8,"Sell just one guard")
	client.enter_region(actor,"island")
	reject(buy,"Cannot trade after region switch")
	print("TOWN_TRADE failures=",failures)
	quit(1 if failures else 0)
