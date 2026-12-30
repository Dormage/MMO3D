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
	var sell := client.item_intent("18").merged({"station":Goods.MARKET,"action":"sell"})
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
	reject({"action":"craft","station":Goods.BENCH,"offer":"cape_t5","rev":0},"Missing ingredient")
	reject({"action":"craft","station":Goods.MARKET,"offer":"leather_boots_t2","rev":0},"Wrong station")
	reject({"action":"buy","station":Goods.MARKET,"offer":"bogus","rev":0},"Unknown offer")
	check(client.trade(sell) == "" and client.snapshot.gold == 4,"Sell one")
	check(Goods.value({"key":"primordial_wood","tier":6}) == 1 and Goods.value({"key":"wood_log","tier":1}) == 1,"Materials are nearly worthless")
	check(Goods.value({"key":"arming_sword","tier":6}) == 30,"Gear keeps its value")
	reject(sell,"Stale sale")
	buy.rev = 1
	buy.price = -500
	check(client.trade(buy) == "" and client.snapshot.gold == 0,"Ignore supplied price")
	var inputs: Dictionary = client.local.state.duplicate(true)
	for key in Goods.RECIPES.leather_boots_t2.cost:
		client.local._store(inputs.slots,client.local._mint(inputs,key,2,6))
	check(client.local._commit(inputs) == "","Supply grade two materials")
	client.receive_snapshot(client.local.state)
	for src in client.snapshot.slots:
		if client.snapshot.slots[src].key == "seasoned_wood":
			client.split(client.item_intent(src),3)
			break
	var craft := {"action":"craft","station":Goods.BENCH,"offer":"leather_boots_t2","rev":client.snapshot.rev}
	var bench = load("res://scripts/crafting_panel.gd").new()
	root.add_child(bench)
	bench.client = client
	bench.selected = "leather_boots_t2"
	bench.open()
	check(bench.lines.has("leather_boots_t2") and bench.lines.size()<Goods.RECIPES.size() and not bench.action.disabled,"Bench availability")
	if DisplayServer.get_name()!="headless" and OS.get_environment("HUD_CAPTURE"):
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("/tmp/bench-preview.png")
	await bench._craft()
	check(bench.output.modulate.a==1 and bench.action.disabled,"Output revealed and inputs consumed")
	bench.queue_free()
	check(Goods.count(client.snapshot.slots,"seasoned_wood") == 0,"Consume across stacks")
	var saved := Client.Local.new(client.catalog,path)
	check(saved.state == client.snapshot,"Trade persisted")
	check(saved.state.slots.values().filter(func(item):
		return item.get("craftedBy")=="You" and item.has("instanceId") and item.key=="leather_boots"
	).size()==1,"Only newly crafted gear gets a maker")
	saved.player = actor
	saved.region = "ruins2"
	saved.stations = {Goods.MARKET:Vector3.ZERO}
	for slot in saved.state.slots:
		var gear: Dictionary = saved.state.slots[slot]
		if not gear.has("instanceId"):
			continue
		var amount: int = saved.state.gold
		check(saved.request({"action":"sell","station":Goods.MARKET,"src":slot,"uid":gear.uid,"rev":saved.state.rev}) == "", "Local pool sale")
		var market: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/black_market.json"))
		var recipe: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/crafting.json"))["%s_t%d" % [gear.key,int(gear.tier)]]
		var standard := 0.0
		for material in recipe.cost:
			standard += recipe.cost[material]*market.materials[material]
		standard = floorf(standard*market.rules["armor%d" % int(gear.tier)].start)
		check(saved.state.gold == amount+standard, "Local armor offer")
		var restored := Client.Local.new(client.catalog,path)
		var drop := restored.defeat("prismarch",Vector3.ZERO)
		check(restored.world[drop].items.all(func(item): return not item.has("instanceId")), "Bosses do not drop market gear")
		check(restored.world[drop].items.any(func(item): return item.key == "primordial_shard"), "Bosses drop a shard")
		var again := Client.Local.new(client.catalog,path)
		check(again.state.market_pool.size() == 1, "Sold gear stays in the market pool after a boss kill")
		break
	# A fresh offer is a read at the same inventory revision.
	var quotes := client.snapshot.duplicate(true)
	quotes.marketQuotes = {}
	var offer_slot := ""
	for slot in quotes.slots:
		if quotes.slots[slot].has("instanceId"):
			offer_slot = slot
			quotes.marketQuotes[slot] = 47
	port.inventory_received.emit(client.snapshot)
	port.inventory_received.emit(quotes)
	var regions := root.get_node("RegionState")
	var old_region: int = regions.current
	for i in regions.regions.size():
		if regions.regions[i].id == "ruins2":
			regions.current = i
	var menu = load("res://scripts/town_menu.gd").new()
	root.add_child(menu)
	menu.client = remote
	menu.station = Goods.MARKET
	menu.page = "sell"
	menu._list()
	check(menu.intents[offer_slot].price == 47 and menu.details[offer_slot].cost == "47 gold", "Use server quote in the confirmation")
	menu.queue_free()
	regions.current = old_region
	DirAccess.remove_absolute(path)
	client.local.path = ""
	var d: Dictionary = client.local.state.duplicate(true)
	for key in Goods.RECIPES.leather_boots_t2.cost:
		client.local._store(d.slots,client.local._mint(d,key,2,7))
	d.gold = 200
	while client.local._free(d.slots) != "":
		client.local._store(d.slots,client.local._mint(d,"leather_boots",2))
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
	check(client.trade(sale) == "" and client.snapshot.gold == 152 and Goods.count(client.snapshot.slots,"straight_guard") == 10,"Sell just one guard")
	client.enter_region(actor,"island")
	reject(buy,"Cannot trade after region switch")
	print("TOWN_TRADE failures=",failures)
	root.get_node("GameAudio").shutdown(1 if failures else 0)
