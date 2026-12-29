extends Control
## Shared tier frame and item art. The owning control handles input and counts.
const Catalog := preload("res://scripts/item_catalog.gd")
const FRAME_SHADER := preload("res://shaders/item_frame.gdshader")
const ICON_SHADER := preload("res://shaders/item_icon.gdshader")
const FRAMES := [
	preload("res://assets/ui/rpg/T1.png"),preload("res://assets/ui/rpg/T2.png"),
	preload("res://assets/ui/rpg/T3.png"),preload("res://assets/ui/rpg/T4.png"),
	preload("res://assets/ui/rpg/T5.png"),preload("res://assets/ui/rpg/T6.png")
]
var frame := TextureRect.new()
var art := TextureRect.new()
var rim := ShaderMaterial.new()
var shine := ShaderMaterial.new()
static var spacer: ImageTexture

func _init() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	for layer in [frame,art]:
		add_child(layer)
		layer.mouse_filter = MOUSE_FILTER_IGNORE
		layer.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		layer.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	frame.texture_filter = TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	art.texture_filter = TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	# Reserve space for the gems at the edges of the rarity frame.
	art.anchor_left = .04
	art.anchor_top = .04
	art.anchor_right = .96
	art.anchor_bottom = .96
	art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	rim.shader = FRAME_SHADER
	shine.shader = ICON_SHADER
	frame.material = rim
	art.material = shine
	resized.connect(_resize_layers)
	art.resized.connect(_resize_layers)

func _resize_layers() -> void:
	frame.pivot_offset = size*.5
	art.pivot_offset = art.size*.5
	shine.set_shader_parameter("icon_size",art.size*.9)

func display(texture: Texture2D, item: Dictionary, state := 1, selected := false) -> void:
	var tier := clampi(item.get("tier",1),1,6)
	var tint: Color = Catalog.RELIC_TINT if str(item.get("key","")).begins_with("relic_") else Catalog.COLORS[tier-1]
	frame.texture = FRAMES[tier-1]
	rim.set_shader_parameter("state",state)
	rim.set_shader_parameter("selected",selected)
	rim.set_shader_parameter("tint",tint)
	shine.set_shader_parameter("tier",tier)
	shine.set_shader_parameter("tint",tint)
	art.texture = texture
	art.visible = state == 1 and texture != null
	set_meta("inspect_item",item if state == 1 else {})

func follow_hover(host: Control) -> void:
	host.mouse_entered.connect(rim.set_shader_parameter.bind("hovered",true))
	host.mouse_exited.connect(rim.set_shader_parameter.bind("hovered",false))

# Reserve the native Button icon's layout space without shading its text or skin.
static func button(host: Button, texture: Texture2D, item: Dictionary, width: int) -> void:
	var view = host.get_node_or_null("ItemIcon")
	host.set_meta("inspect_item",item)
	if not texture:
		host.icon = null
		if view: view.hide()
		return
	if not view:
		view = new()
		view.name = "ItemIcon"
		host.add_child(view)
		view.follow_hover(host)
	if not spacer:
		var image := Image.create(64,64,false,Image.FORMAT_RGBA8)
		image.fill(Color.TRANSPARENT)
		spacer = ImageTexture.create_from_image(image)
	host.icon = spacer
	host.add_theme_constant_override("icon_max_width",width)
	var alignment := host.icon_alignment
	var x := .5
	var inset := 0.
	if alignment != HORIZONTAL_ALIGNMENT_CENTER:
		var right := alignment == HORIZONTAL_ALIGNMENT_RIGHT
		x = 1. if right else 0.
		var margin := host.get_theme_stylebox("normal").get_margin(SIDE_RIGHT if right else SIDE_LEFT)
		inset = -margin if right else margin
	view.anchor_left = x
	view.anchor_top = .5
	view.anchor_right = x
	view.anchor_bottom = .5
	view.position = (host.size*Vector2(x,.5)-Vector2(width*x,width*.5)+Vector2(inset,0)).round()
	view.size = Vector2.ONE*width
	view.display(texture,item)
	view.show()
