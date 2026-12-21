extends "res://scripts/rpg_dialog.gd"

const EquipmentView := preload("res://scripts/equipment_view.gd")
var client: Node
var chat: Node
var peer := 0
var local_details := ""
var trade := {}
var mode := ""
var party := []
var invited := 0
var draft_gold := 0
var draft_item := {}
var draft_slot := ""

func _ready() -> void:
	super()
	chosen.connect(_choice)
	dismissed.connect(_dismiss)

func _send(action: String, data := {}) -> void:
	data.action = action
	data.id = peer
	if not trade.is_empty():
		data.version = trade.version
	if not chat.net.send_json(0x0603,data):
		chat.notice("Could not send request.")

func context(actor: Node3D, at := get_global_mouse_position()) -> void:
	if visible: return
	mode = "context"
	peer = int(actor.get_meta("peer_id",0))
	var title: String = actor.get_meta("inspect_name","Target")
	var choices := [{"id":"inspect","text":"Inspect"}]
	if peer:
		choices[0].text = "View profile"
		choices.append_array([{"id":"duel","text":"Challenge to duel"},{"id":"whisper","text":"Whisper"},
			{"id":"trade","text":"Trade"},{"id":"invite","text":"Invite to party"}])
		if not party.is_empty(): choices.append({"id":"leave","text":"Leave party"})
	else:
		peer = -int(actor.get_meta("server_id",0))
		local_details = "Health   %s / %s" % [actor.get_meta("inspect_hp",0),actor.get_meta("inspect_max",0)] if actor.has_meta("inspect_hp") else "Click again in the world to interact."
		if actor is PopulationActor: title = actor.display_name
	present(title,"",choices,375,at)

func duel(id: int, title: String) -> void:
	if not id:
		if mode=="duel": hide()
		invited = 0
	elif id!=invited and not visible and not get_tree().has_group("rpg_modal"):
		invited = id
		mode = "duel"
		present("Duel challenge",title+" challenges you to a duel.",
			[{"id":"fight","text":"Accept"},{"id":"refuse","text":"Decline"}],430)

func _dismiss() -> void:
	match mode:
		"trade","edit": _send("cancel")
		"invite": _send("decline")
		"duel": chat.net.duel_request(invited,0)

func _choice(action: Variant) -> void:
	if action is Dictionary:
		draft_item = action.item
		draft_slot = action.slot
		_edit()
		return
	match action:
		"inspect":
			if mode=="context" and peer:
				chat.net.send_json(0x0603,{"action":"inspect","id":-peer})
			else:
				present(heading.text,local_details,[],350)
		"fight","refuse": chat.net.duel_request(invited,int(action=="fight"))
		"duel": chat.net.duel_request(peer)
		"whisper":
			if not chat.handles.has(peer):
				chat.notice("Player unavailable.")
				return
			chat.target(peer)
			chat._choose("whisper",true)
		"edit":
			draft_gold = trade.mine.gold
			draft_slot = trade.mine.get("slot","")
			draft_item = trade.mine.get("item",{})
			_edit()
		"offer": _send("offer",{"slot":draft_slot,"uid":draft_item.get("uid",0),"gold":draft_gold})
		"back": _show_trade()
		"confirm","cancel","accept","decline","invite","trade","leave": _send(action)

func _item(item: Dictionary) -> String:
	if item.is_empty(): return "No item"
	return "T%d  %s" % [item.tier,chat.net.state.inventory.catalog.title(item)]

func _row(item: Dictionary, label: String, action: Variant) -> Dictionary:
	return {"id":action,"text":label+_item(item),"item":item,"icon":chat.net.state.inventory.catalog.icon(item)}

func receive(data: Dictionary) -> void:
	match data.type:
		"party":
			party = data.members
			chat.notice("Party disbanded or left." if party.is_empty() else "Party  ·  "+", ".join(party)+"   /leaveparty")
		"invite":
			if visible or get_tree().has_group("rpg_modal"):
				chat.net.send_json(0x0603,{"action":"decline","id":data.id})
				return
			mode = "invite"
			peer = data.id
			present("Party invitation","Join "+data.name+"'s party?  ·  30 seconds",
				[{"id":"accept","text":"Join party"},{"id":"decline","text":"Decline"}],440)
			var inviter := peer
			get_tree().create_timer(30).timeout.connect(func():
				if mode=="invite" and peer==inviter: hide())
		"inspect":
			if visible: return
			mode = "inspect"
			var lines := ["Health    %d / %d" % [data.stats.health,data.stats.maximum_health]]
			for stat in data.stats:
				if stat not in ["health","maximum_health","max_hp"]:
					lines.append(stat.capitalize()+"    "+str(data.stats[stat]))
			if not data.has("player"):
				present(data.name.capitalize(),"\n".join(lines),[],420)
				return
			client = chat.net.state.inventory
			present(data.name,"",[],866)
			paper.hide()
			var row := Control.new()
			stack.add_child(row)
			var equipment := Panel.new()
			RpgStyle.frame(equipment)
			equipment.size = Vector2(500,534)
			row.add_child(equipment)
			var portrait := preload("res://scripts/hero_portrait.gd").new()
			var cells := {}
			EquipmentView.build(equipment,self,portrait,cells,true)
			portrait.build()
			portrait.mannequin.set_look(chat.net.appearances.get(data.player,{}).get("look",0))
			var worn: Dictionary = client.catalog.look(data.gear)
			portrait.dress(worn)
			var locked := not preload("res://scripts/equipment.gd").can_shield(worn.main_hand[0])
			for slot in cells:
				cells[slot].display(data.gear.get(slot,{}),false,locked and slot=="off_hand")
			var drawer := Panel.new()
			drawer.name = "StatsDrawer"
			var figures := {}
			var tab := EquipmentView.build_stats(equipment,drawer,figures,_toggle_profile.bind(equipment,drawer))
			tab.name = "StatsTab"
			EquipmentView.show_stats(figures,worn,client.catalog.rows,data.stats)
			_toggle_profile(equipment,drawer)
			visibility_changed.connect(func():
				if is_instance_valid(row): row.queue_free(),CONNECT_ONE_SHOT)
		"trade":
			if trade.is_empty() and (visible or get_tree().has_group("rpg_modal")):
				chat.net.send_json(0x0603,{"action":"cancel","id":data.id})
				return
			peer = data.id
			trade = data
			_show_trade()
		"closed":
			if mode in ["edit","trade"]: hide()
			trade = {}
			chat.notice(data.message)

func _toggle_profile(equipment: Panel, drawer: Panel) -> void:
	EquipmentView.set_open(drawer,equipment.get_node("StatsTab"),not drawer.visible)
	var extra := 292 if drawer.visible else 86
	equipment.position.x = extra
	equipment.get_parent().custom_minimum_size = Vector2(500+extra,534)
	requested_width = 500+extra+74
	_layout()

func _show_trade() -> void:
	mode = "trade"
	var lines := []
	for side in ["mine","theirs"]:
		var offer: Dictionary = trade[side]
		var ready: bool = trade.ready if side=="mine" else trade.peerReady
		lines.append("%s%s\n%s   ·   %d gold" % ["You" if side=="mine" else trade.name,
			"   ✓ Confirmed" if ready else "",_item(offer.get("item",{})),offer.gold])
	var empty: bool = not trade.mine.has("item") and not trade.theirs.has("item") and trade.mine.gold+trade.theirs.gold==0
	present("Trade with "+trade.name,"\n\n".join(lines),[{"id":"edit","text":"Change offer"},
		{"id":"confirm","text":"Confirm exchange","disabled":trade.ready or empty},
		{"id":"cancel","text":"Cancel trade"}],500)

func _edit() -> void:
	mode = "edit"
	var bag: Dictionary = chat.net.state.inventory.snapshot
	var choices := [{"id":"offer","text":"Set offer"},{"id":"back","text":"Back"},
		{"id":{"slot":"","item":{}},"text":"Remove item"}]
	for slot in bag.slots:
		var item: Dictionary = bag.slots[slot]
		if str(slot).is_valid_int() and item.key!="venom_extractor":
			choices.append(_row(item,"",{"slot":slot,"item":item}))
	present("Your offer",_item(draft_item)+"\nSelect one full stack and set gold.",choices,520)
	var coins := SpinBox.new()
	coins.max_value = bag.gold
	coins.prefix = "Gold"
	coins.value = draft_gold
	coins.value_changed.connect(func(value): draft_gold=int(value))
	stack.add_child(coins)
	stack.move_child(coins,1)

func _input(event: InputEvent) -> void:
	if not visible: return
	if event is InputEventKey and event.pressed and mode=="duel":
		if event.keycode in [chat.bindings.key(KEY_F6),chat.bindings.key(KEY_F7)]:
			choose(0 if event.keycode==chat.bindings.key(KEY_F6) else 1)
			get_viewport().set_input_as_handled()
			return
	if mode=="edit" and get_viewport().gui_get_focus_owner() is LineEdit and event is InputEventKey and event.keycode!=KEY_ESCAPE:
		return
	super(event)
