extends Control
## The character selection: heroes on the left, the chosen one on a dais in
## front of the place they are in, their gear and strength on the right.
signal entered(index: int)
signal create_requested
signal switch_requested

const Style := preload("res://scripts/rpg_skin.gd")
const Icon := preload("res://scripts/item_icon.gd")
const Catalog := preload("res://scripts/item_catalog.gd")
const LIMIT := 8
const STAGE_ASPECT := 1.8
const CARD := Vector2(330,70)
const PLACES := {
	"town":preload("res://assets/ui/origins/region-town.webp"),
	"desert":preload("res://assets/ui/origins/region-desert.webp"),
	"pines":preload("res://assets/ui/origins/region-pines.webp"),
	"island":preload("res://assets/ui/origins/region-island.webp"),
	"wetlands":preload("res://assets/ui/origins/region-wetlands.webp"),
	"graveyard":preload("res://assets/ui/origins/region-graveyard.webp"),
	"ruins2":preload("res://assets/ui/origins/region-ruins2.webp"),
	"sobioor":preload("res://assets/ui/origins/region-sobioor.webp"),
	"cave2":preload("res://assets/ui/origins/region-cave2.webp"),
	"dragon_lair":preload("res://assets/ui/origins/region-dragon_lair.webp")
}
var client: Node
var heroes: Array = []
var chosen := -1
var cards: Array[Button] = []
var stage := ShaderMaterial.new()
var portrait := preload("res://scripts/hero_portrait.gd").new()
var ui := Control.new()
var title := Label.new()
var tally := Label.new()
var message := Label.new()
var list := VBoxContainer.new()
var scroll := ScrollContainer.new()
var switch_account := Button.new()
var enter := Button.new()
var hero_name := Label.new()
var hero_place := Label.new()
var zoom := Button.new()
var details := Panel.new()
var gear := GridContainer.new()
var figures := {}
var balance := Label.new()
var film := VideoStreamPlayer.new()
var _film_path := ""
var _fade: Tween
var _spin: Tween

func _ready() -> void:
	hide()
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	var art := ColorRect.new()
	add_child(art)
	art.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	art.material = stage
	stage.shader = preload("res://shaders/hero_stage.gdshader")
	# Played out of sight. The stage shader draws its frames.
	add_child(film)
	film.expand = true
	film.loop = true
	film.mouse_filter = MOUSE_FILTER_IGNORE
	film.position = Vector2(-2,-2)
	film.size = Vector2.ONE
	visibility_changed.connect(_play_film)
	# The full sweep can extend under the cards. Keep the viewport before
	# all interactive UI in both drawing and input order.
	portrait.on_dais = true
	add_child(portrait)
	portrait.material = ShaderMaterial.new()
	portrait.material.shader = preload("res://shaders/hero_cutout.gdshader")
	add_child(ui)
	ui.mouse_filter = MOUSE_FILTER_IGNORE
	_text(title,40,Style.GOLD)
	title.text = "Choose your character"
	_text(tally,17,Style.PALE)
	ui.add_child(scroll)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	Style.scrollbar(scroll.get_v_scroll_bar())
	scroll.add_child(list)
	list.add_theme_constant_override("separation",10)
	_action(switch_account,"Switch account",17)
	switch_account.pressed.connect(switch_requested.emit)
	_text(hero_name,38,Style.GOLD)
	_text(hero_place,19,Style.PALE)
	_text(message,17,Color("ffd9a8"))
	message.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	for label in [hero_name,hero_place,message]:
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	message.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	_action(enter,"Enter world",25,true)
	enter.pressed.connect(_enter)
	_action(zoom,"Face view",15)
	zoom.toggle_mode = true
	zoom.toggled.connect(_zoom)
	zoom.tooltip_text = "Drag the hero to turn them"
	_build_details()
	resized.connect(_layout)

func _text(label: Label, size_px: int, color: Color) -> void:
	ui.add_child(label)
	Style.heading(label)
	label.add_theme_font_size_override("font_size",size_px)
	label.add_theme_color_override("font_color",color)
	label.add_theme_constant_override("outline_size",6)
	label.add_theme_color_override("font_outline_color",Color("130e18c0"))
	label.mouse_filter = MOUSE_FILTER_IGNORE

func _action(button: Button, text: String, size_px: int, primary := false) -> void:
	ui.add_child(button)
	button.text = text
	Style.gild(button,primary)
	button.add_theme_font_size_override("font_size",size_px)

func _build_details() -> void:
	ui.add_child(details)
	var back := Style.box(Color("1a1018fa"),Color("a2703d"),0)
	back.set_corner_radius_all(8)
	back.shadow_size = 14
	back.shadow_color = Color("0b060a90")
	details.add_theme_stylebox_override("panel",back)
	_section("Equipment",18)
	details.add_child(gear)
	gear.position = Vector2(22,56)
	gear.columns = 5
	gear.add_theme_constant_override("h_separation",9)
	gear.add_theme_constant_override("v_separation",10)
	_section("Stats",196)
	var y := 234
	for row in [["max_hp","Health"],["attack_power","Attack"],["skill_power","Skill power"],["defense","Defense"]]:
		for side in 2:
			var label := Label.new()
			details.add_child(label)
			label.position = Vector2(22,y)
			label.size = Vector2(286,28)
			label.add_theme_font_size_override("font_size",18)
			label.add_theme_color_override("font_color",Style.GOLD if side else Style.PALE)
			label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT if side else HORIZONTAL_ALIGNMENT_LEFT
			label.text = row[1]
			if side:
				figures[row[0]] = label
		y += 31
	var coin := TextureRect.new()
	details.add_child(coin)
	coin.texture = Style.atlas(preload("res://assets/ui/rpg/Icons.png"),Rect2(16,144,16,16))
	coin.texture_filter = TEXTURE_FILTER_NEAREST
	coin.position = Vector2(22,y+3)
	coin.size = Vector2(22,22)
	var caption := Label.new()
	details.add_child(caption)
	caption.text = "Gold"
	caption.position = Vector2(49,y)
	caption.size = Vector2(48,28)
	caption.add_theme_font_size_override("font_size",18)
	caption.add_theme_color_override("font_color",Style.PALE)
	details.add_child(balance)
	balance.position = Vector2(99,y)
	balance.size = Vector2(209,28)
	balance.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	balance.mouse_filter = Control.MOUSE_FILTER_STOP
	balance.add_theme_color_override("font_color",Style.GOLD)

func _section(text: String, y: int) -> void:
	var label := Style.heading(Label.new())
	details.add_child(label)
	label.text = text
	label.position = Vector2(22,y-4)
	label.add_theme_font_size_override("font_size",20)
	var line := ColorRect.new()
	details.add_child(line)
	line.color = Color("a2703d90")
	line.mouse_filter = MOUSE_FILTER_IGNORE
	line.position = Vector2(22,y+27)
	line.size = Vector2(286,1)

func _layout() -> void:
	if not size.x or not size.y:
		return
	# Drawn for 1600 × 900. Larger interface scales leave less room than that.
	var unit := minf(1.,minf(size.x/1600.,size.y/900.))
	ui.scale = Vector2.ONE*unit
	ui.size = size/unit
	var room := ui.size
	var edge := clampf(room.x*.04,40.,170.)
	title.position = Vector2(edge,34)
	tally.position = Vector2(edge+2,88)
	switch_account.size = Vector2(190,42)
	switch_account.position = Vector2(edge,room.y-42-42)
	scroll.position = Vector2(edge-6,128)
	scroll.size = Vector2(CARD.x+26,switch_account.position.y-24-scroll.position.y)
	var middle := room.x*.5
	enter.size = Vector2(300,62)
	enter.position = Vector2(middle-150,room.y-42-62)
	hero_place.size = Vector2(560,28)
	hero_place.position = Vector2(middle-280,enter.position.y-46)
	hero_name.size = Vector2(560,50)
	hero_name.position = Vector2(middle-280,hero_place.position.y-46)
	message.size = Vector2(620,56)
	message.position = Vector2(middle-310,hero_name.position.y-58)
	details.size = Vector2(330,407)
	details.position = Vector2(room.x-edge-details.size.x,128)
	zoom.size = Vector2(130,38)
	zoom.position = Vector2(details.position.x+100,details.position.y+details.size.y+20)
	# Keep space on both sides for sweeping weapons. On tall screens,
	# centre the stage above the name without enlarging it into the panels.
	var available := hero_name.position.y+34.
	var tall := minf(available,room.x/2.)
	portrait.size = Vector2(tall*STAGE_ASPECT,tall)*unit
	portrait.position = Vector2((size.x-portrait.size.x)*.5,(available-tall)*.5*unit)
	stage.set_shader_parameter("extent",size)
	_sharpen()

## Render the hero at the size they are shown.
func _sharpen() -> void:
	if portrait.preview:
		var pixels := portrait.size*get_viewport().get_screen_transform().get_scale()
		var height := clampi(roundi(pixels.y),64,1067)
		portrait.preview.size = Vector2i(roundi(height*STAGE_ASPECT),height)

func open(entries: Array, text := "") -> void:
	heroes = entries
	chosen = -1
	_say(text)
	tally.text = "%d of %d characters" % [heroes.size(),LIMIT]
	for card in cards:
		card.queue_free()
	cards.clear()
	for child in list.get_children():
		child.queue_free()
	for i in heroes.size():
		_hero_card(i)
	if heroes.size()<LIMIT:
		_new_card()
	show()
	_layout()
	if not heroes.is_empty():
		pick(heroes.size()-1,false)
	focus_card()

func focus_card() -> void:
	if chosen>=0 and is_visible_in_tree():
		cards[chosen].grab_focus()

func _say(text: String) -> void:
	message.text = "" if text==title.text else text

func _place(hero: Dictionary) -> Array:
	var id = client.REGIONS.find_key(hero.region)
	var registry := get_node("/root/RegionState")
	var index: int = registry.index_of(id) if id else -1
	return [id,registry.regions[index].name] if index>=0 else ["town","Unavailable"]

func _card_face(card: Button, lit: bool) -> void:
	for state in ["normal","hover","pressed","hover_pressed","focus"]:
		var face := Style.box(Color("6b3a1cfa") if lit else Color("1d1218fa"),Style.GOLD if lit else Color("8a6038"))
		face.set_corner_radius_all(6)
		face.shadow_size = 12 if lit else 5
		face.shadow_color = Color("f3a33260") if lit else Color("0b060a90")
		if state=="hover" and not lit:
			face.bg_color = Color("3a2117ec")
			face.border_color = Style.GOLD
		if state=="focus":
			face.bg_color = Color.TRANSPARENT
			face.border_color = Style.GOLD
			face.shadow_size = 0
		card.add_theme_stylebox_override(state,face)

func _card() -> Button:
	var card := Button.new()
	card.custom_minimum_size = CARD
	card.mouse_default_cursor_shape = CURSOR_POINTING_HAND
	# Room for the glow, which the scroll area would cut off.
	var margin := MarginContainer.new()
	for side in ["left","right","top"]:
		margin.add_theme_constant_override("margin_"+side,6 if side!="top" else (6 if list.get_child_count()==0 else 0))
	margin.add_child(card)
	list.add_child(margin)
	return card

func _card_label(card: Button, text: String, y: int, size_px: int, color: Color) -> Label:
	var label := Style.heading(Label.new())
	card.add_child(label)
	label.text = text
	label.position = Vector2(78,y)
	label.size = Vector2(CARD.x-90,26)
	label.add_theme_font_size_override("font_size",size_px)
	label.add_theme_color_override("font_color",color)
	label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	label.mouse_filter = MOUSE_FILTER_IGNORE
	return label

func _hero_card(index: int) -> void:
	var hero: Dictionary = heroes[index]
	var place: String = _place(hero)[1]
	var card := _card()
	cards.append(card)
	card.accessibility_name = hero.name+", "+place
	_card_face(card,false)
	_card_label(card,hero.name,9,21 if hero.name.length()<17 else 16,Style.GOLD)
	var where := _card_label(card,place,38,15,Style.MUTED)
	where.remove_theme_font_override("font")
	if hero.worn.has("main_hand"):
		var icon := Icon.new()
		card.add_child(icon)
		icon.position = Vector2(12,9)
		icon.size = Vector2(52,52)
		_show_item(icon,hero.worn.main_hand)
	card.focus_entered.connect(pick.bind(index))
	card.pressed.connect(pick.bind(index))
	card.gui_input.connect(_card_input.bind(index))

func _card_input(event: InputEvent, index: int) -> void:
	var twice: bool = event is InputEventMouseButton and event.double_click and event.button_index==MOUSE_BUTTON_LEFT
	if twice or event.is_action_pressed("ui_accept") and not event.is_echo():
		get_viewport().set_input_as_handled()
		pick(index)
		_enter()

func _new_card() -> void:
	var card := _card()
	_card_face(card,false)
	card.accessibility_name = "New character"
	var plus := _card_label(card,"+",0,40,Style.MUTED)
	plus.position.x = 12
	plus.size.x = 52
	plus.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var title := _card_label(card,"New character",0,19,Style.PALE)
	for label in [plus,title]:
		label.size.y = CARD.y
		label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	# The font draws the sign below the middle of its line.
	plus.position.y = -3
	card.pressed.connect(create_requested.emit)

func _show_item(icon: Control, item: Array) -> void:
	var catalog = client.get_node("/root/RegionState").inventory.catalog
	var entry := {"key":item[0],"tier":item[1],"count":1}
	icon.display(catalog.icon(entry),entry)

func pick(index: int, animate := true) -> void:
	if index==chosen or index<0 or index>=heroes.size():
		return
	var last := chosen
	chosen = index
	for i in cards.size():
		_card_face(cards[i],i==index)
	var hero: Dictionary = heroes[index]
	var place := _place(hero)
	hero_name.text = hero.name
	hero_place.text = place[1]
	enter.disabled = false
	_set_stage(place[0],animate and last>=0)
	if not portrait.mannequin:
		portrait.build()
		_build_dais()
		_sharpen()
	portrait.mannequin.set_look(hero.look)
	portrait.dress(hero.worn)
	zoom.set_pressed_no_signal(false)
	_zoom(false)
	_turn(animate)
	_show_gear(hero.worn)
	_show_gold(hero)
	if animate:
		_say("")

func _set_stage(id: String, animate: bool) -> void:
	var next: Texture2D = PLACES.get(id,PLACES.town)
	var shown = stage.get_shader_parameter("place")
	var path := "res://assets/ui/origins/%s.ogv" % id
	_film_path = path if ResourceLoader.exists(path) else ""
	if shown!=next or not film.is_playing():
		_play_film()
	if _fade:
		_fade.kill()
	stage.set_shader_parameter("before",shown if shown else next)
	stage.set_shader_parameter("place",next)
	stage.set_shader_parameter("turn",0. if animate and shown!=next else 1.)
	if animate and shown!=next:
		_fade = create_tween().set_pause_mode(Tween.TWEEN_PAUSE_PROCESS)
		_fade.tween_property(stage,"shader_parameter/turn",1.,.6)

func _play_film() -> void:
	film.stop()
	film.stream = null
	stage.set_shader_parameter("moving",0.)
	stage.set_shader_parameter("film",null)
	if is_visible_in_tree() and _film_path and DisplayServer.get_name()!="headless":
		film.stream = load(_film_path)
		film.play()

func _process(delta: float) -> void:
	if not film.is_playing() or film.stream_position<=0.:
		return
	var moving: float = stage.get_shader_parameter("moving")
	if moving==0.:
		var frame := film.get_video_texture()
		if not frame or frame.get_width()<2:
			return
		stage.set_shader_parameter("film",frame)
	if moving<1.:
		stage.set_shader_parameter("moving",minf(1.,moving+delta*2.))

func _turn(animate: bool) -> void:
	if _spin:
		_spin.kill()
	_face(-.3)
	if animate:
		_face(-1.9)
		_spin = create_tween().set_pause_mode(Tween.TWEEN_PAUSE_PROCESS).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		_spin.tween_method(_face,-1.9,-.3,.7)

func _face(angle: float) -> void:
	# A drag takes over from the entrance.
	if _spin and _spin.is_running() and Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT) and portrait.get_global_rect().has_point(portrait.get_global_mouse_position()):
		_spin.kill()
		return
	portrait.facing = angle
	portrait.mannequin.rotation.y = angle

## Turned stone under the hero, with a brass rim.
func _build_dais() -> void:
	for ring in [[.74,.06,.045,"6d6272",.0],[.76,.022,.040,"c98a3c",.25],[.86,.09,-.03,"4a4153",.0],[.875,.022,.004,"c98a3c",.25]]:
		var mesh := CylinderMesh.new()
		mesh.top_radius = ring[0]
		mesh.bottom_radius = ring[0]+.03
		mesh.height = ring[1]
		mesh.radial_segments = 64
		var paint := StandardMaterial3D.new()
		paint.albedo_color = Color(ring[3])
		paint.roughness = .75
		paint.emission_enabled = ring[4]>0.
		paint.emission = Color(ring[3])
		paint.emission_energy_multiplier = ring[4]
		mesh.material = paint
		var node := MeshInstance3D.new()
		node.mesh = mesh
		node.position.y = ring[2]
		portrait.preview.add_child(node)

func _show_gear(worn: Dictionary) -> void:
	for child in gear.get_children():
		gear.remove_child(child)
		child.queue_free()
	var catalog = client.get_node("/root/RegionState").inventory.catalog
	for slot in Catalog.SLOTS:
		var icon := Icon.new()
		gear.add_child(icon)
		icon.custom_minimum_size = Vector2(50,50)
		icon.mouse_filter = MOUSE_FILTER_PASS
		icon.follow_hover(icon)
		if not worn.has(slot):
			icon.display(null,{},0)
			icon.modulate.a = .55
			icon.tooltip_text = Catalog.SLOTS[slot]+"  ·  empty"
			continue
		_show_item(icon,worn[slot])
	var totals: Dictionary = Catalog.stats(worn,catalog.rows)
	for key in figures:
		figures[key].text = str(totals[key])

func _show_gold(hero: Dictionary) -> void:
	# Servers predating roster balances cannot distinguish zero from unknown.
	var amount := str(hero.get("gold","—"))
	for i in range(amount.length()-3,0,-3):
		amount = amount.insert(i,",")
	balance.text = amount
	balance.add_theme_font_size_override("font_size",15 if amount.length()>20 else 18)
	balance.tooltip_text = "Carried gold" if hero.has("gold") else "Balance unavailable on this server"

func _zoom(close_up: bool) -> void:
	zoom.text = "Full view" if close_up else "Face view"
	portrait.focus_face(close_up)

func _enter() -> void:
	if chosen>=0 and not client.busy:
		entered.emit(chosen)
		if client.busy:
			_say("Entering the world…")
