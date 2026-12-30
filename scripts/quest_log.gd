extends "res://scripts/rpg_dialog.gd"
const Quests := preload("res://scripts/quests.gd")
const Goods := preload("res://scripts/town_goods.gd")
var client: Node

func open() -> void:
	if client.remote:
		if not client.quests_changed.is_connected(_online):
			client.quests_changed.connect(_online)
		_present_online()
		return
	var states: Dictionary = client.snapshot.get("quests",{})
	if states.is_empty():
		present("Quests","No quests yet. Visit the Hunter in Greenmarch, south of the square between the bank and crafting bench.",[{"id":"close","text":"Close"}])
		return
	present("Quests","",[],570)
	for key in states:
		if not Quests.DEFINITIONS.has(key):
			continue
		var quest: Dictionary = Quests.DEFINITIONS[key]
		var complete: bool = states[key] == Quests.State.COMPLETED
		var ready := Quests.ready_to_finish(client.snapshot,key)
		_line(quest.title,20,true)
		var stage := "Completed" if complete else ("In progress   ·   Ready to turn in" if ready else "In progress")
		_line(stage,17,true).add_theme_color_override("font_color",Color("a4dc90") if complete or ready else Color("ffae68"))
		_line(quest.complete_text if complete else quest.start_text)
		for part in quest.required:
			var required: int = quest.required[part]
			var held := required if complete else mini(required,Goods.count(client.snapshot.slots,part))
			_item(part,"%d / %d" % [held,required])
			var bar := ProgressBar.new()
			bar.max_value = required
			bar.value = held
			bar.show_percentage = false
			bar.custom_minimum_size.y = 12
			bar.add_theme_stylebox_override("background",RpgStyle.box(RpgStyle.INK,Color("946a32")))
			bar.add_theme_stylebox_override("fill",RpgStyle.box(Color("456732"),Color("eac47a")))
			stack.add_child(bar)
		if not complete:
			_line("Return to the %s in Greenmarch." % quest.contact if ready else quest.hint)
		_line(("Received" if complete else "Reward")+"    "+Quests.rewards(client.catalog,quest),18,true)

func _online(_view: Dictionary = {}) -> void:
	if visible:
		_present_online()

func _present_online() -> void:
	var states: Dictionary = client.quest_data.get("states", {})
	if states.is_empty():
		present("Quests", "No active or completed quests yet. Look for a ! above someone in need.", [{"id": "close", "text": "Close"}])
		return
	present("Quests", "", [], 580)
	for quest in states:
		var def: Dictionary = client.quest_definition(quest)
		if def.is_empty():
			continue
		var state: Dictionary = states[quest]
		var complete: bool = state.get("state", "") == "completed"
		var ready: bool = state.get("ready", false)
		_line(String(def.get("title", quest)), 20, true)
		var stage := "Completed" if complete else ("In progress   ·   Ready to turn in" if ready else "In progress")
		_line(stage, 17, true).add_theme_color_override("font_color", Color("a4dc90") if complete or ready else Color("ffae68"))
		_line(String(def.get("summary", "")))
		for objective in def.get("objectives", []):
			var row: Dictionary = state.get("objectives", {}).get(objective.get("id", ""), {})
			var count := int(row.get("count", 1))
			var progress := int(row.get("progress", 0))
			_line(String(objective.get("label", objective.get("id", ""))) + "    %d / %d" % [progress, count])
			_bar(progress, count)
			if not complete and row.get("complete",false) and objective.get("type") == "talk":
				var advice := String(objective.get("dialogue",{}).get("text",""))
				if not advice.is_empty():
					_line(advice, 16, false)
		_line(("Received" if complete else "Reward") + "    " + _rewards(def), 18, true)
		_line("—", 16, false)
	var button := Button.new()
	button.text = "  Close"
	RpgStyle.gild(button)
	button.pressed.connect(cancel)
	stack.add_child(button)

func _bar(value: int, maximum: int) -> void:
	var bar := ProgressBar.new()
	bar.max_value = maxi(maximum, 1)
	bar.value = clampi(value, 0, bar.max_value)
	bar.show_percentage = false
	bar.custom_minimum_size.y = 12
	bar.add_theme_stylebox_override("background", RpgStyle.box(RpgStyle.INK, Color("946a32")))
	bar.add_theme_stylebox_override("fill", RpgStyle.box(Color("456732"), Color("eac47a")))
	stack.add_child(bar)

func _rewards(def: Dictionary) -> String:
	var rewards: Dictionary = def.get("rewards", {})
	var parts: PackedStringArray = PackedStringArray(["%d gold" % int(rewards.get("gold", 0))])
	for item in rewards.get("items", []):
		parts.append("%d × %s" % [int(item.get("count", 1)), _name(String(item.get("key", "")), int(item.get("tier", 1)))])
	for item in rewards.get("market", []):
		var tiers := "T%d" % item.lowest if item.lowest == item.highest else "T%d–%d" % [item.lowest, item.highest]
		parts.append("%s %s" % [tiers, "weapon" if item.weapon else "gear from the Black Market"])
	return "   ·   ".join(parts)

func _name(key: String, tier: int) -> String:
	if client.catalog.rows.has(key):
		var tiers: Dictionary = client.catalog.rows[key].tiers
		return String(tiers.get(str(tier), tiers.get("1", {})).get("name", key.replace("_", " ").capitalize()))
	return key.replace("_", " ").capitalize()

func _line(text: String, pt := 15, bold := false, parent: Control = null) -> Label:
	var label := Label.new()
	label.text = text
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.add_theme_font_size_override("font_size",pt)
	label.add_theme_color_override("font_color",RpgStyle.GOLD if bold else RpgStyle.PALE)
	if bold:
		label.add_theme_font_override("font",RpgStyle.font())
	(parent if parent else stack).add_child(label)
	return label

func _item(key: String, quantity: String) -> void:
	var row := HBoxContainer.new()
	stack.add_child(row)
	var icon := ItemIcon.new()
	var item := {"key":key,"tier":1}
	icon.display(client.catalog.icon(item),item)
	icon.mouse_filter = MOUSE_FILTER_PASS
	icon.custom_minimum_size = Vector2(40,40)
	icon.size_flags_vertical = SIZE_SHRINK_CENTER
	row.add_child(icon)
	var label := _line(client.catalog.rows[key].tiers["1"].name+"    "+quantity,18,true,row)
	label.size_flags_horizontal = SIZE_EXPAND_FILL
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER

func _input(event: InputEvent) -> void:
	if visible and not _chatting() and event is InputEventKey and event.pressed and not event.echo and event.keycode == Controls.key(KEY_Q):
		get_viewport().set_input_as_handled()
		cancel()
		return
	super(event)
