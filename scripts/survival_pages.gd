extends RefCounted
## The survival arena's result and leaderboard, drawn into the arena manager's dialog.
const Style := preload("res://scripts/rpg_skin.gd")
const ItemIcon := preload("res://scripts/item_icon.gd")
const SLOTS := ["main_hand","off_hand","helmet","chest","legs","boots","neck","ring","ring2"]
## A fight ends in the middle of clicking and key presses. Ignore those for a moment.
const SETTLE_MS := 700
const COLUMNS := [["#",34,HORIZONTAL_ALIGNMENT_RIGHT],["Name",150,HORIZONTAL_ALIGNMENT_LEFT],["Damage",84,HORIZONTAL_ALIGNMENT_RIGHT],
	["Kills",50,HORIZONTAL_ALIGNMENT_RIGHT],["Time",62,HORIZONTAL_ALIGNMENT_RIGHT],["Gear",0,HORIZONTAL_ALIGNMENT_LEFT]]

static func grouped(value: int) -> String:
	var text := str(absi(value))
	var at := text.length()-3
	while at > 0:
		text = text.insert(at,",")
		at -= 3
	return ("-" if value<0 else "")+text

static func _label(text: String, size: int, color: Color, align := HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	var label := Label.new()
	label.text = text
	label.horizontal_alignment = align
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.add_theme_font_size_override("font_size",size)
	label.add_theme_color_override("font_color",color)
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return label

## Name and value of each statistic. A server without the full statistics sends only some.
static func figures(data: Dictionary) -> Array:
	var seconds := maxf(float(data.survival_ms)/1000.0,.01)
	var rows := [
		["Mobs killed",grouped(data.kills)],
		["Kills per minute","%.1f" % (data.kills*60.0/seconds)],
		["Damage dealt",grouped(data.damage)],
		["Damage per second","%.1f" % (data.damage/seconds)]]
	if data.has("highest_hit"):
		rows.append(["Highest single hit",grouped(data.highest_hit)])
		rows.append(["Damage taken",grouped(data.damage_taken)])
	rows.append(["Time survived","%.1f s" % seconds])
	return rows

static func result(dialog: Control, data: Dictionary) -> void:
	dialog.present("Survival Arena  ·  Result","",[],480)
	var survived := int(data.result)==1
	var verdict := _label("Survived" if survived else "Defeated",24,Color("a4dc90") if survived else Color("ff9a78"),HORIZONTAL_ALIGNMENT_CENTER)
	verdict.add_theme_font_override("font",Style.font())
	dialog.stack.add_child(verdict)
	if int(data.get("place",0))>0:
		dialog.stack.add_child(_label("Number %d on the leaderboard" % data.place,17,Style.GOLD,HORIZONTAL_ALIGNMENT_CENTER))
	for row in figures(data):
		var line := HBoxContainer.new()
		line.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var name := _label(row[0],16,Style.PALE)
		name.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		line.add_child(name)
		line.add_child(_label(row[1],17,Style.GOLD,HORIZONTAL_ALIGNMENT_RIGHT))
		dialog.stack.add_child(line)
	_button(dialog,"Return to world",dialog.cancel)
	dialog.hold(SETTLE_MS)

static func ranking(dialog: Control, rows: Array, catalog: RefCounted, back: Callable) -> void:
	dialog.present("Survival Arena  ·  Top 50","",[],866)
	if rows.is_empty():
		dialog.stack.add_child(_label("No finished runs yet. Be the first.",16,Style.PALE))
	else:
		var head := []
		for column in COLUMNS:
			head.append(_label(column[0],14,Color("c9ad85"),column[2]))
		dialog.stack.add_child(_row(head))
	for i in rows.size():
		var run: Dictionary = rows[i]
		var gear := HBoxContainer.new()
		gear.add_theme_constant_override("separation",3)
		var worn := {}
		for piece in run.gear:
			worn[piece.slot] = {"key":piece.key,"tier":piece.tier}
		for slot in SLOTS:
			if worn.has(slot) and catalog.rows.has(worn[slot].key):
				var icon := ItemIcon.new()
				icon.custom_minimum_size = Vector2(32,32)
				icon.display(catalog.icon(worn[slot]),worn[slot])
				# Hovering shows the item's own tooltip
				icon.mouse_filter = Control.MOUSE_FILTER_PASS
				gear.add_child(icon)
		var tone: Color = Style.GOLD if i<3 else Style.PALE
		var values := [str(i+1),run.name,grouped(run.damage),grouped(run.kills),"%.1f s" % (run.survival_ms/1000.0)]
		var cells := []
		for k in values.size():
			cells.append(_label(values[k],16,tone,COLUMNS[k][2]))
		cells[1].text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		cells.append(gear)
		dialog.stack.add_child(_row(cells))
	_button(dialog,"Back",back)

static func _button(dialog: Control, text: String, fn: Callable) -> void:
	var button := Button.new()
	button.text = text
	button.custom_minimum_size.y = 40
	Style.gild(button)
	button.pressed.connect(fn)
	dialog.stack.add_child(button)

static func _row(cells: Array) -> HBoxContainer:
	var line := HBoxContainer.new()
	line.add_theme_constant_override("separation",14)
	line.custom_minimum_size.y = 24
	for i in cells.size():
		cells[i].custom_minimum_size.x = COLUMNS[i][1]
		if i==cells.size()-1:
			cells[i].size_flags_horizontal = Control.SIZE_EXPAND_FILL
		line.add_child(cells[i])
	return line
