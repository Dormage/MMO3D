extends Control
signal dismissed
const RpgStyle := preload("res://scripts/rpg_skin.gd")
var window := Panel.new()
var heading := Label.new()
var close := Button.new()
var dragging := false

func _ready() -> void:
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_STOP
	var dim := ColorRect.new()
	dim.color = Color("11080499")
	dim.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(dim)
	dim.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	add_child(window)
	RpgStyle.frame(window)
	window.add_child(heading)
	RpgStyle.heading(heading)
	heading.add_theme_font_size_override("font_size",25)
	heading.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	heading.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	heading.position = Vector2(32,18)
	heading.mouse_filter = MOUSE_FILTER_STOP
	heading.mouse_default_cursor_shape = CURSOR_MOVE
	heading.gui_input.connect(_drag)
	window.add_child(close)
	close.text = "×"
	close.tooltip_text = "Close  ·  Esc"
	close.size = Vector2(34,34)
	RpgStyle.gild(close)
	close.pressed.connect(cancel)
	resized.connect(_layout)
	visibility_changed.connect(_modal_changed)
	hide()

func _layout() -> void:
	pass

func _modal_changed() -> void:
	if is_visible_in_tree():
		add_to_group("rpg_modal")
		var focused := get_viewport().gui_get_focus_owner()
		if focused:
			focused.release_focus()
	elif is_in_group("rpg_modal"):
		remove_from_group("rpg_modal")

func _drag(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		dragging = event.pressed
	if event is InputEventMouseMotion and dragging:
		window.position = (window.position+event.relative*window.scale).clamp(Vector2.ZERO,size-window.size*window.scale)

func cancel() -> void:
	hide()
	dragging = false
	dismissed.emit()

