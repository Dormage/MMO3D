extends "res://scripts/rpg_dialog.gd"
const Quests := preload("res://scripts/quests.gd")
const Goods := preload("res://scripts/town_goods.gd")
var client: Node

func open() -> void:
	var states: Dictionary = client.snapshot.get("quests",{})
	if states.is_empty():
		present("Quests","No quests yet. Visit the Hunter in Walled Town, south of the square between the bank and crafting bench.",[{"id":"close","text":"Close"}])
		return
	present("Quests","",[],570)
	for key in states:
		if not Quests.DEFINITIONS.has(key):
			continue
		var quest: Dictionary = Quests.DEFINITIONS[key]
		var complete: bool = states[key] == Quests.State.COMPLETED
		var ready := Quests.ready_to_finish(client.snapshot,key)
		_line(quest.title,23,true)
		var stage := "Completed" if complete else ("In progress   ·   Ready to turn in" if ready else "In progress")
		_line(stage,17,true).add_theme_color_override("font_color",Color("315324") if complete or ready else Color("8c3d12"))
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
			_line("Return to the %s in Walled Town." % quest.contact if ready else quest.hint)
		_line(("Received" if complete else "Reward")+"    "+Quests.rewards(client.catalog,quest),18,true)

func _line(text: String, pt := 17, bold := false, parent: Control = null) -> Label:
	var label := Label.new()
	label.text = text
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.add_theme_font_size_override("font_size",pt)
	label.add_theme_color_override("font_color",RpgStyle.INK)
	if bold:
		label.add_theme_font_override("font",RpgStyle.font())
	(parent if parent else stack).add_child(label)
	return label

func _item(key: String, quantity: String) -> void:
	var row := HBoxContainer.new()
	stack.add_child(row)
	var icon := TextureRect.new()
	icon.texture = client.catalog.icon({"key":key})
	icon.set_meta("inspect_item",{"key":key,"tier":1})
	icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	icon.custom_minimum_size = Vector2(44,40)
	row.add_child(icon)
	var label := _line(client.catalog.rows[key].tiers["1"].name+"    "+quantity,18,true,row)
	label.size_flags_horizontal = SIZE_EXPAND_FILL
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER

func _input(event: InputEvent) -> void:
	if visible and event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_Q:
		get_viewport().set_input_as_handled()
		cancel()
		return
	super(event)
