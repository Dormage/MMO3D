extends "res://scripts/rpg_dialog.gd"

const EquipmentView := preload("res://scripts/equipment_view.gd")
var client: Node
var profile_id := 0
var profile_cells := {}
var profile_figures := {}
var profile_portrait: Control
var chat: Node
var peer := 0
var local_details := ""
const TradeWindow := preload("res://scripts/trade_window.gd")
var exchange: TradeWindow
const ChestWindow := preload("res://scripts/chest_window.gd")
var loot: ChestWindow
var mode := ""
var party := []
var invited := 0
func _ready() -> void:
	super()
	chosen.connect(_choice)
	dismissed.connect(_dismiss)

func _send(action: String, data := {}) -> void:
	data.action = action
	data.id = peer
	if not chat.net.social_request(data):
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
		if chat.net.guild and chat.net.guild.can_invite(title): choices.append({"id":"guild","text":"Invite to guild"})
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
	elif id!=invited and not visible and not window_open(get_tree()):
		invited = id
		mode = "duel"
		present("Duel challenge",title+" challenges you to a duel.",
			[{"id":"fight","text":"Accept"},{"id":"refuse","text":"Decline"}],430)

func _dismiss() -> void:
	match mode:
		"invite": _send("decline")
		"trade_ask": _send("cancel")
		"duel": chat.net.duel_request(invited,0)

func _choice(action: Variant) -> void:
	match action:
		"inspect":
			if mode=="context" and peer:
				mode = "await_inspect"
				chat.net.social_request({"action":"inspect","id":-peer})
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
		"guild": chat.net.guild_request("invite",peer)
		"accept","decline","invite","trade","leave","cancel": _send(action)

func receive(data: Dictionary) -> void:
	match data.type:
		"party":
			party = data.members
			chat.notice("Party disbanded or left." if party.is_empty() else "Party  ·  "+", ".join(party)+"   /leaveparty")
		"invite":
			if visible or window_open(get_tree()):
				chat.net.social_request({"action":"decline","id":data.id})
				return
			mode = "invite"
			peer = data.id
			present("Party invitation","Join "+data.name+"'s party?  ·  30 seconds",
				[{"id":"accept","text":"Join party"},{"id":"decline","text":"Decline"}],440)
			var inviter := peer
			get_tree().create_timer(30).timeout.connect(func():
				if mode=="invite" and peer==inviter: hide())
		"trade_ask":
			if visible or window_open(get_tree()):
				chat.net.social_request({"action":"cancel","id":data.id})
				chat.notice(data.name+" wanted to trade, but you had a window open.")
				return
			mode = "trade_ask"
			peer = data.id
			# Asking back is how the server knows the request was accepted.
			present("Trade request",data.name+" wants to trade with you.",
				[{"id":"trade","text":"Accept"},{"id":"cancel","text":"Decline"}],430)
			var asker := peer
			get_tree().create_timer(30).timeout.connect(func():
				if mode=="trade_ask" and peer==asker: hide())
		"inspect":
			if visible:
				if profile_id and data.get("player",0)==profile_id:
					_refresh_profile(data)
				return
			# A refresh reply can arrive after the player closed the window.
			if mode!="await_inspect" or data.get("player",peer)!=peer: return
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
			leather.hide()
			var row := Control.new()
			stack.add_child(row)
			var equipment := Panel.new()
			RpgStyle.frame(equipment)
			equipment.size = Vector2(500,534)
			row.add_child(equipment)
			profile_id = data.player
			profile_portrait = preload("res://scripts/hero_portrait.gd").new()
			EquipmentView.build(equipment,self,profile_portrait,profile_cells,true)
			profile_portrait.build()
			var drawer := Panel.new()
			drawer.name = "StatsDrawer"
			var tab := EquipmentView.build_stats(equipment,drawer,profile_figures,_toggle_profile.bind(equipment,drawer))
			tab.name = "StatsTab"
			_refresh_profile(data)
			_toggle_profile(equipment,drawer)
			visibility_changed.connect(func():
				profile_id = 0
				profile_cells.clear()
				profile_figures.clear()
				profile_portrait = null
				if is_instance_valid(row): row.queue_free(),CONNECT_ONE_SHOT)
		"trade":
			if not exchange:
				exchange = TradeWindow.new()
				exchange.net = chat.net
				exchange.client = chat.net.state.inventory
				get_parent().add_child(exchange)
			if exchange.trade.is_empty() and (visible or window_open(get_tree())):
				chat.net.social_request({"action":"cancel","id":data.id})
				chat.notice("Close your other window to trade.")
				return
			exchange.receive(data)
		"closed":
			if exchange: exchange.finish()
			chat.notice(data.message)

func chest(data: Dictionary) -> void:
	if not loot:
		if data.closed: return
		loot = ChestWindow.new()
		loot.net = chat.net
		loot.client = chat.net.state.inventory
		get_parent().add_child(loot)
	loot.receive(data)

func equipment_changed(id: int) -> void:
	# Ask for authoritative stats only when the inspected peer changes gear.
	if id == profile_id and visible:
		chat.net.social_request({"action":"inspect","id":-id})

func _refresh_profile(data: Dictionary) -> void:
	var worn: Dictionary = client.catalog.look(data.gear)
	profile_portrait.mannequin.set_look(chat.net.appearances.get(profile_id,{}).get("look",0))
	profile_portrait.dress(worn)
	var locked := not preload("res://scripts/equipment.gd").can_shield(worn.get("main_hand",[""])[0])
	for slot in profile_cells:
		profile_cells[slot].display(data.gear.get(slot,{}),false,locked and slot=="off_hand")
	EquipmentView.show_stats(profile_figures,worn,client.catalog.rows,data.stats)

func _toggle_profile(equipment: Panel, drawer: Panel) -> void:
	EquipmentView.set_open(drawer,equipment.get_node("StatsTab"),not drawer.visible)
	var extra := 292 if drawer.visible else 86
	equipment.position.x = extra
	equipment.get_parent().custom_minimum_size = Vector2(500+extra,534)
	requested_width = 500+extra+74
	_layout()

func _input(event: InputEvent) -> void:
	if not visible: return
	if event is InputEventKey and event.pressed and mode=="duel":
		if event.keycode in [chat.bindings.key(KEY_F6),chat.bindings.key(KEY_F7)]:
			choose(0 if event.keycode==chat.bindings.key(KEY_F6) else 1)
			get_viewport().set_input_as_handled()
			return
	super(event)
