extends "res://scripts/rpg_window.gd"
## Shared bag, inspection text and drag targets for the bank and merchant.
const Goods := preload("res://scripts/town_goods.gd")
const Catalog := preload("res://scripts/item_catalog.gd")
const Cell := preload("res://scripts/inventory_slot.gd")
const DIM := Vector2(964,706)
var client: Node
var cells := {}
var selected := ""
var bag_title: Label
var status: Label
var detail: Label

func _label(rect: Rect2, font_size: int, ink := false) -> Label:
	var label := Label.new()
	window.add_child(label)
	label.position = rect.position
	label.size = rect.size
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.mouse_filter = MOUSE_FILTER_IGNORE
	label.add_theme_font_size_override("font_size",font_size)
	if ink:
		label.add_theme_color_override("font_color",RpgStyle.INK)
	else:
		RpgStyle.heading(label)
	return label

func _button(rect: Rect2, text: String, fn: Callable, primary := false) -> Button:
	var button := Button.new()
	window.add_child(button)
	RpgStyle.gild(button,primary)
	button.text = text
	button.position = rect.position
	button.size = rect.size
	button.pressed.connect(fn)
	return button

func _ready() -> void:
	super()
	heading.size = Vector2(830,44)
	close.position = Vector2(905,23)
	window.size = DIM
	RpgStyle.surface(window,RpgStyle.Surface.LEATHER,Rect2(24,66,550,350))
	RpgStyle.surface(window,RpgStyle.Surface.NICHE,Rect2(586,66,354,615))
	RpgStyle.surface(window,RpgStyle.Surface.PAPER,Rect2(24,425,550,169))
	bag_title = _label(Rect2(43,72,490,34),20)
	_grid("",Catalog.CAPACITY,7,Vector2(88,112),60)
	detail = _label(Rect2(34,601,535,32),18)
	status = _label(Rect2(34,635,535,39),16)
	status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART

func _grid(prefix: String, count: int, columns: int, origin: Vector2, pitch: int) -> void:
	for i in count:
		var cell := Cell.new()
		var id := prefix+str(i)
		window.add_child(cell)
		cell.position = origin+Vector2(i%columns,floori(i/float(columns)))*pitch
		cell.setup(self,id,Vector2.ONE*(pitch-4))
		cells[id] = cell

func _layout() -> void:
	if not visible or size.x < 32 or size.y < 32:
		return
	window.scale = Vector2.ONE*minf(1.,minf((size.x-28)/DIM.x,(size.y-28)/DIM.y))
	window.position = ((size-DIM*window.scale)*.5).round()
