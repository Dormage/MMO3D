extends Node3D
## F6 in eclipse_seraph.tscn. Drag to orbit, wheel to zoom, 1–7 for clips, E for eclipse.
const CLIPS := ["Idle", "Walk", "Run", "Attack", "Hit", "Death", "Nova"]
var motion
var cam := Camera3D.new()
var angle := 0.04
var pitch := 0.19
var dist := 16.65
var anim: AnimationPlayer
var aura := preload("res://scripts/eclipse_seraph.gd").new()

func _ready() -> void:
	var model := preload("res://assets/models/monsters/eclipse_seraph.glb").instantiate()
	add_child(model)
	model.add_child(aura)
	anim = model.find_child("AnimationPlayer", true, false)
	motion = preload("res://scripts/boss_motion.gd").new("eclipse_seraph",model)
	print("ECLIPSE SERAPH ", anim.get_animation_list())
	for clip in CLIPS:
		assert(anim.has_animation(clip))
		if clip in ["Idle","Walk","Run"]:
			anim.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
	anim.play("Idle")
	add_child(cam)
	cam.fov = 33
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = Sky.new()
	var stars := ShaderMaterial.new()
	stars.shader = preload("res://tests/seraph_stars.gdshader")
	env.sky.sky_material = stars
	env.background_color = Color("#150e23")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#bcb7ec")
	env.ambient_light_energy = 0.47
	cam.environment = env
	cam.attributes = CameraAttributesPractical.new()
	cam.attributes.exposure_multiplier = .66
	get_viewport().msaa_3d = Viewport.MSAA_4X
	for i in 3:
		var disk := MeshInstance3D.new()
		var mesh := CylinderMesh.new()
		mesh.top_radius = 4.08 - i * .12
		mesh.bottom_radius = mesh.top_radius
		mesh.height = [.28,.035,.08][i]
		disk.position.y = [-.255,-.0975,-.04][i]
		disk.mesh = mesh
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(["292344","cb9153","251731"][i])
		disk.material_override = m
		add_child(disk)
	_orbit()

func _orbit() -> void:
	var center := Vector3.UP*3.05
	cam.look_at_from_position(center+Vector3(sin(angle)*cos(pitch),sin(pitch),cos(angle)*cos(pitch))*dist,center)

func _process(_delta:float) -> void:
	var big := anim.assigned_animation=="Nova"
	var peak := 2.4 if big else 1.6
	var time := anim.current_animation_position if anim.assigned_animation in ["Attack","Nova"] else 0.
	motion.sample(minf(1.,time/peak),maxf(0.,(time-peak)*1.5),big)
	for mat in motion.accents:
		mat.set_shader_parameter("eclipse",aura.preview_eclipse)

func _input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo and e.keycode == KEY_E:
		aura.preview_eclipse = not aura.preview_eclipse
	if e is InputEventKey and e.pressed and not e.echo and e.keycode in range(KEY_1,KEY_7+1):
		anim.stop()
		anim.play(CLIPS[e.keycode-KEY_1])
	if e is InputEventMouseMotion and e.button_mask & MOUSE_BUTTON_MASK_LEFT:
		angle -= e.relative.x*.01
		pitch = clampf(pitch+e.relative.y*.01,-.12,1.45)
	if e is InputEventMouseButton and e.pressed and e.button_index in [4,5]:
		dist = clampf(dist+(-.5 if e.button_index==4 else .5),4,20)
	_orbit()
