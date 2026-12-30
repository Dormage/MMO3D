extends "res://scripts/rpg_window.gd"

const Goods := preload("res://scripts/town_goods.gd")
const Catalog := preload("res://scripts/item_catalog.gd")
const Icon := preload("res://scripts/item_icon.gd")
const DIM := Vector2(1020,590)
const COLORS := [Color("92e7a3"),Color("ffbf76"),Color("ed9191")]
var client: Node
var recipes := Tree.new()
var search := LineEdit.new()
var tier := OptionButton.new()
var show_all := CheckBox.new()
var empty := Label.new()
var materials := []
var output := Icon.new()
var details := Label.new()
var action := Button.new()
var progress := ProgressBar.new()
var status := Label.new()
var selected := ""
var busy := false
## Recipe id to its line in the list.
var lines := {}
## Groups the player opened or closed by hand.
var folds := {}
var _filling := false
## The recipe last made stays in the list when its materials run out.
var kept := ""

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
	_put(show_all,Rect2(36,129,312,30))
	show_all.text = "Show recipes with missing materials"
	RpgStyle.gild(show_all)
	show_all.add_theme_icon_override("unchecked",_empty_box())
	show_all.add_theme_font_size_override("font_size",14)
	_put(recipes,Rect2(36,163,312,387))
	recipes.hide_root = true
	recipes.select_mode = Tree.SELECT_ROW
	recipes.focus_mode = Control.FOCUS_CLICK
	RpgStyle.tree(recipes)
	_put(empty,Rect2(48,190,288,90))
	empty.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	empty.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	empty.mouse_filter = MOUSE_FILTER_IGNORE
	empty.add_theme_color_override("font_color",RpgStyle.MUTED)
	search.text_changed.connect(func(_value): _refilter())
	tier.item_selected.connect(func(_index): _refilter())
	show_all.toggled.connect(func(_on): _refilter())
	recipes.item_selected.connect(_pick)
	recipes.item_collapsed.connect(func(line: TreeItem):
		if not _filling: folds[line.get_metadata(0)] = line.collapsed)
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
	_put(action,Rect2(397,355,236,48))
	RpgStyle.gild(action,true)
	action.pressed.connect(_craft)
	_put(progress,Rect2(397,408,236,10))
	progress.show_percentage = false
	progress.add_theme_stylebox_override("background",RpgStyle.box(Color("301807"),Color("865534")))
	progress.add_theme_stylebox_override("fill",RpgStyle.box(Color("e9a443"),RpgStyle.GOLD))
	progress.hide()
	_put(output,Rect2(544,441,90,90))
	output.mouse_filter = MOUSE_FILTER_PASS
	output.follow_hover(output)
	_put(status,Rect2(391,434,150,109))
	status.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	status.add_theme_color_override("font_color",RpgStyle.GOLD)
	_put(details,Rect2(692,97,284,445))
	details.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	details.add_theme_color_override("font_color",RpgStyle.PALE)
	details.add_theme_constant_override("line_spacing",5)

## The default empty box is too dark to see on wood.
static func _empty_box() -> Texture2D:
	var image := Image.create_empty(16,16,false,Image.FORMAT_RGBA8)
	image.fill_rect(Rect2i(1,1,14,14),RpgStyle.GOLD)
	image.fill_rect(Rect2i(2,2,12,12),Color("241108"))
	return ImageTexture.create_from_image(image)

func open() -> void:
	show()
	_layout()
	kept = ""
	_refresh()

func _layout() -> void:
	window.scale = Vector2.ONE*minf(1,minf(size.x/DIM.x,size.y/DIM.y)*.96)
	_center()

func _refilter() -> void:
	folds.clear()
	kept = ""
	_refresh()

## How many of a recipe the bag has materials for.
static func craftable(cost: Dictionary, held: Dictionary) -> int:
	var amount := 1 << 30
	for part in cost:
		amount = mini(amount,floori(float(held[part])/cost[part]))
	return amount

func _refresh() -> void:
	if not visible: return
	var query := search.text.strip_edges()
	# Slot, then kind of item, then the recipes from the lowest tier up.
	var tree := {}
	for slot in Catalog.SLOTS: tree[slot] = {}
	for id in Goods.RECIPES:
		var offer: Dictionary = Goods.RECIPES[id]
		if tier.selected and tier.selected!=offer.tier: continue
		var title: String = client.catalog.row(offer).name
		if query and not (title+" "+offer.group).containsn(query): continue
		var held := {}
		var enough := 0
		for part in offer.cost:
			held[part] = Goods.count(client.snapshot.slots,part,Goods.part_tier(part,offer.tier))
			if held[part]>=offer.cost[part]: enough += 1
		var rank := 0 if enough==offer.cost.size() else 1 if enough else 2
		if rank and not show_all.button_pressed and id!=kept: continue
		var kinds: Dictionary = tree[client.catalog.rows[offer.key].slot]
		if not kinds.has(offer.key): kinds[offer.key] = []
		kinds[offer.key].append({"id":id,"title":title,"tier":offer.tier,"rank":rank,"amount":craftable(offer.cost,held)})
	_fill(tree,show_all.button_pressed and query.is_empty())
	empty.visible = lines.is_empty()
	empty.text = "No matching recipes." if show_all.button_pressed else \
		"You have no materials for a matching recipe. Tick the box above to see all of them."
	if not lines.has(selected):
		selected = "" if lines.is_empty() else lines.keys()[0]
	if selected:
		_select()
	_show_recipe()

func _fill(tree: Dictionary, folded: bool) -> void:
	_filling = true
	recipes.clear()
	lines.clear()
	var top := recipes.create_item()
	for slot in tree:
		var kinds: Dictionary = tree[slot]
		if kinds.is_empty(): continue
		var slot_line := _group(top,slot,{"main_hand":"Weapons & tools","ring":"Rings"}.get(slot,Catalog.SLOTS[slot]),folded)
		var keys := kinds.keys()
		keys.sort()
		for key in keys:
			var kind_line := _group(slot_line,slot+"/"+key,str(key).capitalize(),folded)
			kinds[key].sort_custom(func(a,b): return a.tier<b.tier)
			for row in kinds[key]:
				var line := recipes.create_item(kind_line)
				line.set_text(0,"T%d  %s%s"%[row.tier,row.title," (%d)"%row.amount if row.amount else ""])
				line.set_metadata(0,row.id)
				line.set_custom_color(0,COLORS[row.rank])
				line.set_tooltip_text(0," ")
				lines[row.id] = line
	_filling = false

func _group(parent: TreeItem, path: String, text: String, folded: bool) -> TreeItem:
	var line := recipes.create_item(parent)
	line.set_text(0,text)
	line.set_metadata(0,path)
	line.set_custom_color(0,RpgStyle.GOLD if parent==recipes.get_root() else RpgStyle.PALE)
	line.set_tooltip_text(0," ")
	line.collapsed = folds.get(path,folded)
	return line

## Mark the chosen recipe without opening groups the player closed.
func _select() -> void:
	_filling = true
	var line: TreeItem = lines[selected]
	line.select(0)
	var parent := line.get_parent()
	if not parent.collapsed and not parent.get_parent().collapsed:
		recipes.scroll_to_item(line)
	_filling = false

func _pick() -> void:
	if _filling: return
	var line := recipes.get_selected()
	var id: String = line.get_metadata(0)
	if lines.has(id):
		selected = id
		_show_recipe()
		return
	# A click anywhere on a group opens or closes it.
	line.collapsed = not line.collapsed
	line.deselect(0)
	if selected:
		_mark.call_deferred()

func _mark() -> void:
	if lines.has(selected):
		_filling = true
		lines[selected].select(0)
		_filling = false

func _show_recipe() -> void:
	for icon in materials: icon.hide()
	action.text = "Crafting…" if busy else "Craft"
	action.disabled = true
	output.visible = not selected.is_empty()
	status.text = ""
	if not selected:
		details.text = "" if lines.is_empty() else "Choose a recipe."
		return
	var offer: Dictionary = Goods.RECIPES[selected]
	output.display(client.catalog.icon(offer),offer.merged({"count":1}))
	output.modulate.a = .35
	var text := PackedStringArray([client.catalog.row(offer).name,"Tier %d   ·   %s"%[offer.tier,offer.group],client.catalog.rows[offer.key].slot.capitalize(),
		"Takes %d seconds"%seconds(selected),"","Materials   ·   owned / required"])
	var ready := true
	var i := 0
	for part in offer.cost:
		var item := {"key":part,"tier":Goods.part_tier(part,offer.tier),"count":1}
		var held := Goods.count(client.snapshot.slots,part,item.tier)
		var enough: bool = held>=offer.cost[part]
		ready = ready and enough
		var icon: Control = materials[i]
		icon.show()
		icon.display(client.catalog.icon(item),item)
		icon.get_node("Quantity").text = "×%s"%offer.cost[part]
		icon.modulate.a = 1.0 if enough else .34
		text.append("%s   %d / %d"%[client.catalog.row(item).name,held,offer.cost[part]])
		i += 1
	var gear: Dictionary = client.catalog.row(offer)
	text.append("")
	for stat in gear.stats:
		var suffix := "%" if str(stat).ends_with("_percent") else ""
		text.append("%s   %s%s"%[str(stat).trim_suffix("_percent").capitalize(),gear.stats[stat],suffix])
	details.text = "\n".join(text)
	action.disabled = busy or not ready
	status.text = "Result preview"

static func seconds(id: String) -> int:
	return Goods.CRAFTING.seconds[Goods.RECIPES[id].tier-1]

func _craft() -> void:
	if busy or action.disabled: return
	var id := selected
	busy = true
	kept = id
	_show_recipe()
	if not await _work(seconds(id)):
		busy = false
		return
	var error: String = client.trade({"action":"craft","offer":id,"station":Goods.BENCH,"rev":client.snapshot.rev})
	if client.remote and error=="Waiting for server.":
		error = await client.remote.completed
	busy = false
	_refresh()
	if error or selected==id:
		status.text = error if error else "Crafted  ×1"
		if not error: output.modulate.a = 1

## Closing the window stops the work, and nothing is used up.
func _work(length: float) -> bool:
	var started := Time.get_ticks_msec()
	progress.value = 0
	progress.show()
	while progress.value < 100 and is_visible_in_tree():
		await get_tree().process_frame
		progress.value = .1*(Time.get_ticks_msec()-started)/length
	progress.hide()
	return is_visible_in_tree()

func _input(event: InputEvent) -> void:
	if visible and event is InputEventKey and event.pressed and event.keycode==KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		cancel()
