extends TextureRect

var preview: SubViewport
var mannequin: CharacterBody3D
var facing := -.37
var on_dais := false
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
		if not on_dais:
			_fit_pending = not _face_only

func focus_face(close_up: bool) -> void:
	_face_only = close_up
	var cam := preview.get_camera_3d()
	cam.v_offset = .45 if close_up and mannequin._levitating() else 0.
	if close_up:
		_fit_pending = false
		cam.h_offset = 0.0
		cam.projection = Camera3D.PROJECTION_PERSPECTIVE
		cam.fov = 33
		cam.look_at_from_position(Vector3(0,2.13,1.96),Vector3(0,1.91,0))
	else:
		cam.look_at_from_position(Vector3(0,1.43,4.62),Vector3(0,1.08,0))
		_frame_weapon()

func dress(worn: Dictionary) -> void:
	mannequin.apply_inventory(worn)
	if _face_only:
		preview.get_camera_3d().v_offset = .45 if mannequin._levitating() else 0.
	if not _face_only:
		_frame_weapon()

# The selection dais stays at the same screen point even with an asymmetric
# grip. An orthographic turntable also keeps the near end of a long weapon
# from growing as it swings towards the camera.
const DAIS_PITCH := deg_to_rad(13.)
const DAIS_BASE := .79
const DAIS_HEIGHT := 3.95

func _frame_dais(height: float) -> void:
	var cam := preview.get_camera_3d()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.rotation.x = -DAIS_PITCH
	cam.size = height
	cam.position = cam.basis * Vector3(0,(DAIS_BASE-.5)*height,7.)

func _fit_dais() -> void:
	# Fit the entire circle traced by each glow point once, after equipping.
	# The viewport is wide enough for a shield even with empty hands.
	var height := DAIS_HEIGHT
	var weapon: Node3D = mannequin._weapon
	if weapon and weapon.visible:
		for key in ["aura_ends","aura_arc"]:
			for point in weapon.get_meta(key,PackedVector3Array()):
				var p := weapon.to_global(point)
				var radius := Vector2(p.x,p.z).length()
				var rise := radius*sin(DAIS_PITCH)
				var y := p.y*cos(DAIS_PITCH)
				height = maxf(height,(y+rise+.2)/DAIS_BASE)
				height = maxf(height,(rise-y+.12)/(1.-DAIS_BASE))
	# Leave headroom for animated wing tips, even on an unarmed hero.
	if mannequin._sk.find_child("BossRelic",true,false):
		height = maxf(height,6.1 if mannequin._levitating() else 5.2)
	_frame_dais(height)

func _frame_weapon() -> void:
	_fit_pending = true
	preview.get_camera_3d().h_offset = 0.0
	if on_dais:
		_frame_dais(DAIS_HEIGHT)
		return
	_base_fov = 39.0 if mannequin.weapon_key() in ["scythe","long_spear","trident","great_bow"] else 34.0
	preview.get_camera_3d().fov = _base_fov

# Wait for the new grip to settle. Fit only on dress/rotation so idle breathing
# never pumps the camera, and preserve the separate HUD face framing.
func _fit_glow() -> void:
	if not _fit_pending:
		return
	_fit_pending = false
	if on_dais:
		_fit_dais()
		return
	var cam := preview.get_camera_3d()
	var weapon: Node3D = mannequin._weapon
	if not weapon or not weapon.visible:
		return
	var aspect := float(preview.size.x) / preview.size.y
	var slope := tan(deg_to_rad(_base_fov) * 0.5)
	var offset := 0.0
	var ends: PackedVector3Array = weapon.get_meta("aura_ends", PackedVector3Array())
	# On a hook the widest part is before the tip. Leave room for the
	# moving strands around it as the character rotates.
	var margin := 0.13
	if weapon.has_meta("aura_arc"):
		margin = 0.27
		ends = ends.duplicate()
		ends.append_array(weapon.get_meta("aura_arc"))
	if not mannequin._is_bow:
		for i in ends.size():
			if i == 1: # Pommel
				continue
			var front := cam.to_local(weapon.to_global(ends[i]))
			var overhang := absf(front.x) + margin - slope * aspect * -front.z
			if overhang > absf(offset):
				offset = signf(front.x) * minf(overhang, 0.38)
	for point in ends:
		var p := cam.to_local(weapon.to_global(point))
		slope = maxf(slope, (absf(p.x-offset) + margin) / (-p.z * aspect))
		slope = maxf(slope, (absf(p.y) + margin) / -p.z)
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
	var relic := mannequin._sk.find_child("BossRelic",true,false) as MeshInstance3D
	if relic:
		# Project the actual outline including the downstroke and the outer tips.
		offset = 0.
		var bounds := relic.mesh.get_aabb().grow(.13)
		for i in 8:
			var corner := bounds.get_endpoint(i)
			var p := cam.to_local(relic.to_global(corner))
			slope = maxf(slope,(absf(p.x)+.16)/(aspect*maxf(1.0,-p.z)))
			slope = maxf(slope,(absf(p.y)+.41)/maxf(1.0,-p.z))
	cam.h_offset = offset
	cam.fov = rad_to_deg(2.0 * atan(slope))
