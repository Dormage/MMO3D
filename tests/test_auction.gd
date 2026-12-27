extends SceneTree
## godot --headless --script tests/test_auction.gd
const Client := preload("res://scripts/inventory_client.gd")
const Goods := preload("res://scripts/town_goods.gd")
var client := Client.new()
var failures := 0

class Trader extends CharacterBody3D:
	var defeated := false

func _initialize() -> void:
	_run.call_deferred()

func check(ok: bool, label: String) -> void:
	if not ok:
		failures += 1
		push_error(label)

func request(action: String, id: int, qty := 1) -> Dictionary:
	return {"action":"auction_"+action,"id":id,"count":qty,"rev":client.snapshot.rev}

func order(src: String, count: int, price: int) -> Dictionary:
	var cmd := {"action":"auction_create","sell":not src.is_empty(),"key":"straight_guard","tier":1,
		"count":count,"price":price,"rev":client.snapshot.rev}
	if src:
		var item: Dictionary = client.snapshot.slots[src]
		cmd.merge({"src":src,"key":item.key,"tier":item.tier,"uid":item.uid},true)
	return cmd

func reject(cmd: Dictionary, label: String) -> void:
	var before := client.snapshot.duplicate(true)
	check(client.auction(cmd) != "" and client.snapshot == before and client.local.state == before,label)

func _run() -> void:
	var actor := Trader.new()
	root.add_child(actor)
	root.add_child(client)
	var path := "user://auction_test_%d.dat" % Time.get_ticks_usec()
	var legacy := Client.Local.new(client.catalog,"").state
	legacy.version = 2
	legacy.erase("quests")
	legacy.erase("auction")
	legacy.bank_gold = 500
	legacy.vault["0"] = legacy.slots["2"]
	legacy.slots.erase("2")
	var file := FileAccess.open(path,FileAccess.WRITE)
	file.store_var(legacy)
	file.close()
	client.start(path)
	client.enter_region(actor,"town")
	check(client.snapshot.version == 4 and client.snapshot.vault == legacy.vault,"Upgrade with vaulted items")
	reject(request("fill",1),"No auctioneer")
	client.local.stations[Goods.AUCTIONEER] = Vector3.ZERO
	actor.position.x = 5
	reject(order("0",1,5),"Out of reach")
	actor.position.x = 0
	reject(request("fill",2),"Cannot spend bank gold")
	reject(request("fill",1,4),"Overfill")
	reject(request("fill",9),"Missing item")
	reject(request("cancel",2),"Foreign cancellation")
	reject(order("main_hand",1,5),"Equipped gear")
	reject(order("18",5,1),"More than owned")
	reject(order("18",1,0),"Zero price")
	reject(order("18",1,2147483648),"Price overflow")
	var edit_sale := order("18",2,12)
	check(client.auction(edit_sale)=="","Create editable sale")
	var editable: int = client.snapshot.auction.last
	var change := request("edit",editable,3)
	change.price = 11
	check(client.auction(change)=="" and client.snapshot.slots["18"].count==1,"Reserve extra unit")
	reject(request("edit",editable,2).merged({"price":9}),"Stale replacement")
	change = request("edit",client.snapshot.auction.last,1).merged({"price":10})
	check(client.auction(change)=="" and client.snapshot.slots["18"].count==3,"Release surplus")
	check(client.auction(request("cancel",client.snapshot.auction.last))=="","Cancel replacement")
	var stale := request("fill",1)
	var sale := order("18",4,6)
	check(client.auction(sale) == "" and client.snapshot.gold == 21,"Sell three at resting price")
	var id: int = client.snapshot.auction.last
	check(client.snapshot.auction.orders[id].count == 1 and not client.snapshot.auction.orders.has(1),"One remains listed")
	reject(stale,"Stale revision")
	reject(request("fill",id),"Self trade")
	check(client.auction(request("cancel",id)) == "" and Goods.count(client.snapshot.slots,"razor_fang") == 1,"Return remainder")
	reject(request("cancel",id),"No double refunds")
	check(client.auction(order("",3,5)) == "" and client.snapshot.gold == 9 and client.snapshot.slots["17"].count == 12,"Price improvement")
	check(client.auction(order("",4,2)) == "" and client.snapshot.gold == 1,"Bid reserves gold")
	var bid: int = client.snapshot.auction.last
	reject(request("edit",bid,4).merged({"price":3}),"Insufficient gold for edit")
	check(client.auction(request("edit",bid,2).merged({"price":3}))=="" and client.snapshot.gold==3,"Credit reserved bid")
	bid = client.snapshot.auction.last
	var shield: int = client.snapshot.slots["0"].uid
	check(client.auction(order("0",1,29)) == "","Reserve gear")
	var ask: int = client.snapshot.auction.last
	var saved := Client.Local.new(client.catalog,path)
	check(saved.state == client.snapshot and saved.state.auction.orders[ask].uid == shield,"Restore orders and matching progress")
	DirAccess.remove_absolute(path)
	client.local.path = ""
	check(client.auction(request("cancel",bid)) == "" and client.snapshot.gold == 9,"Release reserved gold")
	var full := client.snapshot.duplicate(true)
	while client.local._free(full.slots) != "":
		client.local._store(full.slots,client.local._mint(full,"leather_boots",2))
	check(client.local._commit(full) == "","Full bag fixture")
	client.receive_snapshot(client.local.state)
	reject(request("cancel",ask),"No loss on full bag")
	check(client.auction(order("0",1,80)) == "","Free one slot")
	check(client.auction(request("cancel",ask)) == "" and client.snapshot.slots["0"].uid == shield,"Restore same instance")
	check(client.snapshot.bank_gold == 500,"Bank balance isolated")
	var remote := Client.new()
	root.add_child(remote)
	var port := Client.ServerPort.new()
	remote.start("",port)
	port.inventory_received.emit(client.snapshot)
	remote.auction(request("fill",2))
	check(remote.local == null and remote.snapshot == client.snapshot,"No remote prediction")
	print("AUCTION failures=",failures)
	root.get_node("GameAudio").shutdown(1 if failures else 0)
