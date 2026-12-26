extends Label
## Title strip. Positions and bounds are in the panel parent's UI coordinates.
const RpgStyle := preload("res://scripts/rpg_skin.gd")
signal moved(point: Vector2)
var placed := Vector2.INF
var dragging := false
var _panel: Control
var _key: String
var _settings: Node
var _default := Vector2.ZERO
var _changed := false
var _grab := Vector2.ZERO
var _limits := Rect2()
var _inset := StyleBoxEmpty.new()

func attach(panel: Control, key: String, title := "", compact := false) -> void:
	_panel = panel
	_key = key
	_settings = panel.get_node("/root/Controls")
	_settings.window_positions_reset.connect(_reset)
	placed = _settings.window_positions.get(key,Vector2.INF)
	text = title
	RpgStyle.heading(self)
	add_theme_font_size_override("font_size",15 if compact else 20)
	clip_text = true
	text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_inset.content_margin_left = 25 if compact else 38
	_inset.content_margin_top = 0 if compact else 15
	_inset.content_margin_right = 21
	if compact and title.is_empty():
		_inset.content_margin_left = 0
		_inset.content_margin_right = 0
	add_theme_stylebox_override("normal",_inset)
	mouse_filter = MOUSE_FILTER_STOP
	mouse_default_cursor_shape = CURSOR_MOVE
	visibility_changed.connect(_release)

func place(area: Vector2, initial: Vector2, left := 0.) -> void:
	var start := Vector2(left,0)
	var end := (area-_panel.size*_panel.scale).max(start)
	_limits = Rect2(start,end-start)
	# Keep the requested position intact when a smaller viewport temporarily clips it.
	_default = initial.round().clamp(start,end)
	if not dragging:
		placed = _settings.window_positions.get(_key,Vector2.INF)
	_panel.position = placed.clamp(start,end) if placed.is_finite() else _default

func _reset() -> void:
	_changed = false
	dragging = false
	placed = Vector2.INF
	_panel.position = _default
	moved.emit(_default)

func _release() -> void:
	dragging = false
	if _changed:
		_changed = false
		_settings.window_positions[_key] = placed
		_settings.save()

func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		if not event.pressed:
			_release()
			return
		dragging = true
		_grab = event.position*_panel.scale
	elif event is InputEventMouseMotion and dragging:
		if (event.button_mask & MOUSE_BUTTON_MASK_LEFT) == 0:
			_release()
			return
		var desired: Vector2 = _panel.position+event.position*_panel.scale-_grab
		placed = desired.round().clamp(_limits.position,_limits.end)
		_changed = true
		_panel.position = placed
		moved.emit(placed)

func _draw() -> void:
	if text.is_empty():
		for i in 3:
			for j in 2:
				draw_circle(size*.5+Vector2(j*5-2.5,i*5-5),1.25,RpgStyle.GOLD)
		return
	var gem := Vector2(_inset.content_margin_left-10,roundf((size.y+_inset.content_margin_top)*.5))
	draw_colored_polygon(PackedVector2Array([gem+Vector2.UP*6,gem+Vector2.RIGHT*4,gem+Vector2.DOWN*6,gem+Vector2.LEFT*4]),RpgStyle.GOLD)
	draw_line(gem+Vector2.UP*3,gem+Vector2.DOWN*3,Color("934a16"),1.5)
	for i in 3:
		for j in 2:
			draw_circle(Vector2(size.x-5-j*5,gem.y-5+i*5),1.25,Color("d4a561"))
