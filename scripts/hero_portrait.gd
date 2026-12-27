extends TextureRect

var preview: SubViewport
var mannequin: CharacterBody3D
var facing := -.37
var _fit_pending := false
var _face_only := false
var _base_fov := 34.0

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
	mannequin._sk.skeleton_updated.connect(_fit_glow)
	mannequin.rotation.y = facing

func _spin(e: InputEvent) -> void:
	if e is InputEventMouseMotion and e.button_mask & MOUSE_BUTTON_MASK_LEFT:
		facing += e.relative.x*.015
		mannequin.rotation.y = facing
		_fit_pending = not _face_only

func focus_face(close_up: bool) -> void:
	_face_only = close_up
	var cam := preview.get_camera_3d()
	if close_up:
		_fit_pending = false
		cam.h_offset = 0.0
		cam.fov = 33
		cam.look_at_from_position(Vector3(0,2.13,1.96),Vector3(0,1.91,0))
	else:
		cam.look_at_from_position(Vector3(0,1.43,4.62),Vector3(0,1.08,0))
		_frame_weapon()

func dress(worn: Dictionary) -> void:
	mannequin.apply_inventory(worn)
	if not _face_only:
		_frame_weapon()

func _frame_weapon() -> void:
	_fit_pending = true
	preview.get_camera_3d().h_offset = 0.0
	_base_fov = 39.0 if mannequin.equipment.main_hand[0] in ["scythe","long_spear","trident","great_bow"] else 34.0
	preview.get_camera_3d().fov = _base_fov

# Wait for the new grip to settle. Fit only on dress/rotation so idle breathing
# never pumps the camera, and preserve the separate HUD face framing.
func _fit_glow() -> void:
	if not _fit_pending:
		return
	_fit_pending = false
	var cam := preview.get_camera_3d()
	var weapon: Node3D = mannequin._weapon
	if not weapon:
		return
	var aspect := float(preview.size.x) / preview.size.y
	var slope := tan(deg_to_rad(_base_fov) * 0.5)
	var offset := 0.0
	for point: Vector3 in weapon.get_meta("aura_ends", PackedVector3Array()):
		var p := cam.to_local(weapon.to_global(point))
		var overhang := absf(p.x) + 0.13 - slope * aspect * -p.z
		if not mannequin._is_bow:
			offset = signf(p.x) * clampf(overhang, 0.0, 0.38)
		slope = maxf(slope, (absf(p.x-offset) + 0.13) / (-p.z * aspect))
		slope = maxf(slope, (absf(p.y) + 0.13) / -p.z)
	# A long sword shifts the crop toward the weapon. Keep the opposite
	# edge wide enough for a round ward, even with an unenchanted main hand.
	var shield: Node3D = mannequin._shield
	var disc := shield.get_node_or_null("Ward") as MeshInstance3D if shield else null
	if disc and disc.mesh is QuadMesh:
		var radius: float = disc.mesh.size.x * 0.47
		for i in 16:
			var rim := Vector3.RIGHT.rotated(Vector3.BACK, TAU*i/16.0) * radius
			var p := cam.to_local(disc.to_global(rim))
			slope = maxf(slope, (absf(p.x-offset) + 0.04) / (-p.z * aspect))
			slope = maxf(slope, (absf(p.y) + 0.04) / -p.z)
	cam.h_offset = offset
	cam.fov = rad_to_deg(2.0 * atan(slope))
