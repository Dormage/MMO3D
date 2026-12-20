extends Control
## One line per resting order, in execution priority. No trader identities.
const Style := preload("res://scripts/rpg_skin.gd")
signal selected(id: int)
signal back
var columns := []
var heading: Label

func _label(text:String,x:int,y:int,width:int) -> Label:
	var label := Label.new()
	add_child(label)
	label.position = Vector2(x,y)
	label.size = Vector2(width,30)
	label.text = text
	label.add_theme_font_override("font",Style.font())
	label.add_theme_font_size_override("font_size",18)
	label.add_theme_color_override("font_color",Style.INK)
	label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	return label

func _ready() -> void:
	Style.surface(self,Style.Surface.PAPER)
	heading = _label("",18,17,492)
	var close := Button.new()
	add_child(close)
	close.position = Vector2(525,11)
	close.size = Vector2(146,36)
	Style.gild(close)
	close.text = "Back to list"
	close.pressed.connect(func(): back.emit())
	for i in 2:
		var x := 14+i*334
		var title := _label("Sell orders" if i==0 else "Buy orders",x+5,57,300)
		title.add_theme_color_override("font_color",Color("832f24" if i==0 else "28533d"))
		_label("Gold each",x+5,87,125)
		_label("Qty",x+136,87,52)
		var scroll := ScrollContainer.new()
		add_child(scroll)
		scroll.position = Vector2(x,116)
		scroll.size = Vector2(324,325)
		scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
		var rows := VBoxContainer.new()
		scroll.add_child(rows)
		rows.size_flags_horizontal = SIZE_EXPAND_FILL
		columns.append(rows)
	_label("Select a price to use it in your order. Your orders are marked Mine.",18,454,654).add_theme_font_size_override("font_size",16)

func refresh(orders: Dictionary, item: Dictionary, caption: String, reset: bool) -> void:
	heading.text = caption
	var sides := [[],[]]
	for id in orders:
		var o: Dictionary = orders[id]
		if item.key==o.key and item.tier==o.tier:
			sides[0 if o.sell else 1].append(id)
	for i in 2:
		var ids: Array = sides[i]
		ids.sort_custom(func(a,b):
			if orders[a].price==orders[b].price: return a<b
			return orders[a].price<orders[b].price if i==0 else orders[a].price>orders[b].price)
		var rows: VBoxContainer = columns[i]
		for child in rows.get_children():
			rows.remove_child(child)
			child.queue_free()
		if reset: rows.get_parent().scroll_vertical = 0
		if ids.is_empty():
			var note := Label.new()
			note.text = "No open orders"
			note.add_theme_color_override("font_color",Style.INK)
			rows.add_child(note)
		for id in ids:
			var order: Dictionary = orders[id]
			var b := Button.new()
			rows.add_child(b)
			b.custom_minimum_size = Vector2(300,36)
			b.mouse_default_cursor_shape = CURSOR_POINTING_HAND
			b.add_theme_stylebox_override("normal",Style.box(Color("f9d793" if order.mine else "ffebc585"),Color("ba874b")))
			b.add_theme_stylebox_override("hover",Style.box(Color("fff3d4"),Style.INK))
			b.add_theme_stylebox_override("pressed",Style.box(Color("efc77d"),Style.INK))
			for j in 3:
				var label := Label.new()
				b.add_child(label)
				label.mouse_filter = MOUSE_FILTER_IGNORE
				label.position = Vector2([8,136,211][j],6)
				label.text = [str(order.price),str(order.count),"Mine" if order.mine else ""][j]
				label.add_theme_color_override("font_color",Style.INK)
			b.pressed.connect(selected.emit.bind(id))
