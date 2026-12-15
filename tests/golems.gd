extends Node3D
## F6 in golems.tscn. Drag to orbit, wheel to zoom, 1–6 to change clips.
const CLIPS := ["Idle", "Walk", "Run", "Attack", "Hit", "Death"]
var cam := Camera3D.new()
var angle := 0.0
var pitch := 0.21
var dist := 17.5
var players: Array[AnimationPlayer] = []

func _ready() -> void:
	for i in 3:
		var model: Node3D = load("res://assets/models/monsters/golem%d.glb" % (i+1)).instantiate()
		model.position.x = (i-1)*5.1
		add_child(model)
		var anim: AnimationPlayer = model.find_child("AnimationPlayer", true, false)
		players.append(anim)
		for clip in CLIPS:
			assert(anim.has_animation(clip))
			if clip in ["Idle","Walk","Run"]:
				anim.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
		anim.play("Idle")
	var key := DirectionalLight3D.new()
	key.rotation_degrees = Vector3(-42,-33,0)
	add_child(key)
	add_child(cam)
	cam.fov = 33
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("#102641")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#bcb7ec")
	env.ambient_light_energy = 0.65
	cam.environment = env
	for i in 3:
		var disk := MeshInstance3D.new()
		var mesh := CylinderMesh.new()
		mesh.top_radius = 8.6 - i * .12
		mesh.bottom_radius = mesh.top_radius
		mesh.height = [.28,.035,.08][i]
		disk.position.y = [-.255,-.0975,-.04][i]
		disk.mesh = mesh
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(["292344","cb9153","20405b"][i])
		disk.material_override = m
		add_child(disk)
	_orbit()

func _orbit() -> void:
	var center := Vector3.UP*1.82 + Vector3.FORWARD*.35
	cam.look_at_from_position(center+Vector3(sin(angle)*cos(pitch),sin(pitch),cos(angle)*cos(pitch))*dist,center)

func _input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo and e.keycode in range(KEY_1,KEY_6+1):
		for anim in players:
			anim.stop()
			anim.play(CLIPS[e.keycode-KEY_1])
	if e is InputEventMouseMotion and e.button_mask & MOUSE_BUTTON_MASK_LEFT:
		angle -= e.relative.x*.01
		pitch = clampf(pitch+e.relative.y*.01,-.12,1.45)
	if e is InputEventMouseButton and e.pressed and e.button_index in [4,5]:
		dist = clampf(dist+(-.5 if e.button_index==4 else .5),4,32)
	_orbit()
