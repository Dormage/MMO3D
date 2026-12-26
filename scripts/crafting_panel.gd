extends "res://scripts/rpg_window.gd"

const Goods := preload("res://scripts/town_goods.gd")
const Icon := preload("res://scripts/item_icon.gd")
const DIM := Vector2(1020,590)
const COLORS := [Color("92e7a3"),Color("ffbf76"),Color("ed9191")]
var client: Node
var recipes := ItemList.new()
var search := LineEdit.new()
var tier := OptionButton.new()
var materials := []
var output := Icon.new()
var details := Label.new()
var action := Button.new()
var status := Label.new()
var selected := ""
var busy := false

func _put(node: Control, rect: Rect2) -> void:
	window.add_child(node)
	node.position = rect.position
	node.size = rect.size

func _ready() -> void:
	super()
	window.size = DIM
	heading.text = "Crafting Bench"
	heading.size = Vector2(952,57)
	close.position = Vector2(960,20)
	for x in [24,369,671]:
		RpgStyle.surface(window,RpgStyle.Surface.NICHE,Rect2(x,74,292 if x==369 else 335 if x==24 else 325,487))
	_put(search,Rect2(36,88,193,38))
	RpgStyle.field(search)
	search.placeholder_text = "Find a recipe"
	search.clear_button_enabled = true
	_put(tier,Rect2(236,88,112,38))
	RpgStyle.gild(tier)
	tier.add_item("All tiers")
	for i in 6: tier.add_item("Tier %d"%(i+1))
	_put(recipes,Rect2(36,136,312,412))
	recipes.add_theme_stylebox_override("panel",StyleBoxEmpty.new())
	RpgStyle.catalogue(recipes)
	recipes.add_theme_constant_override("v_separation",7)
	search.text_changed.connect(func(_value): _refresh())
	tier.item_selected.connect(func(_index): _refresh())
	recipes.item_selected.connect(func(index):
		selected = recipes.get_item_metadata(index)
		_show_recipe())
	for i in 5:
		var icon := Icon.new()
		_put(icon,Rect2(392+84*(i if i<3 else 1),98+84*maxi(0,i-2),76,76))
		icon.mouse_filter = MOUSE_FILTER_PASS
		icon.follow_hover(icon)
		var quantity := Label.new()
		quantity.name = "Quantity"
		quantity.mouse_filter = MOUSE_FILTER_IGNORE
		quantity.position = Vector2(0,51)
		quantity.size = Vector2(73,24)
		quantity.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		quantity.add_theme_constant_override("outline_size",5)
		icon.add_child(quantity)
		materials.append(icon)
	_put(action,Rect2(397,367,236,48))
	RpgStyle.gild(action,true)
	action.pressed.connect(_craft)
	_put(output,Rect2(544,441,90,90))
	output.mouse_filter = MOUSE_FILTER_PASS
	output.follow_hover(output)
	_put(status,Rect2(391,428,150,115))
	status.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	status.add_theme_color_override("font_color",RpgStyle.GOLD)
	_put(details,Rect2(692,97,284,445))
	details.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	details.add_theme_color_override("font_color",RpgStyle.PALE)
	details.add_theme_constant_override("line_spacing",5)

func open() -> void:
	show()
	_layout()
	_refresh()

func _layout() -> void:
	window.scale = Vector2.ONE*minf(1,minf(size.x/DIM.x,size.y/DIM.y)*.96)
	_center()

func _refresh() -> void:
	if not visible: return
	var rows := []
	var counts := {}
	for id in Goods.RECIPES:
		var offer: Dictionary = Goods.RECIPES[id]
		if tier.selected and tier.selected!=offer.tier: continue
		var title: String = client.catalog.row(offer).name
		if not search.text.strip_edges().is_empty() and not (title+" "+offer.group).containsn(search.text.strip_edges()): continue
		var enough := 0
		for part in offer.cost:
			if not counts.has(part): counts[part] = Goods.count(client.snapshot.slots,part)
			if counts[part]>=offer.cost[part]: enough += 1
		var rank := 0 if enough==offer.cost.size() else 1 if enough else 2
		rows.append({"id":id,"title":title,"rank":rank,"sort":str(rank)+str(offer.tier)+title})
	rows.sort_custom(func(a,b): return a.sort<b.sort)
	recipes.clear()
	var index := 0
	for row in rows:
		var i := recipes.add_item(row.title)
		recipes.set_item_metadata(i,row.id)
		recipes.set_item_custom_fg_color(i,COLORS[row.rank])
		if row.id==selected: index = i
	selected = "" if rows.is_empty() else rows[index].id
	if selected:
		recipes.select(index)
		recipes.ensure_current_is_visible()
	_show_recipe()

func _show_recipe() -> void:
	for icon in materials: icon.hide()
	action.text = "Craft"
	action.disabled = true
	output.visible = not selected.is_empty()
	status.text = ""
	if not selected:
		details.text = "No matching recipes."
		return
	var offer: Dictionary = Goods.RECIPES[selected]
	output.display(client.catalog.icon(offer),offer.merged({"count":1}))
	output.modulate.a = .35
	var lines := PackedStringArray([client.catalog.row(offer).name,"Tier %d   ·   %s"%[offer.tier,offer.group],client.catalog.rows[offer.key].slot.capitalize(),"","Materials   ·   owned / required"])
	var ready := true
	var i := 0
	for part in offer.cost:
		var item := {"key":part,"tier":Goods.grade(part),"count":1}
		var held := Goods.count(client.snapshot.slots,part)
		var enough: bool = held>=offer.cost[part]
		ready = ready and enough
		var icon: Control = materials[i]
		icon.show()
		icon.display(client.catalog.icon(item),item)
		icon.get_node("Quantity").text = "×%s"%offer.cost[part]
		icon.modulate.a = 1.0 if enough else .34
		lines.append("%s   %d / %d"%[client.catalog.row(item).name,held,offer.cost[part]])
		i += 1
	var gear: Dictionary = client.catalog.row(offer)
	lines.append("")
	for stat in gear.stats:
		var suffix := "%" if str(stat).ends_with("_percent") else ""
		lines.append("%s   %s%s"%[str(stat).trim_suffix("_percent").capitalize(),gear.stats[stat],suffix])
	details.text = "\n".join(lines)
	action.disabled = busy or not ready
	status.text = "Result preview"

func _craft() -> void:
	if busy or action.disabled: return
	busy = true
	action.disabled = true
	var id := selected
	var error: String = client.trade({"action":"craft","offer":id,"station":Goods.BENCH,"rev":client.snapshot.rev})
	if client.remote and error=="Waiting for server.":
		error = await client.remote.completed
	busy = false
	_refresh()
	if selected==id:
		status.text = error if error else "Crafted  ×1"
		if not error: output.modulate.a = 1

func _input(event: InputEvent) -> void:
	if visible and event is InputEventKey and event.pressed and event.keycode==KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		cancel()
