extends Control
## City coordinates share the website's 3200 × 2000 illustration space.
signal chosen(city: String)
signal cancelled

const Style := preload("res://scripts/rpg_skin.gd")
const Chart := preload("res://scripts/world_chart.gd")
const CITIES := {
	"town": {
		"title":"Greenmarch", "point":Chart.TOWN,
		"pin":preload("res://assets/ui/origins/pin-town.svg"),
		"scene":preload("res://assets/ui/origins/region-town.webp"),
		"description":"Green meadows, orchards and woodland paths surround Greenmarch."
	},
	"desert": {
		"title":"Ashkari Bazaar", "point":Chart.DESERT,
		"pin":preload("res://assets/ui/origins/pin-desert.svg"),
		"scene":preload("res://assets/ui/origins/region-desert.webp"),
		"description":"Beyond the shaded stalls of Ashkari Bazaar lie sunlit dunes and palms."
	}
}
const GUIDE := "Choose your home city. You’ll return here if you fall."
const ATLAS_SIZE := Chart.WORLD.size
var backdrop := ShaderMaterial.new()
var orbit := VideoStreamPlayer.new()
var overlay := Control.new()
var pins := {}
var title := Label.new()
var detail := Label.new()
var back := Button.new()
var transition: Tween
var selected := ""
var light := Vector2.ZERO
var hovered := ""

func _ready() -> void:
	hide()
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	var art := ColorRect.new()
	add_child(art)
	art.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	art.material = backdrop
	backdrop.shader = preload("res://shaders/origin_map.gdshader")
	backdrop.set_shader_parameter("atlas",Chart.ATLAS)
	backdrop.set_shader_parameter("city",CITIES.town.scene)
	# Sample the decoded texture in the same shader as the atlas, so the
	# transition and the moving background share one aspect-correct crop.
	add_child(orbit)
	orbit.expand = true
	orbit.loop = true
	orbit.mouse_filter = MOUSE_FILTER_IGNORE
	orbit.position = Vector2(-2,-2)
	orbit.size = Vector2.ONE
	add_child(overlay)
	overlay.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	for label in [title,detail]:
		overlay.add_child(label)
		Style.heading(label)
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		label.mouse_filter = MOUSE_FILTER_IGNORE
		label.add_theme_constant_override("outline_size",5)
		label.add_theme_color_override("font_outline_color",Color("130e18b0"))
	title.text = "Where will your adventure begin?"
	detail.text = GUIDE
	detail.add_theme_color_override("font_color",Style.PALE)
	for city in CITIES:
		_pin(city)
	overlay.add_child(back)
	Style.gild(back)
	back.pressed.connect(cancelled.emit)
	resized.connect(_layout)
	_layout()

func _pin(city: String) -> void:
	var data: Dictionary = CITIES[city]
	backdrop.set_shader_parameter(city,data.point / ATLAS_SIZE)
	var button := Button.new()
	overlay.add_child(button)
	button.flat = true
	button.accessibility_name = data.title + ". " + data.description
	button.mouse_default_cursor_shape = CURSOR_POINTING_HAND
	for state in ["normal","pressed","hover","focus","disabled","hover_pressed"]:
		button.add_theme_stylebox_override(state,StyleBoxEmpty.new())
	var emblem := TextureRect.new()
	button.add_child(emblem)
	emblem.texture = data.pin
	emblem.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	emblem.mouse_filter = MOUSE_FILTER_IGNORE
	var nameplate := Style.heading(Label.new())
	button.add_child(nameplate)
	nameplate.text = data.title
	nameplate.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	nameplate.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	nameplate.mouse_filter = MOUSE_FILTER_IGNORE
	var frame := Style.box(Color("1d1011f4"),Color("c99349"))
	frame.shadow_size = 6
	frame.shadow_color = Color("11070bc0")
	nameplate.add_theme_stylebox_override("normal",frame)
	pins[city] = {"button":button, "emblem":emblem, "label":nameplate, "frame":frame}
	button.pressed.connect(_travel.bind(city))
	button.mouse_entered.connect(func(): hovered = city)
	button.mouse_exited.connect(func():
		if hovered == city:
			hovered = ""
	)

func _layout() -> void:
	if not size.x or not size.y:
		return
	var map_size := ATLAS_SIZE * minf(size.x / ATLAS_SIZE.x, size.y / ATLAS_SIZE.y)
	var scene_size := Vector2(16,9) * maxf(size.x / 16., size.y / 9.)
	backdrop.set_shader_parameter("map_scale",size/map_size)
	backdrop.set_shader_parameter("city_scale",size/scene_size)
	var unit := minf(size.x / 1150., size.y / 720.)
	title.add_theme_font_size_override("font_size",roundi(38*unit))
	title.size = Vector2(size.x,72*unit)
	title.position.y = 3*unit
	detail.add_theme_font_size_override("font_size",roundi(21*unit))
	detail.size = Vector2(size.x,68*unit)
	detail.position.y = size.y - detail.size.y
	back.add_theme_font_size_override("font_size",roundi(17*unit))
	back.size = Vector2(116,40)*unit
	back.position = Vector2(26,24)*unit
	for city in pins:
		var pin: Dictionary = pins[city]
		var point: Vector2 = size*.5 + (CITIES[city].point / ATLAS_SIZE - Vector2(.5,.5))*map_size
		var width := (176. if city == "town" else 202.) * unit
		pin.button.size = Vector2(width,112*unit)
		pin.button.position = point - Vector2(width*.5,(51 if city=="desert" else 64)*unit)
		pin.emblem.size = Vector2(56,67.2)*unit
		pin.emblem.position = Vector2((width-pin.emblem.size.x)*.5,0)
		pin.emblem.pivot_offset = Vector2(pin.emblem.size.x*.5,pin.emblem.size.y)
		pin.label.add_theme_font_size_override("font_size",roundi(22*unit))
		pin.label.size = Vector2(width,40*unit)
		pin.label.position.y = 70*unit

func _process(delta: float) -> void:
	if not is_visible_in_tree():
		return
	if orbit.is_playing() and orbit.stream_position > 0. and not backdrop.get_shader_parameter("moving"):
		var frame := orbit.get_video_texture()
		if frame and frame.get_width() > 1:
			backdrop.set_shader_parameter("film",frame)
			backdrop.set_shader_parameter("moving",true)
	if not overlay.visible:
		return
	var active := selected if selected else hovered
	if not active:
		for city in pins:
			if pins[city].button.has_focus():
				active = city
	detail.text = CITIES[active].description if active else GUIDE
	var target := Vector2(float(active == "town"),float(active == "desert"))
	light = light.lerp(target,1.0-exp(-delta*12.))
	backdrop.set_shader_parameter("highlight",light)
	for city in pins:
		var pin: Dictionary = pins[city]
		var weight := light.x if city == "town" else light.y
		pin.emblem.scale = Vector2.ONE * (1.0 + weight*.18)
		pin.label.modulate = Color.WHITE.lerp(Color(1.25,1.25,1.25),weight)
		pin.frame.shadow_color = Color("11070bc0").lerp(Color("f3a332b0"),weight)

func open(first: bool, returning := false) -> void:
	if returning:
		selected = ""
		hovered = ""
		back.disabled = false
	else:
		reset()
	back.text = "Sign out" if first else "Back"
	show()
	overlay.show()
	overlay.modulate.a = 0.
	transition = create_tween().set_parallel().set_pause_mode(Tween.TWEEN_PAUSE_PROCESS)
	if returning:
		transition.tween_property(backdrop,"shader_parameter/journey",0.,.55)
		transition.tween_callback(_stop_orbit).set_delay(.55)
	else:
		backdrop.set_shader_parameter("journey",0.)
		backdrop.set_shader_parameter("reveal",0.)
		transition.tween_property(backdrop,"shader_parameter/reveal",1.,.72)
	transition.tween_property(overlay,"modulate:a",1.,.32).set_delay(.32)

func _unhandled_key_input(event: InputEvent) -> void:
	if is_visible_in_tree() and not selected and event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		cancelled.emit()

func _travel(city: String) -> void:
	if selected or not visible:
		return
	selected = city
	transition.kill()
	backdrop.set_shader_parameter("reveal",1.)
	backdrop.set_shader_parameter("destination",CITIES[city].point/ATLAS_SIZE)
	backdrop.set_shader_parameter("city",CITIES[city].scene)
	_stop_orbit()
	var path := "res://assets/ui/origins/%s.ogv" % city
	if DisplayServer.get_name() != "headless" and ResourceLoader.exists(path):
		orbit.stream = load(path)
		orbit.play()
	back.disabled = true
	transition = create_tween().set_parallel().set_pause_mode(Tween.TWEEN_PAUSE_PROCESS)
	transition.tween_property(overlay,"modulate:a",0.,.19)
	transition.tween_property(backdrop,"shader_parameter/journey",1.,.9)
	# Let the unobstructed view settle briefly before revealing the editor.
	transition.chain().tween_interval(.42)
	transition.chain().tween_callback(func():
		overlay.hide()
		chosen.emit(city)
	)

func _stop_orbit() -> void:
	backdrop.set_shader_parameter("moving",false)
	backdrop.set_shader_parameter("film",null)
	orbit.stop()
	orbit.stream = null

func reset() -> void:
	_stop_orbit()
	if transition:
		transition.kill()
	selected = ""
	hovered = ""
	light = Vector2.ZERO
	back.disabled = false
	hide()
