extends RefCounted
## Offline fixture only. Every operation works on a private candidate snapshot.
const Quests := preload("res://scripts/quests.gd")
const Auction := preload("res://scripts/local_auction.gd")
const Goods := preload("res://scripts/town_goods.gd")
var stations := {}
## The key of each NPC by its station.
var smugglers := {}
const Catalog := preload("res://scripts/item_catalog.gd")
const Gear := preload("res://scripts/equipment.gd")
var region := ""
const BOSSES := {
	"orivane":155,"prismarch":45,"azure_dragon":70,"eclipse_seraph":120,"vorrakh":155,
	"kharoz":155,"ossivar":160,"veyl":235,"rimefang":5,"vesperion":5,"black_dragon":5
}
const START := [
	["round_shield",2],["great_bow",3],["scythe",5],["longsword",2],
	["curse_staff",4],["recurve_bow",1],["long_spear",2],["leather_helmet",2],
	["leather_tunic",2],["mail_leggings",3],["leather_boots",2],
	["cape",4],["ashen_oath_ring",3],["mossbound_ring",2],["sunward_amulet",3],
	["pickaxe",1],["woodcutting_axe",1],["straight_guard",1,9],["razor_fang",1,4]
]
const RANGE_M := 3.0
const LIFETIME := 90
const MONSTER_LIFETIME := 30
var catalog: RefCounted
var path: String
var state: Dictionary
var world := {}
var player: CharacterBody3D
var read_error := ""

func _init(definitions: RefCounted, save_path: String) -> void:
	catalog = definitions
	path = save_path
	state = {"version":4,"quests":{},"auction":Auction.seed(),"vault":{},"bank_gold":0,"rev":0,"serial":0,"slots":{},"gold":0}
	state.slots["main_hand"] = _mint(state,"arming_sword",1)
	for i in START.size():
		var entry: Array = START[i]
		state.slots[str(i)] = _mint(state,entry[0],entry[1],entry[2] if entry.size()>2 else 1)
	if path != "" and FileAccess.file_exists(path):
		var file := FileAccess.open(path,FileAccess.READ)
		var loaded: Variant = file.get_var(false) if file else null
		# Migrate legacy snapshots in memory. Persist on the next accepted action.
		if loaded is Dictionary and loaded.get("version") == 1 and not loaded.has("vault") and not loaded.has("bank_gold"):
			loaded.merge({"vault":{},"bank_gold":0})
			loaded.version = 2
		if loaded is Dictionary and loaded.get("version") == 2 and not loaded.has("auction"):
			loaded.auction = Auction.seed()
			loaded.version = 3
		if loaded is Dictionary and loaded.get("version") == 3 and not loaded.has("quests"):
			loaded.quests = {}
			loaded.version = 4
		if loaded is Dictionary:
			_drop_gloves(loaded)
		if loaded is Dictionary and _valid(loaded):
			state = loaded
		else:
			read_error = "Could not read the local bag. Save preserved, changes disabled."

## The game has no hand slot. Older saves still carry the sample gloves.
func _drop_gloves(d: Dictionary) -> void:
	for section in ["slots","vault"]:
		if d.get(section) is Dictionary:
			for id in d[section].keys():
				if d[section][id] is Dictionary and d[section][id].get("key") == "gloves":
					d[section].erase(id)
	var orders: Variant = d.auction.get("orders") if d.get("auction") is Dictionary else null
	if not orders is Dictionary:
		return
	for id in orders.keys():
		var o: Variant = orders[id]
		if o is Dictionary and o.get("key") == "gloves":
			if o.get("mine") == true and o.get("sell") == false and d.get("gold") is int and o.get("price") is int and o.get("count") is int:
				d.gold += o.price*o.count
			orders.erase(id)

func _mint(d: Dictionary, key: String, tier: int, count := 1) -> Dictionary:
	d.serial += 1
	var item := {"uid":d.serial,"key":key,"tier":tier,"count":count}
	item["definition"] = int(catalog.row(item).id)
	return item

func _bag(id: String, capacity := Catalog.CAPACITY) -> bool:
	return id.is_valid_int() and str(int(id)) == id and int(id) >= 0 and int(id) < capacity

func _fits(id: String, item: Dictionary) -> bool:
	return _bag(id) or (Catalog.SLOTS.has(id) and catalog.rows[item.key].slot == ("ring" if id == "ring2" else id))

func _valid(d: Dictionary) -> bool:
	if d.get("version") != 4 or not Quests.valid(d.get("quests")) or not d.get("vault") is Dictionary or not d.get("slots") is Dictionary:
		return false
	for field in ["rev","serial","gold","bank_gold"]:
		if not d.get(field) is int or d[field] < 0:
			return false
	var seen := {}
	if not _valid_items(d.slots,seen,d.serial,false) or not _valid_items(d.vault,seen,d.serial,true):
		return false
	if not Auction.valid(self,d,seen):
		return false
	return not d.slots.has("off_hand") or not d.slots.has("main_hand") or Gear.can_shield(d.slots.main_hand.key)

func _valid_items(items: Dictionary, seen: Dictionary, serial: int, vault: bool) -> bool:
	for id in items:
		var item: Variant = items[id]
		if not id is String or not item is Dictionary or not catalog.rows.has(item.get("key")):
			return false
		for field in ["tier","uid","count","definition"]:
			if not item.get(field) is int:
				return false
		if item.tier < 1 or item.tier > 6 or not catalog.rows[item.key].tiers.has(str(item.tier)) or not (_bag(id,Goods.BANK_CAPACITY) if vault else _fits(id,item)) or item.get("definition") != int(catalog.row(item).id):
			return false
		if seen.has(item.uid) or item.uid <= 0 or item.uid > serial or item.count < 1 or item.count > _limit(item):
			return false
		seen[item.uid] = true
	return true

func _limit(item: Dictionary) -> int:
	if Goods.contraband(item.key):
		return Goods.SMUGGLING.stack
	return 99 if Catalog.MATERIALS.has(item.key) else 1

func _free(slots: Dictionary, capacity := Catalog.CAPACITY) -> String:
	for i in capacity:
		if not slots.has(str(i)):
			return str(i)
	return ""

func _merge(a: Dictionary, b: Dictionary) -> bool:
	return a.key == b.key and a.tier == b.tier and _limit(b) > 1

func _store(slots: Dictionary, item: Dictionary, capacity := Catalog.CAPACITY) -> bool:
	for id in slots:
		var other: Dictionary = slots[id]
		if _merge(item,other):
			var amount := mini(item.count,_limit(other)-other.count)
			other.count += amount
			item.count -= amount
			if item.count == 0:
				return true
	var dest := _free(slots,capacity)
	if dest == "":
		return false
	slots[dest] = item
	return true

func _move(d: Dictionary, src: String, dest: String, amount: int) -> String:
	var slots: Dictionary = d.slots
	var a: Dictionary = slots[src]
	if src == dest or not _fits(dest,a):
		return "Choose a compatible slot."
	var b: Dictionary = slots.get(dest,{})
	if amount < 1 or amount > a.count:
		return "Invalid stack size."
	if not b.is_empty() and _merge(a,b):
		var n := mini(amount,_limit(b)-b.count)
		if n == 0:
			return "Stack already full."
		b.count += n
		a.count -= n
		if not a.count:
			slots.erase(src)
		return ""
	if amount < a.count:
		if not b.is_empty():
			return "Split into an empty slot."
		a.count -= amount
		slots[dest] = _mint(d,a.key,a.tier,amount)
		return ""
	if not b.is_empty() and not _fits(src,b):
		return "Those items cannot swap places."
	if b.is_empty():
		slots.erase(src)
	else:
		slots[src] = b
	slots[dest] = a
	if slots.has("off_hand") and slots.has("main_hand") and not Gear.can_shield(slots.main_hand.key):
		if src != "main_hand" and dest != "main_hand":
			return "Equip a one-handed weapon first."
		var free := _free(slots)
		if free == "":
			return "Free a slot for your shield."
		slots[free] = slots.off_hand
		slots.erase("off_hand")
	return ""

func _save(d: Dictionary) -> bool:
	if path == "":
		return true
	var file := FileAccess.open(path+".tmp",FileAccess.WRITE)
	if not file:
		return false
	file.store_var(d,false)
	file.flush()
	var ok := file.get_error() == OK
	file.close()
	return ok and DirAccess.rename_absolute(path+".tmp",path) == OK

func _commit(d: Dictionary) -> String:
	if not _valid(d):
		return "Invalid equipment layout."
	d.rev += 1
	if not _save(d):
		return "Save failed. Nothing changed."
	state = d
	return ""

func _ground(items: Array, gold: int, pos: Vector3, seconds := LIFETIME) -> int:
	state.serial += 1
	world[state.serial] = {"pos":pos,"items":items,"gold":gold,"expires":Time.get_ticks_msec()+seconds*1000}
	return state.serial

func gather(kind: String, amount: int, pos: Vector3) -> void:
	_ground([_mint(state,"ore" if kind=="ore" else "wood_log",1,amount)],0,pos)

func defeat(species: String, pos: Vector3) -> int:
	if species in BOSSES and randi_range(1,200) == 1:
		var key := "relic_"+species
		var owned: Array = state.slots.values()+state.vault.values()
		for drop in world.values():
			owned.append_array(drop.items)
		if not owned.any(func(entry): return entry.key == key):
			var next := state.duplicate(true)
			var trophy := _mint(next,key,6)
			if _store(next.slots,trophy) or _store(next.vault,trophy,Goods.BANK_CAPACITY):
				if _commit(next) != "":
					_ground([_mint(state,key,6)],0,pos,300)
			else:
				_ground([_mint(state,key,6)],0,pos,300)
	# Same rule as the server: essence from monsters, one shard from bosses.
	var item := _mint(state,"primordial_shard",6) if species in BOSSES else _mint(state,Goods.ESSENCE.input,1)
	return _ground([item],BOSSES.get(species,5),pos,MONSTER_LIFETIME)

func nearby() -> Array:
	var result := []
	if not is_instance_valid(player) or player.defeated:
		return result
	for id in world:
		var drop: Dictionary = world[id]
		var start := player.global_position
		if drop.expires <= Time.get_ticks_msec() or start.distance_to(drop.pos) > RANGE_M:
			continue
		var ray := PhysicsRayQueryParameters3D.create(start+Vector3.UP,drop.pos+Vector3.UP,3)
		if player.get_world_3d().direct_space_state.intersect_ray(ray).is_empty():
			result.append(id)
	return result

func _pickup(id: int) -> String:
	if id not in nearby():
		return "Drop unavailable or out of reach."
	var d := state.duplicate(true)
	var drop: Dictionary = world[id]
	for item in drop.items:
		if not _store(d.slots,item.duplicate()):
			return "Make room in your bag."
	d.gold += drop.gold
	var error := _commit(d)
	if error == "":
		world.erase(id)
	return error

func request(cmd: Dictionary) -> String:
	if read_error != "":
		return read_error
	if cmd.get("rev") != state.rev:
		return "Bag changed. Try again."
	var recipes := {"mill_wood":Goods.SAWMILL,"smelt_ore":Goods.FURNACE,"refine_essence":Goods.ESSENCE}
	if recipes.has(cmd.action):
		return _refine(cmd.get("station",0),recipes[cmd.action])
	if cmd.action in ["quest_accept","quest_complete"]:
		var updated := state.duplicate(true)
		var reason := Quests.apply(self,updated,cmd)
		return reason if reason else _commit(updated)
	if cmd.action in ["auction_fill","auction_create","auction_edit","auction_cancel"]:
		if not stations.has(Goods.AUCTIONEER) or not is_instance_valid(player) or player.defeated:
			return "Auction House unavailable."
		if player.global_position.distance_to(stations[Goods.AUCTIONEER]) > Goods.REACH:
			return "Move closer to the auctioneer."
		var candidate := state.duplicate(true)
		var failure := Auction.apply(self,candidate,cmd)
		return failure if failure else _commit(candidate)
	if cmd.action in ["bank_item","bank_gold"]:
		return _bank(cmd)
	if cmd.action in ["buy","sell","craft","refine"]:
		return _trade(cmd)
	if cmd.action == "pickup":
		return _pickup(cmd.drop_id)
	if cmd.action == "pickup_nearby":
		var ids := nearby()
		if ids.is_empty():
			return "Move closer to loot."
		var message := ""
		for id in ids:
			var error := _pickup(id)
			if error != "":
				message = error
		return message
	var d := state.duplicate(true)
	var src: String = cmd.get("src","")
	if not d.slots.has(src) or d.slots[src].uid != cmd.get("uid"):
		return "That item moved."
	var item: Dictionary = d.slots[src]
	if cmd.action == "drop":
		if catalog.forbids(item.key,"no_destroy"):
			return "This item cannot be destroyed, so it cannot be dropped."
		if not _bag(src) or not is_instance_valid(player) or player.defeated:
			return "Cannot drop that item here."
		d.slots.erase(src)
		var error := _commit(d)
		if error == "":
			_ground([item],0,player.global_position)
		return error
	var dest: String = cmd.get("dest","")
	match cmd.action:
		"equip":
			if dest == "":
				dest = catalog.target(item,d.slots)
			if not Catalog.SLOTS.has(dest):
				return "This is a crafting material."
		"unequip","split":
			if cmd.action == "unequip" and not Catalog.SLOTS.has(src):
				return "Choose an equipped item."
			if cmd.action == "split" and (not _bag(src) or cmd.get("amount",0) <= 0 or cmd.amount >= item.count):
				return "Invalid split."
			if dest == "":
				dest = _free(d.slots)
			if not _bag(dest):
				return "Make room in your bag."
		"move":
			if not _bag(src) or not _bag(dest):
				return "Invalid bag slot."
		_:
			return "Unknown action."
	var err := _move(d,src,dest,cmd.get("amount",item.count))
	return err if err != "" else _commit(d)

func _refine(station: int, recipe: Dictionary) -> String:
	var index: int = station - recipe.first
	if index < 0 or index >= Goods.REFINING.chances.size() or not stations.has(station) or not is_instance_valid(player) or player.defeated:
		return "Station unavailable."
	if player.global_position.distance_to(stations[station]) > Goods.REACH:
		return "Move closer to the station."
	var now := int(Time.get_unix_time_from_system()*1000)
	if now-state.get("milledAt",0) < Goods.REFINING.duration_ms:
		return "Refining is still in progress."
	var d := state.duplicate(true)
	if d.gold < recipe.gold:
		return "Not enough gold."
	if not Goods.consume(d.slots,{recipe.input:1}):
		return "Missing raw material."
	d.gold -= recipe.gold
	d.milledAt = now
	d[recipe.result] = []
	var space: Dictionary = d.slots.duplicate(true)
	for i in recipe.outputs.size():
		if not _store(space,{"key":recipe.outputs[i],"tier":i+1,"count":Goods.REFINING.amounts[i]}):
			return "Make room in your bag."
	for i in recipe.outputs.size():
		var count: int = Goods.REFINING.amounts[i] if randf()*100.0 < Goods.REFINING.chances[index][i] else 0
		d[recipe.result].append(count)
		if count and not _store(d.slots,_mint(d,recipe.outputs[i],i+1,count)):
			return "Make room in your bag."
	return _commit(d)

# Offline saves have their own stock. Online offers always come from the server.
func local_offer(item: Dictionary) -> int:
	if region != "ruins2" or not item.has("instanceId"):
		return Goods.value(item)
	var group := "armor"
	match catalog.rows[item.key].slot:
		"main_hand": group = "weapon"
		"neck","ring","back": group = "accessory"
	var stock := 0
	for other in state.get("market_pool", []):
		if other.key == item.key and other.tier == item.tier:
			stock += 1
	var market: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/black_market.json"))
	var rule: Dictionary = market.rules[group+str(item.tier)]
	var cost := 0.0
	for recipe in JSON.parse_string(FileAccess.get_file_as_string("res://data/crafting.json")).values():
		if recipe.key == item.key and recipe.tier == item.tier:
			for material in recipe.cost:
				cost += recipe.cost[material]*market.materials[material]
	# Every piece already sold makes the next one a tenth cheaper.
	return maxi(Goods.value(item),floori(cost*maxf(rule.lowest,rule.start*pow(0.9,stock))))

# Mirrors the server's trade with Tobin and Qadir.
func _smuggle(cmd: Dictionary) -> String:
	var station: int = cmd.station
	if not stations.has(station) or not is_instance_valid(player) or player.defeated:
		return "Visit the correct station."
	if player.global_position.distance_to(stations[station]) > Goods.REACH:
		return "Visit the correct station."
	var terms: Dictionary = Goods.SMUGGLING.npcs[smugglers[station]]
	var left: int = cmd.get("amount",1)
	if left < 1 or left > Catalog.CAPACITY*Goods.SMUGGLING.stack:
		return "Invalid quantity."
	var d := state.duplicate(true)
	if cmd.action == "buy":
		if cmd.get("offer") != terms.sells:
			return "Unknown offer."
		if d.gold < Goods.SMUGGLING.price*left:
			return "Not enough gold."
		d.gold -= Goods.SMUGGLING.price*left
		while left > 0:
			var count := mini(left,Goods.SMUGGLING.stack)
			if not _store(d.slots,_mint(d,terms.sells,1,count)):
				return "Make room in your bag."
			left -= count
		return _commit(d)
	var src: String = cmd.get("src","")
	if not d.slots.has(src) or d.slots[src].uid != cmd.get("uid") or d.slots[src].key != terms.buys:
		return "I have no use for that."
	d.gold += Goods.SMUGGLING.reward*left
	for id in [src]+d.slots.keys().filter(func(slot): return slot != src):
		if left > 0 and d.slots[id].key == terms.buys:
			var count := mini(left,d.slots[id].count)
			left -= count
			d.slots[id].count -= count
			if not d.slots[id].count:
				d.slots.erase(id)
	return _commit(d) if left == 0 else "You do not carry that many."

func _trade(cmd: Dictionary) -> String:
	if smugglers.has(cmd.get("station")) and Goods.SMUGGLING.npcs.has(smugglers[cmd.station]) and cmd.action in ["buy","sell"]:
		return _smuggle(cmd)
	var smith: bool = cmd.get("station") == Goods.SMITH
	var station := Goods.MARKET if cmd.action in ["buy","sell"] else Goods.BENCH
	if smith:
		if station != Goods.MARKET or cmd.get("shop") != Goods.SHOP_ID:
			return "Invalid shop request."
		station = Goods.SMITH
	if cmd.get("station") != station or not stations.has(station) or not is_instance_valid(player) or player.defeated:
		return "Station unavailable."
	if player.global_position.distance_to(stations[station]) > Goods.REACH:
		return "Move closer to the station."
	var dealer := station == Goods.MARKET and region == "ruins2"
	if dealer and cmd.action != "sell":
		return "The Black Market only buys gear."
	var d := state.duplicate(true)
	if cmd.action == "sell":
		var src: String = cmd.get("src","")
		if not _bag(src) or not d.slots.has(src) or d.slots[src].uid != cmd.get("uid"):
			return "Choose an item from your bag."
		var item: Dictionary = d.slots[src]
		if catalog.forbids(item.key,"no_sell"):
			return "This item cannot be sold."
		if dealer and catalog.rows[item.key].slot == "":
			return "The Black Market only buys gear."
		if dealer and item.has("instanceId"):
			if not d.has("market_pool"):
				d.market_pool = []
			d.market_pool.append(item.duplicate(true))
			d.gold += local_offer(item)
		else:
			d.gold += Goods.value(item)
		item.count -= 1
		if not item.count:
			d.slots.erase(src)
	else:
		var list: Dictionary = {"buy":Goods.SMITH_STOCK if smith else Goods.STOCK,"craft":Goods.RECIPES,"refine":Goods.REFINE}[cmd.action]
		var offer: Dictionary = list.get(cmd.get("offer"),{})
		if offer.is_empty():
			return "That offer has expired."
		if cmd.action == "buy":
			if d.gold < offer.price:
				return "Not enough gold."
			d.gold -= offer.price
		elif not Goods.consume(d.slots,offer.cost):
			return "Missing materials."
		var product := _mint(d,offer.key,offer.tier)
		if cmd.action == "craft":
			product.craftedBy = "You"
			product.instanceId = "offline-"+str(product.uid)
		var dest: String = cmd.get("dest","") if smith else ""
		if dest == "":
			if not _store(d.slots,product):
				return "Make room in your bag."
		elif not _bag(dest):
			return "Choose a bag slot."
		elif not d.slots.has(dest):
			d.slots[dest] = product
		elif _merge(product,d.slots[dest]) and d.slots[dest].count < _limit(product):
			d.slots[dest].count += 1
		else:
			return "Choose an empty slot or a matching stack."
	return _commit(d)

func _bank(cmd: Dictionary) -> String:
	if cmd.action == "bank_item" and cmd.get("to") == 1 and catalog.forbids(state.slots.get(cmd.get("src",""),{}).get("key",""),"contraband"):
		return "The bank does not take smuggled goods."
	if cmd.get("bank") != Goods.BANK_ID or not stations.has(Goods.BANKER) or not is_instance_valid(player) or player.defeated:
		return "Bank unavailable."
	if player.global_position.distance_to(stations[Goods.BANKER]) > Goods.REACH:
		return "Move closer to the banker."
	var d := state.duplicate(true)
	if cmd.action == "bank_gold":
		if not cmd.get("deposit") is bool or not cmd.get("amount") is int or cmd.amount <= 0:
			return "Enter a positive whole amount."
		var debit := "gold" if cmd.deposit else "bank_gold"
		var credit := "bank_gold" if cmd.deposit else "gold"
		if d[debit] < cmd.amount:
			return "Not enough gold."
		d[debit] -= cmd.amount
		d[credit] += cmd.amount
		return _commit(d)
	# Container 0 is the bag, 1 is the vault. Empty destination means quick transfer.
	if cmd.get("from") not in [0,1] or cmd.get("to") not in [0,1] or not cmd.get("src") is String or not cmd.get("dest") is String:
		return "Invalid container."
	var source: Dictionary = d.vault if cmd.from else d.slots
	var target: Dictionary = d.vault if cmd.to else d.slots
	var src: String = cmd.get("src","")
	var dest: String = cmd.get("dest","")
	var capacity := Goods.BANK_CAPACITY if cmd.to else Catalog.CAPACITY
	if not _bag(src,Goods.BANK_CAPACITY if cmd.from else Catalog.CAPACITY) or not source.has(src) or source[src].uid != cmd.get("uid"):
		return "That item moved."
	var item: Dictionary = source[src]
	if dest == "" and cmd.from != cmd.to:
		source.erase(src)
		if not _store(target,item,capacity):
			return "The bank is full." if cmd.to else "Your bag is full."
	elif not _bag(dest,capacity) or (cmd.from == cmd.to and src == dest):
		return "Choose another slot."
	elif target.has(dest) and _merge(item,target[dest]):
		var moved := mini(item.count,_limit(item)-target[dest].count)
		if moved == 0:
			return "That stack is full."
		target[dest].count += moved
		item.count -= moved
		if item.count == 0:
			source.erase(src)
	else:
		if target.has(dest):
			source[src] = target[dest]
		else:
			source.erase(src)
		target[dest] = item
	return _commit(d)
