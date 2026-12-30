extends CanvasLayer
const ItemIcon := preload("res://scripts/item_icon.gd")
## One pointer-transparent card shared by item controls and projected loot.
const RpgStyle := preload("res://scripts/rpg_skin.gd")
const Catalog := preload("res://scripts/item_catalog.gd")
const RULES := {"no_destroy":"Cannot be destroyed or lost on death","no_trade":"Cannot be traded","no_sell":"No shop or auction house buys this","contraband":"A player who kills you can take all of it. No bank or teleporter takes it"}
const WIDTH := 366.0
const BODY := WIDTH - 32.0
const INK := Color("e6e1d9")
const GOLD := Color("f5cd89")
const AbilityText := preload("res://scripts/ability_text.gd")
## One card per effect that the skills of the item mention.
var effects := preload("res://scripts/effect_cards.gd").new()
var badge := ItemIcon.new()
var panel := Control.new()
var item := {}
var source := 0
var gesture := ""
var since := 0
var abilities := {}
var text := {}
var catalog: RefCounted
var gear: GDScript
var anchor := Rect2()
# Keep texture RIDs alive until the canvas has drawn the whole card.
var heights := {}
var textures: Array[Texture2D] = []

func _icon(texture: Texture2D, rect: Rect2) -> void:
	textures.append(texture)
	panel.draw_texture_rect(texture,rect,false)

func _ready() -> void:
	layer = 124
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	panel.draw.connect(_paint)
	add_child(panel)
	add_child(effects)
	effects.hide()
	panel.add_child(badge)
	badge.position = Vector2(14,14)
	badge.size = Vector2(54,54)
	panel.hide()

func _process(_delta: float) -> void:
	var vp := get_viewport()
	var control := vp.gui_get_hovered_control()
	if vp.gui_is_dragging() or Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT) or not get_window().has_focus():
		_track(null,{})
		return
	if control:
		while control:
			if control.has_meta("inspect_item"):
				anchor = control.get_global_transform_with_canvas() * Rect2(Vector2.ZERO,control.size)
				_track(control,control.get_meta("inspect_item"))
				return
			control = control.get_parent_control()
	elif not get_tree().has_group("rpg_modal"):
		var mouse := vp.get_mouse_position()
		anchor = Rect2(mouse,Vector2.ZERO)
		for hud in get_tree().get_nodes_in_group("item_huds"):
			if hud.is_visible_in_tree() and hud.has_meta("inspect_passive"):
				_track(hud,hud.get_meta("inspect_passive"))
				return
		var cam := vp.get_camera_3d()
		if cam:
			for icon: Sprite3D in get_tree().get_nodes_in_group("loot_icons"):
				var pos := icon.global_position
				if not icon.is_visible_in_tree() or cam.is_position_behind(pos):
					continue
				var center := cam.unproject_position(pos)
				var radius := center.distance_to(cam.unproject_position(pos+cam.global_basis.x*.205))
				if mouse.distance_to(center)<=maxf(10,radius):
					_track(icon,icon.get_meta("inspect_item"))
					return
	_track(null,{})

func _track(node: Node, data: Dictionary) -> void:
	if not data.has("key"):
		if source:
			source = 0
			item = {}
			panel.hide()
			effects.hide()
		return
	if (source != node.get_instance_id() or data.key != item.key
			or data.get("uid",0) != item.get("uid",0)
			or data.get("craftedBy","") != item.get("craftedBy","")
			or data.get("instanceId","") != item.get("instanceId","")
			or data.get("tier",1) != item.tier or data.get("count",1) != item.get("count",1)):
		gesture = node.get_meta("inventory_hint","")
		if source != node.get_instance_id():
			# The amulet beside the buffs answers at once, like the buffs do.
			since = Time.get_ticks_msec()-(500 if node.is_in_group("item_huds") else 0)
		source = node.get_instance_id()
		item = data.merged({"tier":1})
		panel.hide()
		effects.hide()
	if Time.get_ticks_msec()-since < 500:
		return
	if not panel.visible:
		catalog = RegionState.inventory.catalog
		if not catalog.rows.has(item.key):
			return
		if not catalog.rows[item.key].tiers.has(str(item.tier)):
			return
		if abilities.is_empty():
			gear = load("res://scripts/equipment.gd")
			abilities = JSON.parse_string(FileAccess.get_file_as_string("res://data/abilities.json"))
			text = JSON.parse_string(FileAccess.get_file_as_string("res://data/item_lore.json"))
		for child in panel.get_children():
			if child is RichTextLabel:
				child.queue_free()
		panel.size = Vector2(WIDTH,_layout(false))
		badge.display(catalog.icon(item),item)
		var row: Dictionary = catalog.row(item)
		var skills := [row.get("attack",""),row.get("skill","")].filter(func(key): return abilities.has(key))
		effects.present({},AbilityText.references(skills,abilities),abilities)
		effects.visible = effects.size.y > 0
		panel.show()
		panel.queue_redraw()
	_place()

## The item goes next to the slot and its effects below it. Without room for that
## the effects go beside the item, or to the other side of the slot.
func _place() -> void:
	const EDGE := 8.0
	const GAP := 6.0
	var screen := get_viewport().get_visible_rect().size
	var extra := effects.size.y if effects.visible else 0.0
	var tall := panel.size.y+(GAP+extra if extra else 0.0)
	var below := tall <= screen.y-EDGE*2
	if not below:
		tall = maxf(panel.size.y,extra)
	var fit := minf(1,minf((screen.x-EDGE*2)/WIDTH,(screen.y-EDGE*2)/tall))
	var wide := WIDTH*fit
	var right := anchor.end.x+10
	var left := anchor.position.x-wide-10
	var x := right if right+wide <= screen.x-EDGE else left
	var at := Vector2(x,anchor.position.y-12).clamp(Vector2.ONE*EDGE,screen-Vector2.ONE*EDGE-Vector2(wide,tall*fit)).round()
	panel.scale = Vector2.ONE*fit
	effects.scale = panel.scale
	panel.position = at
	if below:
		effects.position = at+Vector2(0,(panel.size.y+GAP)*fit)
		return
	var spots := [at.x+wide+GAP,left,right,at.x-wide-GAP] if x == right else [at.x-wide-GAP,right,left,at.x+wide+GAP]
	for spot: float in spots:
		if spot >= EDGE and spot+wide <= screen.x-EDGE and absf(spot-at.x) >= wide:
			effects.position = Vector2(spot,at.y).round()
			return
	effects.position = Vector2(EDGE if at.x > screen.x*.5 else screen.x-EDGE-wide,at.y)

func _paint() -> void:
	textures.clear()
	if item.has("key"):
		_layout(true)

func _line(paint: bool, value: String, y: float, color := INK, pt := 15, x := 16.0, width := BODY, heading := false) -> float:
	var font: Font = RpgStyle.font() if heading else panel.get_theme_default_font()
	var height := font.get_multiline_string_size(value,HORIZONTAL_ALIGNMENT_LEFT,width,pt).y
	if paint:
		panel.draw_multiline_string(font,Vector2(x,y+font.get_ascent(pt)),value,HORIZONTAL_ALIGNMENT_LEFT,width,pt,-1,color)
	return y+height+3

func _rule(paint: bool,y: float,tint: Color) -> float:
	if paint:
		panel.draw_line(Vector2(16,y+5),Vector2(WIDTH-16,y+5),Color(tint,.52))
	return y+13

func _layout(paint: bool) -> float:
	var row: Dictionary = catalog.row(item)
	var tier := int(item.tier)
	var tint: Color = Catalog.RELIC_TINT if str(item.get("key","")).begins_with("relic_") else Catalog.COLORS[tier-1]
	var slot: String = catalog.rows[item.key].slot
	var kind: String = Catalog.SLOTS.get(slot,"Material")
	if slot=="main_hand":
		kind = "Tool" if row.stats.has("resource_type") else ("One-handed" if gear.can_shield(item.key) else "Two-handed")
	elif slot=="ring":
		kind = "Ring"
	elif catalog.forbids(item.key,"contraband"):
		kind = "Smuggled goods"
	if paint:
		var frame := RpgStyle.box(Color.BLACK,tint)
		frame.shadow_color = Color(0,0,0,.7)
		frame.shadow_size = 6
		frame.set_border_width_all(2)
		panel.draw_style_box(frame,Rect2(Vector2.ZERO,panel.size))
	var y := _line(paint,row.name,12,tint.lightened(.28),18,80,270,true)
	if paint:
		for i in 6:
			var c := Vector2(260+i*16,y+10)
			panel.draw_colored_polygon(PackedVector2Array([c+Vector2.UP*5,c+Vector2.RIGHT*4,c+Vector2.DOWN*5,c+Vector2.LEFT*4]),tint if i<tier else Color("423832"))
	var sub := "Relic  ·  Back" if item.key.begins_with("relic_") else "T%d  ·  %s"%[tier,kind]
	if item.get("count",1)>1:
		sub += "  ×%d"%item.count
	y = maxf(72,_line(paint,sub,y,GOLD,14,80,172))
	for rule: String in RULES:
		if catalog.forbids(item.key,rule):
			y = _line(paint,RULES[rule],y,Color("e8c58a"),14)
	if row.stats:
		y = _rule(paint,y,tint)
		for stat: String in row.stats:
			var v = row.stats[stat]
			var label := stat.trim_suffix("_percent").capitalize().replace("Max Hp","Max HP")
			var amount := str(v).capitalize() if v is String else "%+d"%int(v)
			if stat.ends_with("_percent"):
				amount += "%"
			elif stat=="gather_speed_ms":
				label = "Time per strike"
				amount = "%.2f s"%(v*.001)
			_line(paint,amount,y,Color("98e7b1"),15,266,84)
			y = _line(paint,label,y)
	if item.get("craftedBy","") != "":
		y = _rule(paint,y,tint)
		y = _line(paint,"First crafted by: "+item.craftedBy,y,GOLD,14)
	var passive := preload("res://scripts/accessory_passives.gd").summary(row,tier)
	if passive:
		y = _rule(paint,y,tint)
		y = _line(paint,"Passive",y,GOLD)
		y = _line(paint,passive,y)
	for action in ["attack","skill"]:
		var key: String = row.get(action,"")
		if key.is_empty():
			continue
		y = _rule(paint,y,tint)
		var ability: Dictionary = abilities.get(key,{})
		var start := y
		if paint and ability.get("icon",""):
			_icon(load("res://assets/ui/abilities/"+ability.icon),Rect2(16,y,34,34))
		y = _line(paint,action.capitalize()+"  ·  "+ability.get("name",key.capitalize()),y,GOLD,15,60,290)
		var facts := AbilityText.facts(ability,action=="attack")
		if facts:
			y = _line(paint,facts,y,Color("a7c7df"),13,60,290)
		y = maxf(start+39,y)
		if ability.get("description",""):
			y = _ability(paint,key,y)
	var lore: String = text.lore.get(item.key+"_t"+str(tier),text.lore.get(item.key,""))
	if lore:
		y = _rule(paint,y,tint)
		y = _line(paint,lore,y,Color("c7b9a2"),14)
	if gesture:
		y = _rule(paint,y,tint)
		y = _line(paint,gesture,y,GOLD,14)
	return y+12

func _ability(paint: bool, key: String, y: float) -> float:
	var view: RichTextLabel

	if paint:
		return y+float(heights[y])+5
	view = AbilityText.label(BODY)
	panel.add_child(view)
	view.position = Vector2(16,y)
	view.text = AbilityText.format(key,abilities)
	var height := view.get_content_height()
	heights[y] = height
	return y+height+5
