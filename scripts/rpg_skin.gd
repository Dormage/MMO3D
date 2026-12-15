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

static func gild(button: Button, primary := false) -> void:
	var normal := box(Color("32523d") if primary else Color("542c15"),Color("c3914e"),6)
	normal.border_width_bottom = 3
	button.add_theme_stylebox_override("normal",normal)
	button.add_theme_stylebox_override("hover",box(Color("46694c") if primary else Color("80491e"),GOLD,6))
	button.add_theme_stylebox_override("pressed",box(Color("301708"),GOLD,6))
	button.add_theme_stylebox_override("disabled",box(Color("382317"),Color("744b29"),6))
	button.add_theme_stylebox_override("focus",box(Color.TRANSPARENT,GOLD))
	button.add_theme_color_override("font_color",PALE)
	button.add_theme_color_override("font_hover_color",GOLD)
	button.add_theme_color_override("font_pressed_color",GOLD)
	button.add_theme_color_override("font_disabled_color",Color("ac8c68"))
	button.add_theme_font_override("font",font())
	button.add_theme_font_size_override("font_size",18)
	button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND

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
