extends RefCounted
## Offline market. All changes are applied to the caller's private candidate snapshot.
const Catalog := preload("res://scripts/item_catalog.gd")
const MAX_PRICE := 2147483647
# key, tier, units, gold per unit, seller (false means a buyer seeking this item)
const SAMPLE := [
	["razor_fang",1,3,7,false], ["straight_guard",1,14,4,true],
	["mossbound_ring",3,1,29,true], ["straight_guard",1,6,3,false],
	["leather_boots",2,1,16,true], ["longblade_spine",1,9,10,true],
	["cape",4,1,42,false], ["stormglass_amulet",5,1,88,true],
	["prism_shard",4,5,21,false],
	["razor_fang",1,12,9,true], ["sunward_amulet",3,1,23,false]
]

static func seed() -> Dictionary:
	var book := {"last":0,"orders":{}}
	for row in SAMPLE:
		book.last += 1
		book.orders[book.last] = {"key":row[0],"tier":row[1],"count":row[2],"price":row[3],"sell":row[4],"mine":false}
	return book

static func limit(key: String) -> int:
	return 99 if Catalog.MATERIALS.has(key) else 1

static func valid(inv: RefCounted, d: Dictionary, seen: Dictionary) -> bool:
	var book: Variant = d.get("auction")
	if not book is Dictionary or not book.get("orders") is Dictionary or not book.get("last") is int or book.last < 0:
		return false
	for id in book.orders:
		var o: Variant = book.orders[id]
		if not id is int or id < 1 or id > book.last or not o is Dictionary:
			return false
		if not o.get("sell") is bool or not o.get("mine") is bool or not inv.catalog.rows.has(o.get("key")):
			return false
		if not o.get("tier") is int or not inv.catalog.rows[o.key].tiers.has(str(o.tier)):
			return false
		if not o.get("count") is int or o.count < 1 or o.count > limit(o.key):
			return false
		if not o.get("price") is int or o.price < 1 or o.price > MAX_PRICE:
			return false
		if o.mine and o.sell:
			if not inv._valid_items({"0":o},seen,d.serial,false):
				return false
	return true

static func _take(d: Dictionary, item: Dictionary, qty: int) -> bool:
	for src in d.slots.keys():
		var entry: Dictionary = d.slots[src]
		if not src.is_valid_int() or entry.key != item.key or entry.tier != item.tier:
			continue
		var used := mini(qty,entry.count)
		entry.count -= used
		qty -= used
		if not entry.count:
			d.slots.erase(src)
		if not qty:
			return true
	return false

static func _reduce(orders: Dictionary, id: int, qty: int) -> void:
	orders[id].count -= qty
	if not orders[id].count:
		orders.erase(id)

static func apply(inv: RefCounted, d: Dictionary, cmd: Dictionary) -> String:
	var orders: Dictionary = d.auction.orders
	if cmd.action == "auction_create":
		return _create(inv,d,cmd)
	if not cmd.get("id") is int:
		return "Choose a listing."
	var id: int = cmd.id
	if not orders.has(id):
		return "That order is no longer available."
	var o: Dictionary = orders[id]
	if cmd.action == "auction_edit":
		if not o.mine: return "You can only edit your own orders."
		if not cmd.get("price") is int or cmd.price < 1 or cmd.price > MAX_PRICE: return "Invalid price."
		if not cmd.get("count") is int or cmd.count < 1 or cmd.count > limit(o.key): return "Invalid quantity."
		if cmd.count == o.count and cmd.price == o.price: return "Change the price or quantity."
		var replacement := o.duplicate()
		if o.sell:
			var delta: int = cmd.count-o.count
			if delta>0 and not _take(d,o,delta): return "Missing required items."
			if delta<0 and not inv._store(d.slots,inv._mint(d,o.key,o.tier,-delta)): return "Make room in your bag."
		else:
			var delta: int = cmd.price*cmd.count-o.price*o.count
			if delta>d.gold: return "Not enough gold to reserve this bid."
			d.gold -= delta
		orders.erase(id)
		replacement.price = cmd.price
		replacement.count = cmd.count
		return _place(inv,d,replacement)
	if cmd.action == "auction_cancel":
		if not o.mine:
			return "You can only cancel your own orders."
		if o.sell:
			var item := {"uid":o.uid,"key":o.key,"tier":o.tier,"count":o.count,"definition":o.definition}
			for field in ["instanceId","craftedBy"]:
				if o.has(field):
					item[field] = o[field]
			if not inv._store(d.slots,item):
				return "Free bag space before cancelling this sale."
		else:
			d.gold += o.count*o.price
		orders.erase(id)
		return ""
	if o.mine or not cmd.get("count") is int or cmd.count < 1 or cmd.count > o.count:
		return "Choose an available quantity from another trader."
	var total: int = cmd.count*o.price
	if o.sell:
		if d.gold < total:
			return "Not enough carried gold."
		if not inv._store(d.slots,inv._mint(d,o.key,o.tier,cmd.count)):
			return "Make room in your bag."
		d.gold -= total
	else:
		if not _take(d,o,cmd.count):
			return "You need more matching items in your bag."
		d.gold += total
	_reduce(orders,id,cmd.count)
	return ""

static func _create(inv: RefCounted, d: Dictionary, cmd: Dictionary) -> String:
	if not cmd.get("sell") is bool or not inv.catalog.rows.has(cmd.get("key")) or not cmd.get("tier") is int:
		return "Select an item."
	if not inv.catalog.auctionable(cmd.key):
		return "This item cannot be traded."
	if not inv.catalog.rows[cmd.key].tiers.has(str(cmd.tier)):
		return "Invalid tier."
	if not cmd.get("price") is int or cmd.price < 1 or cmd.price > MAX_PRICE:
		return "Enter a positive price per item."
	if not cmd.get("count") is int or cmd.count < 1 or cmd.count > limit(cmd.key):
		return "Invalid quantity."
	var order := {"key":cmd.key,"tier":cmd.tier,"count":cmd.count,"price":cmd.price,"sell":cmd.sell,"mine":true}
	if cmd.sell:
		if not cmd.get("src") is String:
			return "Choose a bag slot."
		var src: String = cmd.src
		var item: Dictionary = d.slots.get(src,{})
		if not inv._bag(src) or item.is_empty() or item.uid != cmd.get("uid") or item.key != cmd.key or item.tier != cmd.tier or item.count < cmd.count:
			return "Choose enough items from a single bag slot."
		if item.count == cmd.count:
			d.slots.erase(src)
		else:
			item.count -= cmd.count
			item = inv._mint(d,cmd.key,cmd.tier,cmd.count)
		order.merge(item)
	else:
		var held: int = cmd.price*cmd.count
		if d.gold < held:
			return "Not enough carried gold to reserve this bid."
		d.gold -= held
	return _place(inv,d,order)

static func _place(inv: RefCounted,d: Dictionary,order: Dictionary) -> String:
	# Match at resting prices, best price first, then oldest ID. Reserve only the remainder.
	var orders: Dictionary = d.auction.orders
	var matches := []
	for id in orders:
		var o: Dictionary = orders[id]
		if o.mine or o.key != order.key or o.tier != order.tier or o.sell == order.sell:
			continue
		if (order.sell and o.price >= order.price) or (not order.sell and o.price <= order.price):
			matches.append(id)
	matches.sort_custom(func(a,b):
		if orders[a].price == orders[b].price:
			return a < b
		return orders[a].price > orders[b].price if order.sell else orders[a].price < orders[b].price)
	for id in matches:
		var other: Dictionary = orders[id]
		var qty := mini(order.count,other.count)
		if order.sell:
			d.gold += qty*other.price
		else:
			d.gold += qty*(order.price-other.price)
			if not inv._store(d.slots,inv._mint(d,order.key,order.tier,qty)):
				return "Make room in your bag."
		order.count -= qty
		_reduce(orders,id,qty)
		if not order.count:
			break
	if order.count:
		d.auction.last += 1
		orders[d.auction.last] = order
	return ""
