extends Control
## A draft belongs to this page until the server accepts it.
signal changed(code: int)
signal create_requested
signal back_requested

const Style := preload("res://scripts/rpg_skin.gd")
const Look := preload("res://scripts/hero_style.gd")
const PRESETS := [0,0x10301101,0x20604202]
var character := LineEdit.new()
var region := OptionButton.new()
var feedback := Label.new()
var frames: Array[Button] = []
var choices := {}
var palettes := {}
var code := 0
var create: Button
var back: Button
var touched := {}

func _put(node: Control, rect: Rect2) -> void:
	add_child(node)
	node.position = rect.position
	node.size = rect.size

func _label(text: String, rect: Rect2) -> Label:
	var label := Style.heading(Label.new())
	label.text = text
	label.add_theme_font_size_override("font_size",18)
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_put(label,rect)
	return label

func _button(title: String, rect: Rect2, action: Callable) -> Button:
	var button := Button.new()
	Style.gild(button)
	button.text = title
	button.pressed.connect(action)
	_put(button,rect)
	return button

func _ready() -> void:
	Style.surface(self, Style.Surface.LEATHER, Rect2(0,115,464,336))
	_label("Name",Rect2(0,1,86,40))
	character.placeholder_text = "Character name"
	character.max_length = 24
	character.add_theme_stylebox_override("normal", Style.box(Color("1d100b"), Color("bc8e52"), 9))
	character.text_submitted.connect(func(_t): create_requested.emit())
	_put(character,Rect2(88,1,376,40))
	for i in 3:
		var b := _button(Look.OPTIONS[0][i],Rect2(157*i,55,150,43),_preset.bind(i))
		b.toggle_mode = true
		var active := Style.box(Color("315048"),Style.GOLD,6)
		active.set_border_width_all(2)
		for state in ["pressed","hover_pressed"]:
			b.add_theme_stylebox_override(state,active)
		frames.append(b)
	for field in range(1,5):
		var y := 128+44*(field-1)
		var title: String = ["Build","Face","Hair","Extra"][field-1]
		_label(title,Rect2(18,y,116,38))
		_button("‹",Rect2(132,y,42,38),_step.bind(field,-1)).tooltip_text = "Previous "+title.to_lower()
		_button("›",Rect2(402,y,42,38),_step.bind(field,1)).tooltip_text = "Next "+title.to_lower()
		var value := _label("",Rect2(176,y,224,38))
		value.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		value.add_theme_color_override("font_color",Style.PALE)
		choices[field] = value
	for field in range(Look.DYE,Look.EYES+1):
		var y := 310+44*(field-Look.DYE)
		_label(["Hair dye","Skin","Eyes"][field-Look.DYE],Rect2(18,y,114,34))
		var swatches: Array[Button] = []
		for i in Look.OPTIONS[field].size():
			var b := Button.new()
			b.toggle_mode = true
			b.mouse_default_cursor_shape = CURSOR_POINTING_HAND
			b.tooltip_text = Look.OPTIONS[field][i]
			b.pressed.connect(_choose.bind(field,i))
			var color := Look.swatch(field,i)
			for state in ["normal","pressed","hover","hover_pressed"]:
				var active: bool = "pressed" in state
				var tile := Style.box(color.lightened(.12) if "hover" in state else color,
					Style.GOLD if active else Color("855b38"))
				tile.set_corner_radius_all(17)
				tile.set_border_width_all(3 if active else 1)
				tile.shadow_color = Color("ac6328")
				tile.shadow_size = 3 if active else 0
				b.add_theme_stylebox_override(state,tile)
			_put(b,Rect2(134+40*i,y,32,32))
			swatches.append(b)
		palettes[field] = swatches
	_label("Start in",Rect2(0,461,100,39))
	region.add_item("First City",1)
	region.add_item("Living Wetlands",2)
	Style.gild(region)
	_put(region,Rect2(107,461,357,39))
	feedback.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	feedback.add_theme_font_size_override("font_size",15)
	feedback.add_theme_color_override("font_color",Style.PALE)
	_put(feedback,Rect2(0,501,466,33))
	back = _button("Back",Rect2(0,539,92,44),back_requested.emit)
	_button("Surprise me",Rect2(102,539,135,44),_randomize)
	create = _button("Create character",Rect2(247,539,217,44),create_requested.emit)
	Style.gild(create,true)

func begin(first: bool, start: int, suggestion: String) -> void:
	back.text = "Sign out" if first else "Back"
	character.text = suggestion
	region.select(1 if start==2 else 0)
	feedback.text = "Choose a name with 3–24 letters, numbers or underscores."
	create.disabled = false
	back.disabled = false
	touched.clear()
	code = 0
	_refresh()
	character.grab_focus()
	character.select_all()

func _preset(index: int) -> void:
	# Hand-picked options always win over the suggested starting look.
	for field in Look.OPTIONS.size():
		if not touched.has(field):
			code = Look.change(code,field,Look.value(PRESETS[index],field))
	_refresh()

func _step(field: int, delta: int) -> void:
	_choose(field,posmod(Look.value(code,field)+delta,Look.OPTIONS[field].size()))

func _choose(field: int, index: int) -> void:
	touched[field] = true
	code = Look.change(code,field,index)
	_refresh()

func _randomize() -> void:
	touched.clear()
	for field in Look.OPTIONS.size():
		code = Look.change(code,field,randi_range(0,Look.OPTIONS[field].size()-1))
	_refresh()

func _refresh() -> void:
	for i in frames.size():
		frames[i].set_pressed_no_signal(i==Look.value(code,Look.FRAME))
	for field in choices:
		choices[field].text = Look.OPTIONS[field][Look.value(code,field)]
	for field in palettes:
		for i in palettes[field].size():
			palettes[field][i].set_pressed_no_signal(i==Look.value(code,field))
	changed.emit(code)
