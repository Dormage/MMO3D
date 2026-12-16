extends Node
## Snapshot mirror and intent boundary. Presentation never edits the authority's state.
signal snapshot_changed
signal world_changed
signal market_changed
signal feedback(message: String)
const Catalog := preload("res://scripts/item_catalog.gd")
const Local := preload("res://scripts/local_inventory.gd")
const ServerPort := preload("res://scripts/server_port.gd")
const SAVE := "user://offline_inventory_v1.dat"
var catalog := Catalog.new()
var local: RefCounted
var remote: ServerPort
var load_error := ""
var snapshot := {}
var ground := {}
var nearby: Array = []
var _clock := 0.0

func start(path: String, port: ServerPort = null) -> void:
	assert(local == null and remote == null)
	# Never upload the sandbox save or accept it as an online character.
	if port:
		remote = port
		remote.inventory_received.connect(receive_snapshot)
		remote.ground_received.connect(receive_world)
		remote.rejected.connect(feedback.emit)
		remote.market_changed.connect(func(book):
			snapshot.auction = book
			market_changed.emit())
		remote.request_inventory()
		return
	local = Local.new(catalog,path)
	load_error = local.read_error
	receive_snapshot(local.state)

func reset_online() -> void:
	snapshot = {"rev":-1,"slots":{},"gold":0,"bank_gold":0,"vault":{},"quests":{},
		"auction":{"last":0,"orders":{}}}
	receive_world({},[])

func receive_snapshot(data: Dictionary) -> void:
	if not snapshot.is_empty() and data.rev <= snapshot.rev:
		return
	if snapshot.get("rev",-1) >= 0 and snapshot.slots != data.slots:
		GameAudio.cue("ui/item_move")
	snapshot = data.duplicate(true)
	snapshot_changed.emit()

func enter_region(player: CharacterBody3D, region_id := "") -> void:
	if remote:
		remote.subscribe_world(region_id)
		return
	local.stations.clear()
	local.player = player
	local.world.clear()
	_sync_ground()

func gather_drop(kind: String, amount: int, pos: Vector3) -> void:
	if remote:
		return
	local.gather(kind,amount,pos)
	_sync_ground()

func enemy_defeated(actor: PopulationActor) -> void:
	if remote:
		return
	local.defeat(actor.species,actor.global_position)
	_sync_ground()

func _physics_process(delta: float) -> void:
	_clock += delta
	if _clock < .15 or local == null or local.world.is_empty():
		return
	_clock = 0.
	for id in local.world.keys():
		if local.world[id].expires <= Time.get_ticks_msec():
			local.world.erase(id)
	_sync_ground()

func _sync_ground() -> void:
	var ids: Array = local.nearby()
	if ground.keys() == local.world.keys() and ids == nearby:
		return
	receive_world(local.world,ids)

func receive_world(entities: Dictionary, in_reach: Array) -> void:
	ground = entities.duplicate(true)
	nearby = in_reach.duplicate()
	world_changed.emit()

func summary(drop: Dictionary) -> String:
	var entries := PackedStringArray()
	if drop.gold:
		entries.append("%d gold" % drop.gold)
	for item in drop.items:
		entries.append(catalog.title(item))
	return "  ·  ".join(entries)

func item_intent(src: String) -> Dictionary:
	return {"src":src,"uid":snapshot.slots[src].uid,"rev":snapshot.rev}

func move(intent: Dictionary, dest: String) -> void:
	_submit(intent.merged({"action":"move","dest":dest}))

func split(intent: Dictionary, amount: int) -> void:
	_submit(intent.merged({"action":"split","amount":amount}))

func equip(intent: Dictionary, slot := "") -> void:
	_submit(intent.merged({"action":"equip","dest":slot}))

func unequip(intent: Dictionary, dest := "") -> void:
	_submit(intent.merged({"action":"unequip","dest":dest}))

func drop(intent: Dictionary) -> void:
	_submit(intent.merged({"action":"drop"}))

func pickup(id: int) -> void:
	_submit({"action":"pickup","drop_id":id,"rev":snapshot.rev})

func collect() -> void:
	_submit({"action":"pickup_nearby","rev":snapshot.rev})

func trade(intent: Dictionary) -> String:
	return _submit(intent)

func quest(npc: int, key: String, accept: bool, revision: int) -> String:
	return _submit({"action":"quest_accept" if accept else "quest_complete","npc":npc,"key":key,"rev":revision})

func auction(intent: Dictionary) -> String:
	return _submit(intent)

func bank(intent: Dictionary) -> String:
	return _submit(intent)

func _submit(cmd: Dictionary) -> String:
	if remote:
		var result := remote.send_inventory(cmd.duplicate(true))
		if result != "Waiting for server.":
			feedback.emit(result)
		return result
	var error: String = local.request(cmd)
	var taken := PackedStringArray()
	for id in ground:
		if not local.world.has(id):
			taken.append(summary(ground[id]))
	receive_snapshot(local.state)
	_sync_ground()
	if not taken.is_empty():
		feedback.emit("Collected  " + taken[0] if taken.size() == 1 else "Collected %d drops" % taken.size())
	if error != "":
		feedback.emit(error)
	elif cmd.action == "drop":
		feedback.emit("Dropped nearby  ·  L to recover")
	return error

func shortcut(index: int, weapon: String) -> void:
	# Shortcuts only select owned items and use the same validated requests as dragging.
	var key := "round_shield" if index == 4 else weapon
	var dest := "off_hand" if index == 4 else "main_hand"
	var slots: Dictionary = snapshot.slots
	if slots.has(dest) and slots[dest].key == key:
		return
	for src in slots:
		if slots[src].key == key:
			equip(item_intent(src),dest)
			return
	feedback.emit("No %s in your bag." % key.replace("_"," "))
