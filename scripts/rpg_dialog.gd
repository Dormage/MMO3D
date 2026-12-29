class_name RpgDialog
extends "res://scripts/rpg_window.gd"
const ItemIcon := preload("res://scripts/item_icon.gd")
const Option := preload("res://scripts/dialog_option.gd")
## Add to a CanvasLayer above the world. Options have id, text and optional disabled.
## Listeners decide whether to request an NPC action or open another page.
signal chosen(id: Variant)
var scroll := ScrollContainer.new()
var stack := VBoxContainer.new()
var body := Label.new()
var options: Array = []
var popup_at := Vector2.INF
var requested_width := 550.
var custom_page := false
var leather: ColorRect
## Above zero the page only closes on Enter, Escape or a click, and not before this time.
var held_until := 0
## A page that opens by itself ignores keys and clicks meant for the game until this time.
var quiet_until := 0

func _ready() -> void:
	super()
	leather = RpgStyle.surface(window,RpgStyle.Surface.LEATHER,Rect2(19,53,20,20))
	window.add_child(scroll)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.add_child(stack)
	stack.size_flags_horizontal = SIZE_EXPAND_FILL
	stack.add_child(body)
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	body.add_theme_color_override("font_color",RpgStyle.PALE)
	body.add_theme_font_size_override("font_size",15)
	body.add_theme_constant_override("line_spacing",2)
	body.mouse_filter = MOUSE_FILTER_IGNORE
	scroll.follow_focus = true
	RpgStyle.scrollbar(scroll.get_v_scroll_bar())
	stack.minimum_size_changed.connect(_fit_height,CONNECT_DEFERRED)

func present(title: String, text: String, choices: Array, width := 550., at := Vector2.INF) -> void:
	popup_at = at
	held_until = 0
	quiet_until = 0
	var compact := at.is_finite()
	shade.visible = not compact
	# Inspection and journal pages supply their own controls and dimensions.
	custom_page = not compact and choices.is_empty() and text.is_empty()
	leather.visible = not compact
	close.visible = not compact
	heading.visible = not compact
	scroll.position = Vector2(12,12) if compact else (Vector2(37,80) if custom_page else Vector2(31,65))
	stack.add_theme_constant_override("separation",3 if compact else (10 if custom_page else 6))
	heading.text = title
	body.text = text
	body.visible = not text.is_empty()
	requested_width = width if custom_page else clampf(roundf(width*.77),330.,510.)
	options = choices.duplicate(true)
	for child in stack.get_children():
		if child != body:
			stack.remove_child(child)
			child.queue_free()
	for i in options.size():
		var entry: Dictionary = options[i]
		var button := Option.new()
		stack.add_child(button)
		var key := "" if compact or i>=9 else String(get_node("/root/Controls").label(KEY_1+i))
		button.setup(key,entry.get("icon") != null,compact)
		button.text = entry.text
		if entry.get("icon"):
			button.icon_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			if entry.has("item"):
				ItemIcon.button(button,entry.icon,entry.item,30)
			else:
				button.icon = entry.icon
				button.add_theme_constant_override("icon_max_width",30)
			button.texture_filter = TEXTURE_FILTER_NEAREST
		button.disabled = entry.get("disabled",false)
		button.pressed.connect(choose.bind(i))
	move_to_front()
	show()
	scroll.scroll_vertical = 0
	_layout()

func _layout() -> void:
	if not visible or minf(size.x,size.y) < 1:
		return
	var k := minf(1.,minf(size.x/380.,size.y/300.))
	window.scale = Vector2.ONE*k
	var w := minf(requested_width,size.x/k-36.)
	heading.size = Vector2(w-60,64 if custom_page else 53)
	close.position = Vector2(w-58,23) if custom_page else Vector2(w-53,19)
	window.size.x = w
	_fit_height()

func _fit_height() -> void:
	if not visible or size.y < 1:
		return
	if popup_at.is_finite():
		window.size = Vector2(226,minf(size.y/window.scale.y-8.,24+options.size()*35))
		scroll.size = window.size-Vector2(24,24)
		window.position = popup_at.clamp(Vector2.ZERO,size-window.size*window.scale)
		return
	var available := size.y/window.scale.y
	var overhead := 125. if custom_page else 96.
	var limit := available-32. if custom_page else minf(520.,available*.74)
	var h := minf(limit,maxf(148.,stack.get_combined_minimum_size().y+overhead))
	window.size.y = h
	leather.size = Vector2(window.size.x-38,h-72)
	if custom_page:
		scroll.size = Vector2(window.size.x-74,h-116)
	else:
		scroll.size = Vector2(window.size.x-62,h-95)
	_center()

func choose(index: int) -> void:
	if not visible or index < 0 or index >= options.size() or options[index].get("disabled",false):
		return
	var id: Variant = options[index].id
	hide()
	chosen.emit(id)

## Keep the current page open until a deliberate Enter, Escape or click.
func hold(settle_ms: int) -> void:
	held_until = Time.get_ticks_msec()+settle_ms

func _held_input(event: InputEvent) -> void:
	var click := event is InputEventMouseButton
	if not click and (not event is InputEventKey or _chatting()):
		return
	get_viewport().set_input_as_handled()
	var meant: bool = event.button_index in [MOUSE_BUTTON_LEFT,MOUSE_BUTTON_RIGHT] if click else not event.echo and event.keycode in [KEY_ENTER,KEY_KP_ENTER,KEY_ESCAPE]
	if meant and event.pressed and Time.get_ticks_msec() >= held_until:
		cancel()

func _cycle_focus(step: int) -> void:
	var buttons: Array[Button] = []
	for child in stack.get_children():
		if child is Button and not child.disabled:
			buttons.append(child)
	if close.visible:
		buttons.append(close)
	if buttons.is_empty():
		return
	var current := buttons.find(get_viewport().gui_get_focus_owner())
	if current < 0 and step < 0:
		current = 0
	buttons[posmod(current+step,buttons.size())].grab_focus()

func _input(event: InputEvent) -> void:
	if Time.get_ticks_msec() < quiet_until and is_visible_in_tree() and (event is InputEventMouseButton or event is InputEventKey) and not _chatting():
		get_viewport().set_input_as_handled()
		return
	if held_until > 0 and is_visible_in_tree():
		_held_input(event)
		return
	if visible and popup_at.is_finite() and event is InputEventMouseButton and event.pressed and not window.get_global_rect().has_point(event.position):
		get_viewport().set_input_as_handled()
		cancel()
		return
	if not is_visible_in_tree() or not event is InputEventKey or _chatting():
		return
	get_viewport().set_input_as_handled()
	if not event.pressed or event.echo:
		return
	var code: int = KEY_ESCAPE if event.keycode == KEY_ESCAPE else get_node("/root/Controls").original(event.keycode)
	match code:
		KEY_ESCAPE:
			cancel()
		KEY_UP, KEY_DOWN, KEY_TAB:
			_cycle_focus(-1 if code == KEY_UP or (code == KEY_TAB and event.shift_pressed) else 1)
		KEY_ENTER, KEY_KP_ENTER, KEY_SPACE:
			var focused := get_viewport().gui_get_focus_owner()
			if focused is Button and is_ancestor_of(focused) and not focused.disabled:
				focused.pressed.emit()
		_:
			if code >= KEY_1 and code <= KEY_9:
				choose(code-KEY_1)
