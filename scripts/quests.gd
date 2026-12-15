extends RefCounted
## Definitions ported from content/quests.yml. Keep the 2D key even though the objective changed.
const Goods := preload("res://scripts/town_goods.gd")
enum State { NOT_STARTED, IN_PROGRESS, COMPLETED }
const HUNT := "wolf_pelts_for_hunter"
const DEFINITIONS := {
	HUNT:{
		"id":4001,"title":"Weapon Frames for the Hunter",
		"start":Goods.HUNTER,"finish":Goods.HUNTER,"contact":"Hunter",
		"start_text":"The creatures near town are carrying useful weapon-frame parts. Bring me 5 straight guards.",
		"incomplete_text":"You still need more straight guards.",
		"complete_text":"Good work. These parts will help outfit the town.",
		"hint":"Forest Wolves on Floating Island drop Straight Guards. You can also buy them at the Black Market.",
		"required":{"straight_guard":5},"gold":25,"rewards":{"razor_fang":1}
	}
}

static func valid(states: Variant) -> bool:
	if not states is Dictionary:
		return false
	for key in states:
		if not DEFINITIONS.has(key) or not states[key] is int or states[key] not in [State.IN_PROGRESS,State.COMPLETED]:
			return false
	return true

static func ready_to_finish(snapshot: Dictionary, key: String) -> bool:
	if snapshot.quests.get(key) != State.IN_PROGRESS:
		return false
	var required: Dictionary = DEFINITIONS[key].required
	for part in required:
		if Goods.count(snapshot.slots,part) < required[part]:
			return false
	return true

static func rewards(catalog: RefCounted, quest: Dictionary) -> String:
	var names := PackedStringArray(["%d gold" % quest.gold])
	for key in quest.rewards:
		names.append("%d × %s" % [quest.rewards[key],catalog.rows[key].tiers["1"].name])
	return "   ·   ".join(names)

static func apply(inv: RefCounted, d: Dictionary, cmd: Dictionary) -> String:
	var quest: Dictionary = DEFINITIONS.get(cmd.get("key"),{})
	if quest.is_empty():
		return "Unknown quest."
	var accepting: bool = cmd.action == "quest_accept"
	var npc: int = quest.start if accepting else quest.finish
	if npc != cmd.get("npc") or not inv.stations.has(npc) or not is_instance_valid(inv.player) or inv.player.defeated:
		return "Quest giver unavailable."
	if inv.player.global_position.distance_to(inv.stations[npc]) > Goods.REACH:
		return "Move closer to the quest giver."
	var state: int = d.quests.get(cmd.key,State.NOT_STARTED)
	if state == State.COMPLETED:
		return "You have already completed this quest."
	if accepting:
		if state != State.NOT_STARTED:
			return "You already have this quest."
		d.quests[cmd.key] = State.IN_PROGRESS
		return ""
	if state != State.IN_PROGRESS:
		return "Accept this quest first."
	if not Goods.consume(d.slots,quest.required):
		return quest.incomplete_text
	for item in quest.rewards:
		if not inv._store(d.slots,inv._mint(d,item,1,quest.rewards[item])):
			return "Make space in your bag for the reward."
	d.gold += quest.gold
	d.quests[cmd.key] = State.COMPLETED
	return ""
