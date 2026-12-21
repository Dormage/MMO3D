class_name RpgDialog
extends "res://scripts/rpg_window.gd"
const ItemIcon := preload("res://scripts/item_icon.gd")
## Add to a CanvasLayer above the world. Options have id, text and optional disabled.
## Listeners decide whether to request an NPC action or open another page.
signal chosen(id: Variant)
var scroll := ScrollContainer.new()
var stack := VBoxContainer.new()
var body := Label.new()
var paper: ColorRect
var options: Array = []
var popup_at := Vector2.INF
var requested_width := 550.

func _ready() -> void:
	super()
	paper = RpgStyle.surface(window,RpgStyle.Surface.PAPER,Rect2(21,65,20,20))
	window.add_child(scroll)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.position = Vector2(37,80)
	scroll.add_child(stack)
	stack.size_flags_horizontal = SIZE_EXPAND_FILL
	stack.add_theme_constant_override("separation",10)
	stack.add_child(body)
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	body.add_theme_color_override("font_color",RpgStyle.INK)
	body.add_theme_font_size_override("font_size",18)
	body.add_theme_constant_override("line_spacing",4)
	body.mouse_filter = MOUSE_FILTER_IGNORE
	scroll.follow_focus = true
	stack.minimum_size_changed.connect(_fit_height,CONNECT_DEFERRED)

func present(title: String, text: String, choices: Array, width := 550., at := Vector2.INF) -> void:
	popup_at = at
	var compact := at.is_finite()
	get_child(0).visible = not compact
	paper.visible = not compact
	close.visible = not compact
	heading.visible = not compact
	scroll.position = Vector2(12,12) if compact else Vector2(37,80)
	stack.add_theme_constant_override("separation",1 if compact else 10)
	dragging = false
	heading.text = title
	body.text = text
	body.visible = not text.is_empty()
	requested_width = maxf(width,330.)
	options = choices.duplicate(true)
	for child in stack.get_children():
		if child != body:
			stack.remove_child(child)
			child.queue_free()
	for i in options.size():
		var entry: Dictionary = options[i]
		var button := Button.new()
		stack.add_child(button)
		RpgStyle.gild(button,i==0)
		button.alignment = HORIZONTAL_ALIGNMENT_LEFT
		button.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		button.custom_minimum_size.y = 46
		button.text = ("  %s    " % get_node("/root/Controls").label(KEY_1+i) if i<9 else "       ")+entry.text
		if entry.get("icon"):
			button.icon_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			if entry.has("item"):
				ItemIcon.button(button,entry.icon,entry.item,36)
			else:
				button.icon = entry.icon
				button.add_theme_constant_override("icon_max_width",36)
			button.texture_filter = TEXTURE_FILTER_NEAREST
		if compact:
			button.text = "  "+entry.text
			button.custom_minimum_size.y = 31
			button.add_theme_font_size_override("font_size",15)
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
	heading.size = Vector2(w-101,44)
	close.position = Vector2(w-58,23)
	window.size.x = w
	_fit_height()

func _fit_height() -> void:
	if not visible or size.y < 1:
		return
	if popup_at.is_finite():
		window.size = Vector2(226,24+options.size()*35)
		scroll.size = window.size-Vector2(24,24)
		window.position = popup_at.clamp(Vector2.ZERO,size-window.size*window.scale)
		return
	var max_h := size.y/window.scale.y-32.
	var h := clampf(stack.get_combined_minimum_size().y+125.,188.,max_h)
	window.size.y = h
	paper.size = Vector2(window.size.x-42,h-86)
	scroll.size = Vector2(window.size.x-74,h-116)
	window.position = ((size-window.size*window.scale)*.5).round()

func choose(index: int) -> void:
	if not visible or index < 0 or index >= options.size() or options[index].get("disabled",false):
		return
	var id: Variant = options[index].id
	hide()
	dragging = false
	chosen.emit(id)

func _cycle_focus(step: int) -> void:
	var buttons: Array[Button] = []
	for child in stack.get_children():
		if child is Button and not child.disabled:
			buttons.append(child)
	buttons.append(close)
	var current := buttons.find(get_viewport().gui_get_focus_owner())
	if current < 0 and step < 0:
		current = 0
	buttons[posmod(current+step,buttons.size())].grab_focus()

func _input(event: InputEvent) -> void:
	if visible and popup_at.is_finite() and event is InputEventMouseButton and event.pressed and not window.get_global_rect().has_point(event.position):
		get_viewport().set_input_as_handled()
		cancel()
		return
	if not is_visible_in_tree() or not event is InputEventKey:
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
