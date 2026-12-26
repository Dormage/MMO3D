extends "res://scripts/rpg_window.gd"
const ItemIcon := preload("res://scripts/item_icon.gd")

const Goods := preload("res://scripts/town_goods.gd")
var recipe := Goods.SAWMILL
const DIM := Vector2(782,432)
var client: Node
var station := 0
var purse: Label
var stock: Label
var status: Label
var action := Button.new()
var progress := ProgressBar.new()
var icons := []
var quantities: Array[Label] = []
var chances: Array[Label] = []
var busy := false
var started := 0

func _label(text: String, rect: Rect2, font_size: int, color := RpgStyle.PALE) -> Label:
	var label := Label.new()
	window.add_child(label)
	label.position = rect.position
	label.size = rect.size
	label.text = text
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.add_theme_font_override("font",RpgStyle.font())
	label.add_theme_font_size_override("font_size",font_size)
	label.add_theme_color_override("font_color",color)
	return label

func _icon(key: String, tier: int, at: Vector2, width: float) -> void:
	var item := {"key":key,"tier":tier,"count":1}
	var icon := ItemIcon.new()
	icons.append(icon)
	window.add_child(icon)
	icon.position = at
	icon.size = Vector2.ONE*width
	icon.mouse_filter = MOUSE_FILTER_PASS
	icon.follow_hover(icon)
	icon.display(client.catalog.icon(item),item)

func _position_key() -> String:
	return "refiner_"+recipe.input

func _ready() -> void:
	super()
	window.size = DIM
	heading.size = Vector2(712,55)
	close.position = Vector2(727,18)
	purse = _label("",Rect2(476,18,215,34),18,RpgStyle.GOLD)
	RpgStyle.surface(window,RpgStyle.Surface.LEATHER,Rect2(22,65,738,132))
	_icon(recipe.input,1,Vector2(45,82),92)
	_label(client.catalog.MATERIALS[recipe.input][1]+"  ×1",Rect2(150,83,225,32),17 if recipe==Goods.ESSENCE else 22,RpgStyle.GOLD)
	stock = _label("",Rect2(150,121,195,32),17)
	window.add_child(action)
	action.position = Vector2(389,88)
	action.size = Vector2(335,52)
	RpgStyle.gild(action,true)
	action.text = "Smelt" if recipe.input=="ore" else "Refine"
	action.pressed.connect(refine)
	window.add_child(progress)
	progress.position = Vector2(390,151)
	progress.size = Vector2(333,10)
	progress.show_percentage = false
	progress.add_theme_stylebox_override("background",RpgStyle.box(Color("301807"),Color("865534")))
	progress.add_theme_stylebox_override("fill",RpgStyle.box(Color("b66eff") if recipe==Goods.ESSENCE else Color("e9a443"),RpgStyle.GOLD))
	for i in recipe.outputs.size():
		var x: int = 25+i*122
		var key: String = recipe.outputs[i]
		_label(key.trim_prefix("knowledge_").get_slice("_",0).capitalize(),Rect2(x,207,122,26),16)
		_icon(key,i+1,Vector2(x+23,239),76)
		quantities.append(_label("×0",Rect2(x,316,122,27),20))
		chances.append(_label("",Rect2(x,345,122,23),15,RpgStyle.MUTED))
	status = _label("",Rect2(22,378,738,31),16,RpgStyle.GOLD)
	client.snapshot_changed.connect(_refresh)
	set_process(false)

func open(id: int) -> void:
	station = id
	var index: int = id-recipe.first
	heading.text = "%s   ·   Level %d" % [recipe.name,index+1]
	for i in chances.size():
		chances[i].text = "%s%%  ×%d" % [Goods.REFINING.chances[index][i],Goods.REFINING.amounts[i]]
	move_to_front()
	show()
	_layout()
	_refresh()
	if not busy:
		status.text = ""
		_show_yield(false)

func _show_yield(reveal := true) -> void:
	var results: Array = client.snapshot.get(recipe.result,[])
	for i in quantities.size():
		var n: int = results[i] if reveal and i < results.size() else 0
		icons[i+1].modulate.a = 1.0 if n else .3
		quantities[i].text = "×%d" % n
		quantities[i].add_theme_color_override("font_color",RpgStyle.GOLD if n else RpgStyle.MUTED)

func _refresh() -> void:
	var available := Goods.count(client.snapshot.slots,recipe.input)
	purse.text = "%d gold" % client.snapshot.gold
	stock.text = "%d in your bag" % available
	icons[0].modulate.a = 1.0 if available else .3
	action.disabled = busy or available < 1

func refine() -> void:
	if busy or action.disabled or not visible:
		return
	busy = true
	_refresh()
	started = Time.get_ticks_msec()
	set_process(true)
	status.text = {"ore":"Smelting ore…","knowledge_essence":"Distilling essence…","wood_log":"Sawing timber…"}[recipe.input]
	_show_yield(false)
	for label in quantities:
		label.text = "…"
	var error: String = client.trade({"action":recipe.action,"station":station,"rev":client.snapshot.rev})
	if client.remote and error == "Waiting for server.":
		error = await client.remote.completed
	if not error:
		var remaining := Goods.REFINING.duration_ms-(Time.get_ticks_msec()-started)
		if remaining > 0:
			await get_tree().create_timer(remaining*.001).timeout
	set_process(false)
	progress.value = 0
	busy = false
	_show_yield(error.is_empty())
	status.text = ""
	if error:
		status.text = error
	_refresh()

func _process(_delta: float) -> void:
	progress.value = 100.0*(Time.get_ticks_msec()-started)/Goods.REFINING.duration_ms

func _layout() -> void:
	if not visible:
		return
	window.scale = Vector2.ONE*minf(1.,minf(size.x/DIM.x,size.y/DIM.y)*.96)
	_center()

func _input(event: InputEvent) -> void:
	if visible and event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		cancel()
