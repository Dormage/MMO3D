extends RefCounted
## Shared timber, leather and vellum surfaces. UVs follow control size without stretching the grain.
const SURFACE := preload("res://shaders/rpg_surface.gdshader")
const GOLD := Color("ffda8c")
const PALE := Color("f6e5c4")
const MUTED := Color("d6bb93")
const INK := Color("402211")
enum Surface { WOOD, LEATHER, PAPER, NICHE }
static var serif: SystemFont

static func font() -> Font:
	if not serif:
		serif = SystemFont.new()
		serif.font_names = PackedStringArray(["Georgia","Liberation Serif","DejaVu Serif","serif"])
		serif.font_weight = 700
	return serif

static func box(fill: Color, edge: Color, padding := 0) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = fill
	style.border_color = edge
	style.set_border_width_all(1)
	style.set_corner_radius_all(3)
	style.set_content_margin_all(padding)
	return style

static func surface(parent: Control, kind: Surface, rect := Rect2()) -> ColorRect:
	var base := ColorRect.new()
	base.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(base)
	if rect.has_area():
		base.position = rect.position
		base.size = rect.size
	else:
		base.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var mat := ShaderMaterial.new()
	mat.shader = SURFACE
	mat.set_shader_parameter("kind",kind)
	base.material = mat
	base.resized.connect(func(): mat.set_shader_parameter("extent",base.size))
	mat.set_shader_parameter("extent",base.size)
	return base

static func frame(panel: Panel) -> void:
	var shadow := box(Color("180d08"),Color("170a05"))
	shadow.set_corner_radius_all(15)
	shadow.shadow_size = 18
	shadow.shadow_color = Color(0,0,0,.61)
	panel.add_theme_stylebox_override("panel",shadow)
	surface(panel,Surface.WOOD)

# One animation per button, including controls that are re-styled on each refresh.
class ButtonGlow:
	extends RefCounted
	var button: Button
	var warmth := 0.
	var transition: Tween

	func _init(target: Button) -> void:
		button = target
		button.mouse_entered.connect(_highlight)
		button.mouse_exited.connect(_highlight)
		button.focus_entered.connect(_highlight)
		button.focus_exited.connect(_highlight)
		button.visibility_changed.connect(_reset)
		button.draw.connect(_draw)

	func _reset() -> void:
		if transition:
			transition.kill()
		warmth = 0.

	func _highlight() -> void:
		if not button.is_visible_in_tree():
			return
		if transition:
			transition.kill()
		var lit := button.is_hovered() or button.has_focus()
		transition = button.create_tween().set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		transition.tween_method(_warm,warmth,1. if lit else 0.,.14 if lit else .2)

	func _warm(value: float) -> void:
		warmth = value
		button.queue_redraw()

	func intensity() -> float:
		return 0. if button.disabled or button.get_draw_mode() == BaseButton.DRAW_PRESSED else warmth

	func _draw() -> void:
		var glow := intensity()
		var size := button.size
		var bounds := Rect2(Vector2.ZERO,size)
		if glow > .001:
			button.draw_rect(bounds,Color(1.,.52,.1,.13*glow))
			for i in 4:
				button.draw_rect(bounds.grow(i),Color(1.,.74,.34,glow*.83/(1.+i*i)),false,1.)
		if not button.disabled and not button.button_pressed:
			button.draw_line(Vector2(3,2),Vector2(size.x-3,2),Color("ffce7e35"))
			button.draw_line(Vector2(3,size.y-2),size-Vector2(3,2),Color("230e08b0"))

static func highlight(button: Button) -> ButtonGlow:
	if not button.has_meta("rpg_glow"):
		button.set_meta("rpg_glow",ButtonGlow.new(button))
	return button.get_meta("rpg_glow")

static func gild(button: Button, primary := false, left := 6., right := 6.) -> ButtonGlow:
	button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	var face := box(Color("77401c") if primary else Color("522a17"), GOLD if primary else Color("a2703d"))
	face.content_margin_left = left
	face.content_margin_right = right
	face.content_margin_top = 5
	face.content_margin_bottom = 5
	face.shadow_size = 3
	face.shadow_offset = Vector2(0,2)
	face.shadow_color = Color("0d0402bb")
	for state in ["normal","hover","pressed","hover_pressed","disabled","focus"]:
		var panel := face.duplicate() as StyleBoxFlat
		match state:
			"pressed","hover_pressed":
				panel.bg_color = Color("32170d")
				panel.border_color = GOLD
				panel.shadow_size = 0
			"disabled":
				panel.bg_color = Color("321e16")
				panel.border_color = Color("63442e")
				panel.shadow_size = 0
			"focus":
				panel.bg_color = Color.TRANSPARENT
				panel.border_color = GOLD
				panel.shadow_size = 0
		button.add_theme_stylebox_override(state,panel)
	button.add_theme_font_override("font",font())
	button.add_theme_font_size_override("font_size",15)
	button.add_theme_color_override("font_color",PALE)
	for state in ["hover","pressed","hover_pressed","focus"]:
		button.add_theme_color_override("font_"+state+"_color",Color("fff1bf"))
	button.add_theme_color_override("font_disabled_color",Color("b3997d"))
	if button is OptionButton:
		var popup: PopupMenu = button.get_popup()
		popup.add_theme_stylebox_override("panel",box(Color("2f180e"),Color("b67c40"),5))
		popup.add_theme_stylebox_override("hover",box(Color("77401c"),GOLD,4))
		popup.add_theme_color_override("font_color",PALE)
		popup.add_theme_color_override("font_hover_color",GOLD)
		popup.add_theme_font_size_override("font_size",15)
	return highlight(button)

static func slider(control: HSlider) -> void:
	control.add_theme_stylebox_override("slider",box(Color("211008"),Color("86522e"),4))
	control.add_theme_stylebox_override("grabber_area",box(Color("ad672d"),Color("e6ad58"),4))
	control.add_theme_stylebox_override("grabber_area_highlight",box(Color("d28b39"),GOLD,4))
	control.add_theme_color_override("grabber_modulate",GOLD)

static func scrollbar(bar: ScrollBar) -> void:
	bar.add_theme_stylebox_override("scroll",box(Color("1d0d07"),Color("623b22"),4))
	for state in ["grabber","grabber_highlight","grabber_pressed"]:
		var thumb := box(Color("996335") if state=="grabber" else Color("c48c4d"),GOLD,4)
		bar.add_theme_stylebox_override(state,thumb)

static func catalogue(list: ItemList) -> void:
	scrollbar(list.get_v_scroll_bar())
	for state in ["selected","selected_focus","hovered_selected","hovered_selected_focus"]:
		list.add_theme_stylebox_override(state,box(Color("77401c"),GOLD))
	list.add_theme_stylebox_override("hovered",box(Color("522a17"),Color("c79049")))
	list.add_theme_stylebox_override("focus",StyleBoxEmpty.new())
	list.add_theme_color_override("font_selected_color",GOLD)
	list.add_theme_font_size_override("font_size",15)

static func tree(list: Tree) -> void:
	for part in list.get_children(true):
		if part is VScrollBar: scrollbar(part)
	list.add_theme_stylebox_override("panel",StyleBoxEmpty.new())
	for state in ["selected","selected_focus","hovered_selected","hovered_selected_focus"]:
		list.add_theme_stylebox_override(state,box(Color("77401c"),GOLD))
	list.add_theme_stylebox_override("hovered",box(Color("522a17"),Color("c79049")))
	list.add_theme_stylebox_override("focus",StyleBoxEmpty.new())
	for state in ["font_selected_color","font_hovered_color","font_hovered_selected_color"]:
		list.add_theme_color_override(state,GOLD)
	list.add_theme_font_size_override("font_size",15)
	list.add_theme_constant_override("v_separation",6)
	list.add_theme_constant_override("item_margin",14)
	list.add_theme_constant_override("draw_guides",0)

static func field(edit: LineEdit) -> void:
	edit.add_theme_color_override("font_color",PALE)
	edit.add_theme_color_override("font_placeholder_color",MUTED)
	edit.add_theme_stylebox_override("normal",box(Color("241108"),Color("986332"),7))
	edit.add_theme_stylebox_override("focus",box(Color.TRANSPARENT,GOLD,7))

static func heading(label: Label) -> Label:
	label.add_theme_font_override("font",font())
	label.add_theme_color_override("font_color",GOLD)
	label.add_theme_color_override("font_shadow_color",Color("170900"))
	label.add_theme_constant_override("shadow_offset_y",2)
	return label

static func atlas(texture: Texture2D, region: Rect2) -> AtlasTexture:
	var tile := AtlasTexture.new()
	tile.atlas = texture
	tile.region = region
	return tile
