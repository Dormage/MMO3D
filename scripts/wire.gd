extends RefCounted
## Binary gdot payloads. Every network body is a fixed layout, never JSON.

const INVENTORY_ACTIONS := [
	"pickup", "pickup_nearby", "bank_item", "bank_gold", "mill_wood",
	"smelt_ore", "refine_essence", "buy", "sell", "craft", "refine", "drop",
	"split", "move", "equip", "unequip", "market_quotes", "auction_edit",
	"auction_create", "auction_cancel", "auction_fill",
	"chest_take", "chest_take_all", "chest_close",
]
const SOCIAL_ACTIONS := [
	"inspect", "invite", "accept", "decline", "leave", "trade", "offer",
	"confirm", "cancel", "exchange",
]
const GUILD_ACTIONS := [
	"home", "create", "invite", "cancel_invite", "accept", "decline", "apply",
	"withdraw_application", "admit", "reject", "kick", "leave", "promote", "demote",
	"transfer", "permissions", "motd", "rename", "disband", "directory", "bank",
	"bank_close", "deposit_item", "withdraw_item", "deposit_gold", "withdraw_gold",
	"lock", "log", "collect",
]
const RESOURCES_UNCHANGED := 65535

class Cursor:
	var buffer := StreamPeerBuffer.new()
	var ok := true

	func _init(bytes: PackedByteArray) -> void:
		buffer.big_endian = true
		buffer.data_array = bytes

	func left() -> int:
		return buffer.get_available_bytes()

	func u8() -> int:
		if not ok or left() < 1:
			ok = false
			return 0
		return buffer.get_u8()

	func u16() -> int:
		if not ok or left() < 2:
			ok = false
			return 0
		return buffer.get_u16()

	func i32() -> int:
		if not ok or left() < 4:
			ok = false
			return 0
		return buffer.get_32()

	func i64() -> int:
		if not ok or left() < 8:
			ok = false
			return 0
		return buffer.get_64()

	func f64() -> float:
		if not ok or left() < 8:
			ok = false
			return 0.0
		return buffer.get_double()

	func text() -> String:
		var length := u16()
		if not ok or left() < length:
			ok = false
			return ""
		var result: Array = buffer.get_data(length)
		if int(result[0]) != OK:
			ok = false
			return ""
		return (result[1] as PackedByteArray).get_string_from_utf8()

	func flag() -> bool:
		return u8() != 0

static func _done(reader: Cursor, value: Variant) -> Variant:
	return value if reader.ok and reader.left() == 0 else null

static func _out() -> StreamPeerBuffer:
	var buffer := StreamPeerBuffer.new()
	buffer.big_endian = true
	return buffer

static func _text(buffer: StreamPeerBuffer, text: String) -> void:
	var bytes := text.to_utf8_buffer()
	buffer.put_u16(bytes.size())
	buffer.put_data(bytes)

static func open_npc(npc: int) -> PackedByteArray:
	var buffer := _out()
	buffer.put_32(npc)
	return buffer.data_array

static func chat_request(text: String) -> PackedByteArray:
	var buffer := _out()
	_text(buffer, text)
	return buffer.data_array

static func quest(quest_id: String, npc: int, revision: int) -> PackedByteArray:
	var buffer := _out()
	_text(buffer, quest_id)
	buffer.put_32(npc)
	buffer.put_32(revision)
	return buffer.data_array

static func auction_history_request(key: String, tier: int, days: int) -> PackedByteArray:
	var buffer := _out()
	_text(buffer, key)
	buffer.put_32(tier)
	buffer.put_32(days)
	return buffer.data_array

static func social_request(data: Dictionary) -> Variant:
	var action := String(data.get("action", ""))
	var tag: int = SOCIAL_ACTIONS.find(action)
	if tag < 0:
		return null
	var buffer := _out()
	buffer.put_u8(tag)
	buffer.put_32(int(data.get("id", 0)))
	var slot = data.get("slot", null)
	if slot is String:
		buffer.put_u8(1)
		_text(buffer, slot)
	else:
		buffer.put_u8(0)
	buffer.put_64(int(data.get("uid", 0)))
	buffer.put_64(int(data.get("gold", 0)))
	buffer.put_64(int(data.get("version", 0)))
	if action == "offer" and slot is String and data.has("count"):
		buffer.put_32(data.count)
	return buffer.data_array

static func guild_request(action: String, id := 0, amount := 0, a := "", b := "") -> PackedByteArray:
	var buffer := _out()
	buffer.put_u8(GUILD_ACTIONS.find(action))
	buffer.put_64(id)
	buffer.put_64(amount)
	_text(buffer, a)
	_text(buffer, b)
	return buffer.data_array

static func _guild_place(reader: Cursor) -> Dictionary:
	return {"id": reader.i64(), "name": reader.text(), "tag": reader.text(), "role": reader.u8(),
		"deposit": reader.flag(), "withdraw": reader.flag()}

static func _guild_pending(reader: Cursor) -> Array:
	var rows: Array = []
	for i in reader.u16():
		rows.append({"id": reader.i64(), "name": reader.text(), "note": reader.text(), "until": reader.i64()})
	return rows

static func guild(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	match reader.u8():
		0:
			var data := {"type": "home", "now": reader.i64()}
			data.me = _guild_place(reader) if reader.flag() else {}
			data.motd = reader.text()
			data.rename_at = reader.i64()
			data.members = []
			for i in reader.u16():
				data.members.append({"id": reader.i32(), "name": reader.text(), "role": reader.u8(),
					"deposit": reader.flag(), "withdraw": reader.flag(), "tier": reader.u8(),
					"online": reader.flag(), "seen": reader.i64(), "joined": reader.i64()})
			data.invites = _guild_pending(reader)
			data.applications = _guild_pending(reader)
			data.mail = reader.i32()
			return _done(reader, data)
		1:
			var data := {"type": "bank", "me": _guild_place(reader), "gold": reader.i64(), "near": reader.flag(), "items": {}}
			for i in reader.u16():
				var slot := reader.u8()
				var locked := reader.flag()
				var owner := reader.text()
				data.items[slot] = {"locked": locked, "owner": owner, "item": _item(reader)}
			return _done(reader, data)
		2:
			var rows: Array = []
			for i in reader.u16():
				rows.append({"name": reader.text(), "deposit": reader.flag(), "key": reader.text(),
					"tier": reader.u8(), "amount": reader.i64(), "at": reader.i64()})
			return _done(reader, {"type": "log", "rows": rows})
		3:
			var rows: Array = []
			for i in reader.u16():
				rows.append({"id": reader.i64(), "name": reader.text(), "tag": reader.text(),
					"members": reader.u8(), "applied": reader.flag()})
			return _done(reader, {"type": "directory", "rows": rows})
		4:
			return _done(reader, {"type": "notice", "ok": reader.flag(), "text": reader.text()})
	return null

static func inventory_request(intent: Dictionary) -> Variant:
	var action := String(intent.get("action", ""))
	var tag: int = INVENTORY_ACTIONS.find(action)
	if tag < 0:
		return null
	var buffer := _out()
	buffer.put_u8(tag)
	buffer.put_64(int(intent.get("rev", 0)))
	match tag:
		0:
			buffer.put_64(int(intent.get("drop_id", 0)))
		1, 16:
			pass
		2:
			_text(buffer, String(intent.get("bank", "")))
			_text(buffer, String(intent.get("src", "")))
			_text(buffer, String(intent.get("dest", "")))
			buffer.put_64(int(intent.get("uid", 0)))
			buffer.put_32(int(intent.get("from", -1)))
			buffer.put_32(int(intent.get("to", -1)))
		3:
			_text(buffer, String(intent.get("bank", "")))
			buffer.put_u8(1 if bool(intent.get("deposit", false)) else 0)
			buffer.put_64(int(intent.get("amount", 0)))
		4, 5, 6:
			buffer.put_32(int(intent.get("station", 0)))
		7:
			buffer.put_32(int(intent.get("station", 0)))
			_text(buffer, String(intent.get("shop", "")))
			_text(buffer, String(intent.get("offer", "")))
			_text(buffer, String(intent.get("dest", "")))
			if intent.has("amount"):
				buffer.put_32(int(intent.amount))
		8:
			buffer.put_32(int(intent.get("station", 0)))
			_text(buffer, String(intent.get("shop", "")))
			_text(buffer, String(intent.get("src", "")))
			buffer.put_64(int(intent.get("uid", 0)))
			buffer.put_32(int(intent.get("price", 0)))
			if intent.has("amount"):
				buffer.put_32(int(intent.amount))
		9, 10:
			buffer.put_32(int(intent.get("station", 0)))
			_text(buffer, String(intent.get("offer", "")))
			_text(buffer, String(intent.get("dest", "")))
		11:
			_text(buffer, String(intent.get("src", "")))
			buffer.put_64(int(intent.get("uid", 0)))
		12:
			_text(buffer, String(intent.get("src", "")))
			buffer.put_64(int(intent.get("uid", 0)))
			buffer.put_64(int(intent.get("amount", 0)))
		13, 14, 15:
			_text(buffer, String(intent.get("src", "")))
			_text(buffer, String(intent.get("dest", "")))
			buffer.put_64(int(intent.get("uid", 0)))
		17:
			buffer.put_32(int(intent.get("id", 0)))
			buffer.put_32(int(intent.get("price", 0)))
			buffer.put_32(int(intent.get("count", 0)))
		18:
			_text(buffer, String(intent.get("src", "")))
			buffer.put_64(int(intent.get("uid", 0)))
			_text(buffer, String(intent.get("key", "")))
			buffer.put_32(int(intent.get("tier", 0)))
			buffer.put_u8(1 if bool(intent.get("sell", false)) else 0)
			buffer.put_32(int(intent.get("count", 0)))
			buffer.put_32(int(intent.get("price", 0)))
		19:
			buffer.put_32(int(intent.get("id", 0)))
		20:
			buffer.put_32(int(intent.get("id", 0)))
			buffer.put_32(int(intent.get("count", 0)))
		21:
			buffer.put_32(int(intent.get("id", 0)))
			buffer.put_64(int(intent.get("uid", 0)))
			_text(buffer, String(intent.get("dest", "")))
		22, 23:
			buffer.put_32(int(intent.get("id", 0)))
	return buffer.data_array

## Contents of an opened chest, or the notice that it is gone.
static func chest(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	if not reader.flag():
		return _done(reader, {"closed": true, "id": reader.i32(), "message": reader.text()})
	var data := {"closed": false, "id": reader.i32(), "tier": reader.u8(), "gold": reader.i32(), "items": []}
	for i in reader.u16():
		data.items.append(_item(reader))
	return _done(reader, data)

static func chat(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	var kind := reader.u8()
	if kind == 1:
		var notice := {"channel": "system", "text": reader.text()}
		return _done(reader, notice)
	var tag := ""
	if kind == 2:
		tag = reader.text()
		reader.u8()
	var channel := reader.text()
	var sender := reader.text()
	var id := reader.i32()
	var recipient := reader.text()
	var text := reader.text()
	return _done(reader, {"channel": channel, "sender": sender, "id": id, "recipient": recipient, "text": text, "tag": tag})

static func ground(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	var result: Array = []
	for i in reader.u16():
		result.append(reader.i64())
	return _done(reader, result)

static func _point(reader: Cursor) -> Dictionary:
	var x := reader.i32()
	var height := reader.i32()
	var y := reader.i32()
	return {"horizontal": {"x": x, "y": y}, "height": height}

static func _item(reader: Cursor) -> Dictionary:
	var item := {
		"uid": reader.i64(),
		"key": reader.text(),
		"tier": reader.i32(),
		"count": reader.i32(),
		"definition": reader.i32(),
	}
	var flags := reader.u8()
	if flags & 1:
		item["instanceId"] = reader.text()
	if flags & 2:
		item["craftedBy"] = reader.text()
	return item

static func equipment(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	var id := reader.i32()
	var username := reader.text()
	var slots := {}
	for i in reader.u16():
		var slot := reader.text()
		slots[slot] = _item(reader)
	var look := reader.i32()
	return _done(reader, {"id": id, "username": username, "slots": slots, "look": look})

static func _drop(reader: Cursor) -> Dictionary:
	var drop := {}
	if reader.flag():
		drop["item"] = _item(reader)
	drop["region"] = reader.text()
	drop["point"] = _point(reader)
	drop["anchor"] = _point(reader)
	drop["expires"] = reader.i64()
	drop["gold"] = reader.i32()
	return drop

static func _yield(reader: Cursor) -> Array:
	var values: Array = []
	for i in reader.u16():
		values.append(reader.i32())
	return values

static func _bag(reader: Cursor) -> Dictionary:
	var bag := {
		"rev": reader.i64(),
		"serial": reader.i64(),
		"gold": reader.i64(),
		"bank_gold": reader.i64(),
		"milledAt": reader.i64(),
	}
	var flags := reader.u8()
	if flags & 1:
		bag["millYield"] = _yield(reader)
	if flags & 2:
		bag["metalYield"] = _yield(reader)
	if flags & 4:
		bag["essenceYield"] = _yield(reader)
	var slots := {}
	for i in reader.u16():
		var slot := reader.text()
		slots[slot] = _item(reader)
	bag["slots"] = slots
	var vault := {}
	for i in reader.u16():
		var slot := reader.text()
		vault[slot] = _item(reader)
	bag["vault"] = vault
	var drops := {}
	for i in reader.u16():
		var id := reader.i64()
		drops[str(id)] = _drop(reader)
	bag["drops"] = drops
	return bag

static func inventory(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	if reader.u8() == 0:
		var state := _bag(reader)
		var message := reader.text()
		if reader.flag():
			var quotes := {}
			for i in reader.u16():
				var key := reader.text()
				quotes[key] = reader.i64()
			state["marketQuotes"] = quotes
		return _done(reader, {"state": state, "message": message})
	var state := _bag(reader)
	var left := reader.i32()
	var paid := reader.i64()
	return _done(reader, {"state": state, "message": "", "receipt": {"left": left, "paid": paid}})

static func auction_listings(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	var flags := reader.u8()
	var rows: Array = []
	for i in reader.u16():
		var id := reader.i64()
		var key := reader.text()
		var tier := reader.i32()
		var count := reader.i32()
		var price := reader.i64()
		var row_flags := reader.u8()
		var row := {
			"id": id,
			"key": key,
			"tier": tier,
			"count": count,
			"price": price,
			"sell": bool(row_flags & 1),
			"mine": bool(row_flags & 2),
		}
		if row_flags & 4:
			row["craftedBy"] = reader.text()
		rows.append(row)
	return _done(reader, {
		"reset": bool(flags & 1),
		"last": bool(flags & 2),
		"traded": bool(flags & 4),
		"rows": rows,
	})

static func auction_history(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	var key := reader.text()
	var tier := reader.i32()
	var days := reader.i64()
	var start := reader.i64()
	var step := reader.i64()
	var points: Array = []
	for i in reader.u16():
		points.append({
			"index": reader.i64(),
			"units": reader.i64(),
			"gold": reader.i64(),
		})
	return _done(reader, {"key": key, "tier": tier, "days": days, "start": start, "step": step, "points": points})

static func monster_tiers(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	var tiers := {}
	for i in reader.u16():
		var species := reader.text()
		tiers[species] = [reader.u8(), reader.flag()]
	return _done(reader, tiers)

static func item_rules(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	var rules := {}
	for i in reader.u16():
		var key := reader.text()
		var bits := reader.u8()
		rules[key] = {"no_destroy":bits&1 != 0,"no_trade":bits&2 != 0,"no_sell":bits&4 != 0,"contraband":bits&8 != 0}
	return _done(reader, rules)

static func npc_layout(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	var region := reader.text()
	var actors: Array = []
	for i in reader.u16():
		var id := reader.i32()
		var key := reader.text()
		var pos := [reader.i32(), reader.i32(), reader.i32()]
		var yaw := reader.i64()
		var approach := [reader.i32(), reader.i32(), reader.i32()]
		actors.append({
			"id": id,
			"key": key,
			"pos": pos,
			"yaw": yaw,
			"approach": approach,
		})
	return _done(reader, {"region": region, "actors": actors})

## The teleports of every map by id, shaped like data/road_portals.json. The
## travel gate of a map has no partner and an empty link.
static func teleports(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	var gates := {}
	for i in reader.u16():
		var id := reader.text()
		var region := reader.text()
		var partner := reader.text()
		var place := func() -> Array:
			return [reader.i32()*.001,reader.i32()*.001,reader.i32()*.001]
		var ends := [id,partner]
		ends.sort()
		gates[id] = {"region":region,"partner":partner,"to":"","link":"" if partner.is_empty() else "+".join(ends),
			"position":place.call(),"approach":place.call()}
	for id in gates:
		gates[id].to = gates.get(gates[id].partner,{}).get("region","")
	return _done(reader,gates)

static func safe_zones(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	var place := func() -> Vector2:
		return Vector2(reader.i32(),reader.i32())*.001
	var area := {"region":reader.text(),"radius":reader.i32()*.001,"rings":[],"zones":[]}
	for i in reader.u16():
		area.rings.append(place.call())
	for i in reader.u16():
		var corners := PackedVector2Array()
		for n in reader.u16():
			corners.append(place.call())
		area.zones.append(corners)
	return _done(reader,area)

## Black Market prices by "key/tier".
static func market_offers(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	var offers := {}
	for i in reader.u16():
		var key := reader.text()
		var tier := reader.i32()
		offers["%s/%d" % [key,tier]] = reader.i64()
	# Older servers do not say how many more the dealer wants today.
	var wanted := {}
	if reader.left() > 0:
		for kind in offers:
			wanted[kind] = reader.i32()
	return _done(reader,{"offers":offers,"wanted":wanted})

static func calm_monsters(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	var calm := {"region":reader.text(),"species":{}}
	for i in reader.u16():
		calm.species[reader.text()] = true
	return _done(reader,calm)

## The songs of every map, in playing order.
static func music(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	var regions := {}
	for i in reader.u16():
		var region := reader.text()
		var songs := []
		for j in reader.u16():
			songs.append(reader.text())
		regions[region] = songs
	return _done(reader,{"regions":regions})

static func _effect(reader: Cursor) -> Dictionary:
	return {
		"count": reader.i32(),
		"tier": reader.i32(),
		"source": reader.i64(),
		"absorbed": reader.i32(),
		"end": reader.i64(),
		"next": reader.i64(),
	}

static func _cast(reader: Cursor) -> Dictionary:
	return {
		"slot": reader.i32(),
		"key": reader.text(),
		"victim": reader.i64(),
		"start": reader.i64(),
		"end": reader.i64(),
	}

static func _windup(reader: Cursor) -> Dictionary:
	var windup := {
		"key": reader.text(),
		"victim": reader.i64(),
		"start": reader.i64(),
		"end": reader.i64(),
		"reach": reader.f64(),
	}
	if reader.flag():
		windup["yaw"] = reader.f64()
	return windup

static func _status(reader: Cursor) -> Dictionary:
	var status := {
		"hp": reader.i32(),
		"max": reader.i32(),
		"target": reader.i64(),
	}
	var flags := reader.u8()
	if flags & 1:
		status["name"] = reader.text()
	var effects := {}
	for i in reader.u16():
		var key := reader.text()
		effects[key] = _effect(reader)
	status["effects"] = effects
	if flags & 2:
		status["cast"] = _cast(reader)
	if flags & 4:
		status["windup"] = _windup(reader)
	if flags & 8:
		status["hostile"] = reader.flag()
	return status

static func _statuses(reader: Cursor) -> Dictionary:
	var statuses := {}
	for i in reader.u16():
		var id := reader.i32()
		statuses[str(id)] = _status(reader)
	return statuses

static func combat(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	var tick := reader.i64()
	var resource_count := reader.u16()
	var resources_present := resource_count != RESOURCES_UNCHANGED
	var resources: Array = []
	if resources_present:
		for i in resource_count:
			resources.append({
				"id": reader.i64(),
				"kind": reader.text(),
				"site": reader.i32(),
				"hp": reader.i32(),
				"worker": reader.i64(),
				"start": reader.i64(),
				"contact": reader.i64(),
				"coords": [reader.i32(), reader.i32(), reader.i32()],
			})
	var heroes := _statuses(reader)
	var monsters := _statuses(reader)
	var events: Array = []
	for i in reader.u16():
		events.append([reader.text(), reader.i32(), reader.i32(), reader.text(), reader.i64()])
	var cooldowns := {}
	for i in reader.u16():
		var key := reader.text()
		cooldowns[key] = reader.i64()
	var gcd := reader.i64()
	var message := reader.text()
	var opponent := reader.i32()
	var invited := reader.flag()
	var duel := reader.flag()
	var duel_ready := reader.i64()
	var opponent_name := reader.text()
	var pvp := reader.flag()
	var inspected := reader.i32()
	var engagement := reader.u8()
	var foes: Array = []
	for i in reader.u16():
		foes.append(reader.i32())
	# Sent during a duel only, and only to its two players.
	var duel_area := {}
	if duel and reader.left() > 0:
		duel_area = {
			"center": [reader.i32(), reader.i32(), reader.i32()],
			"radius": reader.i32(),
			"leave": reader.i64(),
			"rivalLeave": reader.i64(),
		}
	return _done(reader, {
		"tick": tick,
		"resourcesPresent": resources_present,
		"resources": resources,
		"heroes": heroes,
		"monsters": monsters,
		"events": events,
		"cooldowns": cooldowns,
		"gcd": gcd,
		"message": message,
		"opponent": opponent,
		"invited": invited,
		"duel": duel,
		"duelReady": duel_ready,
		"opponentName": opponent_name,
		"pvp": pvp,
		"inspected": inspected,
		"engagement": engagement,
		"foes": foes,
		"duelArea": duel_area,
	})

static func _offer(reader: Cursor) -> Dictionary:
	var offer := {"frozen":reader.flag(), "edited":reader.i64(), "items":[]}
	for i in reader.u8():
		offer.items.append({"slot":reader.text(), "item":_item(reader)})
	offer["gold"] = reader.i64()
	offer["revision"] = reader.i64()
	return offer

static func social(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	match reader.u8():
		0:
			var members: Array = []
			for i in reader.u16():
				members.append(reader.text())
			return _done(reader, {"type": "party", "members": members})
		1:
			var id := reader.i32()
			var name := reader.text()
			var version := reader.i64()
			var mine := _offer(reader)
			var theirs := _offer(reader)
			var ready := reader.flag()
			var peer_ready := reader.flag()
			return _done(reader, {
				"type": "trade",
				"id": id,
				"name": name,
				"version": version,
				"mine": mine,
				"theirs": theirs,
				"ready": ready,
				"peerReady": peer_ready,
			})
		2:
			return _done(reader, {"type": "closed", "message": reader.text()})
		3:
			var id := reader.i32()
			var name := reader.text()
			return _done(reader, {"type": "invite", "id": id, "name": name})
		5:
			var id := reader.i32()
			var name := reader.text()
			return _done(reader, {"type": "trade_ask", "id": id, "name": name})
		6:
			return _done(reader, {"type": "account", "gm": reader.flag()})
		4:
			var inspect := {"type": "inspect"}
			if reader.flag():
				inspect["player"] = reader.i32()
			inspect["name"] = reader.text()
			var stats := {}
			for i in reader.u16():
				var stat := reader.text()
				stats[stat] = reader.i64()
			inspect["stats"] = stats
			var gear := {}
			for i in reader.u16():
				var slot := reader.text()
				gear[slot] = _item(reader)
			inspect["gear"] = gear
			return _done(reader, inspect)
		_:
			return null

static func _dialogue(reader: Cursor) -> Dictionary:
	if reader.flag():
		return {"text": reader.text()}
	return {}

static func _npc_ref(reader: Cursor) -> Dictionary:
	var flags := reader.u8()
	var reference := {}
	if flags & 1:
		reference["region"] = reader.text()
	if flags & 2:
		reference["npc"] = reader.i32()
	return reference

static func _reward(reader: Cursor) -> Dictionary:
	var flags := reader.u8()
	var reward := {}
	if flags & 1:
		reward["key"] = reader.text()
	if flags & 2:
		reward["tier"] = reader.i32()
	if flags & 4:
		reward["count"] = reader.i32()
	return reward

static func _dialogue_set(reader: Cursor) -> Dictionary:
	var flags := reader.u8()
	var dialogue := {}
	if flags & 1:
		dialogue["offer"] = _dialogue(reader)
	if flags & 2:
		dialogue["progress"] = _dialogue(reader)
	if flags & 4:
		dialogue["turnin"] = _dialogue(reader)
	if flags & 8:
		dialogue["done"] = _dialogue(reader)
	return dialogue

static func _objective(reader: Cursor) -> Dictionary:
	var flags := reader.u16()
	var objective := {}
	if flags & 1:
		objective["id"] = reader.text()
	if flags & 2:
		objective["type"] = reader.text()
	if flags & 4:
		objective["label"] = reader.text()
	if flags & 8:
		objective["item"] = reader.text()
	if flags & 16:
		objective["tier"] = reader.i32()
	if flags & 32:
		objective["count"] = reader.i32()
	if flags & 64:
		objective["consume"] = reader.flag()
	if flags & 128:
		objective["monster"] = reader.text()
	if flags & 256:
		objective["resource"] = reader.text()
	if flags & 512:
		objective["region"] = reader.text()
	if flags & 1024:
		objective["to"] = _npc_ref(reader)
	if flags & 2048:
		objective["quest"] = reader.text()
	if flags & 4096:
		objective["dialogue"] = _dialogue(reader)
	return objective

static func _rewards(reader: Cursor) -> Dictionary:
	var rewards := {"gold": reader.i64()}
	if reader.flag():
		var items: Array = []
		for i in reader.u16():
			if reader.flag():
				items.append(_reward(reader))
			else:
				items.append(null)
		rewards["items"] = items
	return rewards

static func _definition(reader: Cursor) -> Dictionary:
	var flags := reader.u16()
	var definition := {"ordered": reader.flag()}
	if flags & 1:
		definition["title"] = reader.text()
	if flags & 2:
		definition["summary"] = reader.text()
	if flags & 4:
		definition["active"] = reader.flag()
	if flags & 8:
		definition["giver"] = _npc_ref(reader)
	if flags & 16:
		definition["turnin"] = _npc_ref(reader)
	if flags & 32:
		var requires: Array = []
		for i in reader.u16():
			if reader.flag():
				requires.append(reader.text())
			else:
				requires.append(null)
		definition["requires"] = requires
	if flags & 64:
		var objectives: Array = []
		for i in reader.u16():
			if reader.flag():
				objectives.append(_objective(reader))
			else:
				objectives.append(null)
		definition["objectives"] = objectives
	if flags & 128:
		definition["rewards"] = _rewards(reader)
	if flags & 256:
		definition["dialogue"] = _dialogue_set(reader)
	if flags & 512:
		var market: Array = []
		for i in reader.u16():
			market.append({"weapon": reader.flag(), "lowest": reader.i32(), "highest": reader.i32()})
		definition["rewards"]["market"] = market
	return definition

static func _state(reader: Cursor) -> Dictionary:
	var state := {
		"state": reader.text(),
		"ready": reader.flag(),
	}
	var completed_at := reader.i64()
	if completed_at != 0:
		state["completed_at"] = completed_at
	var objectives := {}
	for i in reader.u16():
		var id := reader.text()
		objectives[id] = {
			"count": reader.i32(),
			"progress": reader.i32(),
			"complete": reader.flag(),
		}
	state["objectives"] = objectives
	return state

static func quests(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	var revision := reader.i32()
	var definitions := {}
	for i in reader.u16():
		var id := reader.text()
		definitions[id] = _definition(reader)
	var available: Array = []
	for i in reader.u16():
		available.append(reader.text())
	var states := {}
	for i in reader.u16():
		var id := reader.text()
		states[id] = _state(reader)
	var message := reader.text()
	return _done(reader, {
		"revision": revision,
		"definitions": definitions,
		"available": available,
		"states": states,
		"message": message,
	})

static func arena(payload: PackedByteArray) -> Variant:
	var reader := Cursor.new(payload)
	match reader.u8():
		0:
			var id := reader.i32()
			var name := reader.text()
			var until := reader.i64()
			return _done(reader, {"type": "invite", "id": id, "name": name, "until": until})
		1:
			var players: Array = []
			for i in reader.u16():
				var id := reader.i32()
				players.append({"id": id, "name": reader.text()})
			var matches: Array = []
			for i in reader.u16():
				var id := reader.i64()
				matches.append({"id": id, "title": reader.text()})
			var ranking: Array = []
			for i in reader.u16():
				var name := reader.text()
				ranking.append({
					"name": name,
					"rating": reader.i64(),
					"wins": reader.i64(),
					"losses": reader.i64(),
					"draws": reader.i64(),
				})
			return _done(reader, {"type": "list", "players": players, "matches": matches, "ranking": ranking})
		2:
			return _done(reader, {"type": "expired", "id": reader.i32()})
		3:
			return _done(reader, {"type": "return", "text": reader.text()})
		var tag when tag in [4,11]:
			var title := reader.text()
			var start := reader.i64()
			var end := reader.i64()
			var watch := reader.flag()
			var a := reader.i32()
			var b := reader.i32()
			# Both teams, each a list of id and name
			var teams: Array = []
			for i in 2 if tag==11 else 0:
				var team: Array = []
				for k in reader.u16():
					var id := reader.i32()
					team.append({"id": id, "name": reader.text()})
				teams.append(team)
			return _done(reader, {
				"teams": teams,
				"type": "enter",
				"title": title,
				"start": start,
				"end": end,
				"watch": watch,
				"a": a,
				"b": b,
			})
		5:
			return _done(reader, {"type": "notice", "text": reader.text()})
		6:
			var run_id := reader.i64()
			var result := reader.u8()
			var survival_ms := reader.i32()
			var kills := reader.i32()
			var damage := reader.i64()
			return _done(reader, {
				"type": "survival_result",
				"run_id": run_id,
				"result": result,
				"survival_ms": survival_ms,
				"kills": kills,
				"damage": damage,
			})
		7:
			return _done(reader, {
				"type": "survival_result",
				"run_id": reader.i64(),
				"result": reader.u8(),
				"survival_ms": reader.i32(),
				"kills": reader.i32(),
				"damage": reader.i64(),
				"highest_hit": reader.i32(),
				"damage_taken": reader.i64(),
				"place": reader.u8(),
			})
		8:
			var rows: Array = []
			for i in reader.u16():
				var row := {"name": reader.text(), "damage": reader.i64(), "survival_ms": reader.i32(), "kills": reader.i32(), "gear": []}
				for k in reader.u16():
					row.gear.append({"slot": reader.text(), "key": reader.text(), "tier": reader.u8()})
				rows.append(row)
			return _done(reader, {"type": "survival_ranking", "rows": rows})
		9:
			return _done(reader, {"type": "queue", "queued": reader.flag(), "waiting": reader.u16()})
		10:
			return _done(reader, {"type": "team_queue", "size": reader.u8(), "party": reader.flag(),
				"waiting": [reader.u16(), reader.u16(), reader.u16()]})
		12:
			var size := reader.u8()
			var rows: Array = []
			for i in reader.u16():
				rows.append({"name": reader.text(), "rating": reader.i64(), "wins": reader.i64(), "losses": reader.i64(), "draws": reader.i64()})
			return _done(reader, {"type": "ranking", "size": size, "rows": rows})
		_:
			return null
