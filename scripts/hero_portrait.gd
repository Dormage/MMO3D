extends TextureRect

var preview: SubViewport
var mannequin: CharacterBody3D
var facing := -.37

func _ready() -> void:
	expand_mode = EXPAND_IGNORE_SIZE
	gui_input.connect(_spin)
	mouse_default_cursor_shape = CURSOR_DRAG

func build() -> void:
	preview = SubViewport.new()
	preview.size = Vector2i(568,740)
	preview.own_world_3d = true
	preview.transparent_bg = true
	preview.msaa_3d = Viewport.MSAA_4X
	add_child(preview)
	texture = preview.get_texture()
	var cam := Camera3D.new()
	preview.add_child(cam)
	cam.fov = 34
	cam.look_at_from_position(Vector3(0,1.43,4.62),Vector3(0,1.08,0))
	var env := Environment.new()
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("eee3ff")
	env.ambient_light_energy = .95
	cam.environment = env
	for x in [-1,1]:
		var lamp := OmniLight3D.new()
		lamp.position = Vector3(1.6*x,2.4,x*1.6)
		lamp.omni_range = 5
		lamp.light_energy = 2.15
		lamp.light_color = Color("ffe6bf") if x>0 else Color("96bbff")
		preview.add_child(lamp)
	mannequin = load("res://scripts/player_controller.gd").new()
	mannequin.preview_only = true
	preview.add_child(mannequin)
	mannequin.rotation.y = facing

func _spin(e: InputEvent) -> void:
	if e is InputEventMouseMotion and e.button_mask & MOUSE_BUTTON_MASK_LEFT:
		facing += e.relative.x*.015
		mannequin.rotation.y = facing

func focus_face(close_up: bool) -> void:
	var cam := preview.get_camera_3d()
	if close_up:
		cam.fov = 33
		cam.look_at_from_position(Vector3(0,2.13,1.96),Vector3(0,1.91,0))
	else:
		cam.look_at_from_position(Vector3(0,1.43,4.62),Vector3(0,1.08,0))
		_frame_weapon()

func dress(worn: Dictionary) -> void:
	mannequin.apply_inventory(worn)
	_frame_weapon()

func _frame_weapon() -> void:
	# Keep long weapons inside the portrait when the character rotates.
	preview.get_camera_3d().fov = 39 if mannequin.equipment.main_hand[0] in ["scythe","long_spear","trident","great_bow"] else 34
