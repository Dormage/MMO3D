extends Button

const RpgStyle := preload("res://scripts/rpg_skin.gd")
const Catalog := preload("res://scripts/item_catalog.gd")
const FRAME_SHADER := preload("res://shaders/item_frame.gdshader")
const ICON_SHADER := preload("res://shaders/item_icon.gdshader")
const FRAMES := [
	preload("res://assets/ui/rpg/T1.png"),preload("res://assets/ui/rpg/T2.png"),
	preload("res://assets/ui/rpg/T3.png"),preload("res://assets/ui/rpg/T4.png"),
	preload("res://assets/ui/rpg/T5.png"),preload("res://assets/ui/rpg/T6.png")
]
enum State { FREE, OCCUPIED, LOCKED }
var slot: String
var panel: Node
var item := {}
var state := State.FREE
var frame := TextureRect.new()
var art := TextureRect.new()
var rim := ShaderMaterial.new()
var shine := ShaderMaterial.new()
var caption := Label.new()
var count := Label.new()
var lock_icon := Control.new()
var motion: Tween
var current := false

func setup(owner_panel: Node, id: String, size_px: Vector2) -> void:
	panel = owner_panel
	slot = id
	size = size_px
	focus_mode = Control.FOCUS_NONE
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	for style in ["normal","hover","pressed","disabled","focus"]:
		add_theme_stylebox_override(style,StyleBoxEmpty.new())
	var width := size_px.x
	for node in [frame,art,lock_icon,caption,count]:
		add_child(node)
		node.mouse_filter = Control.MOUSE_FILTER_IGNORE
	for tex in [frame,art]:
		tex.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		tex.size = Vector2.ONE*width
		tex.pivot_offset = tex.size*.5
	frame.texture_filter = TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	art.texture_filter = TEXTURE_FILTER_NEAREST
	art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	rim.shader = FRAME_SHADER
	shine.shader = ICON_SHADER
	frame.material = rim
	art.material = shine
	for mat in [rim,shine]:
		mat.set_shader_parameter("offset",get_index()*.73)
	for label in [count,caption]:
		label.add_theme_font_size_override("font_size",13)
		label.add_theme_constant_override("outline_size",4)
		label.add_theme_color_override("font_outline_color",Color("1c0c06"))
		label.add_theme_color_override("font_color",RpgStyle.PALE)
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		label.size = Vector2(width,17)
	count.position.y = width-24
	caption.position.y = width-3
	caption.text = Catalog.SLOTS.get(id,"")
	lock_icon.size = Vector2.ONE*width
	lock_icon.pivot_offset = lock_icon.size*.5
	lock_icon.draw.connect(_draw_lock)
	pressed.connect(func(): panel.select_slot(slot))
	mouse_entered.connect(_hover.bind(true))
	mouse_exited.connect(_hover.bind(false))

func display(value: Dictionary, selected: bool, locked: bool) -> void:
	var old_state := state
	var previous: int = item.get("uid",0)
	item = value
	current = selected
	state = State.LOCKED if locked else (State.FREE if item.is_empty() else State.OCCUPIED)
	var tier: int = item.get("tier",1)
	var tint: Color = Catalog.COLORS[tier-1]
	frame.texture = FRAMES[tier-1]
	rim.set_shader_parameter("state",state)
	rim.set_shader_parameter("selected",selected)
	rim.set_shader_parameter("tint",tint)
	shine.set_shader_parameter("tier",tier)
	shine.set_shader_parameter("tint",tint)
	art.texture = panel.client.catalog.icon(item)
	art.visible = state == State.OCCUPIED and art.texture != null
	lock_icon.visible = locked
	count.text = ""
	if state == State.OCCUPIED:
		if not art.texture:
			count.text = item.key.capitalize()
			count.position.y = size.x*.5-10
		elif item.count > 1:
			count.text = "×%d" % item.count
			count.position.y = size.x-24
	tooltip_text = ""
	if locked:
		tooltip_text = "Off hand locked · Equip a one-handed weapon"
	elif not item.is_empty():
		tooltip_text = "T%d  %s" % [tier,panel.client.catalog.title(item)]
	if old_state != state or previous != item.get("uid",0):
		_animate()
	queue_redraw()

func _animate() -> void:
	if motion:
		motion.kill()
	motion = create_tween()
	art.scale = Vector2.ONE
	frame.scale = Vector2.ONE
	lock_icon.rotation = 0.
	match state:
		State.LOCKED:
			motion.tween_property(lock_icon,"rotation",-.16,.06)
			motion.tween_property(lock_icon,"rotation",.13,.09)
			motion.tween_property(lock_icon,"rotation",0.,.11)
		State.FREE:
			motion.tween_property(frame,"scale",Vector2.ONE*.91,.08)
			motion.tween_property(frame,"scale",Vector2.ONE,.18)
		State.OCCUPIED:
			motion.tween_property(art,"scale",Vector2.ONE*1.14,.095)
			motion.tween_property(art,"scale",Vector2.ONE,.16)

func _hover(on: bool) -> void:
	rim.set_shader_parameter("hovered",on)
	if on:
		_animate()
		if state == State.LOCKED:
			panel.explain_lock()
			return
	panel.inspect(slot if on else panel.selected)

func _draw_lock() -> void:
	var p := lock_icon.size*.5
	lock_icon.draw_arc(p+Vector2(0,-5),8,PI,TAU,15,RpgStyle.GOLD,4,true)
	lock_icon.draw_rect(Rect2(p+Vector2(-12,-5),Vector2(24,18)),Color("bd8941"))
	lock_icon.draw_rect(Rect2(p+Vector2(-12,-5),Vector2(24,18)),RpgStyle.GOLD,false,1)
	lock_icon.draw_circle(p+Vector2(0,2),3,RpgStyle.INK)
	lock_icon.draw_line(p+Vector2(0,4),p+Vector2(0,9),RpgStyle.INK,3)

func _draw() -> void:
	if current:
		draw_rect(Rect2(Vector2(-1,-1),Vector2.ONE*(size.x+2)),RpgStyle.GOLD,false,2)

func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed and not item.is_empty():
		if event.button_index == MOUSE_BUTTON_RIGHT or (event.button_index == MOUSE_BUTTON_LEFT and event.double_click):
			panel.activate(slot)
			accept_event()

func _get_drag_data(_pos: Vector2) -> Variant:
	if item.is_empty():
		return null
	var ghost := Label.new()
	ghost.text = panel.client.catalog.title(item)
	ghost.add_theme_color_override("font_color",RpgStyle.GOLD)
	ghost.add_theme_stylebox_override("normal",RpgStyle.box(RpgStyle.INK,RpgStyle.GOLD,10))
	set_drag_preview(ghost)
	return panel.drag_intent(slot)

func _can_drop_data(_pos: Vector2, data: Variant) -> bool:
	if not data is Dictionary or not data.has("uid") or data.get("origin",data.src) == slot or state == State.LOCKED:
		return false
	if slot not in Catalog.SLOTS:
		return true
	var source: Dictionary = panel.client.snapshot.slots.get(data.src,{})
	return not source.is_empty() and panel.client.catalog.rows[source.key].slot == ("ring" if slot=="ring2" else slot)

func _drop_data(_pos: Vector2, data: Variant) -> void:
	panel.transfer(data,slot)
