extends Node3D
## F6 to inspect the shipped rig and spells without connecting to a server.
const CLIPS := ["Idle","Walk","Run","Attack","Hit","Death","Nova"]
var region: String
var subject: String
var nova_ticks: float
var boss := PopulationActor.new()
var target := Node3D.new()
var camera := Camera3D.new()
var angle := -.32
var pitch := .22
var distance := 14.
var clock := 0.
var spell := ""

func _ready() -> void:
	for row in JSON.parse_string(FileAccess.get_file_as_string("res://data/%s_monsters.json"%region)).actors:
		if row.key==subject:
			boss.configure(row)
	add_child(boss)
	boss.set_physics_process(false)
	boss.rotation.y = 0.
	boss._play_idle()
	add_child(target)
	target.position.z = 5.
	add_child(camera)
	camera.fov = 34.
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("101524")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("bbdadc")
	env.ambient_light_energy = .42
	camera.environment = env
	var disk := MeshInstance3D.new()
	var stage := CylinderMesh.new()
	stage.top_radius = 9.
	stage.bottom_radius = 9.2
	stage.height = .24
	var stone := StandardMaterial3D.new()
	stone.albedo_color = Color("211a30")
	stage.material = stone
	disk.mesh = stage
	disk.position.y = -.12
	add_child(disk)
	_orbit()

func _orbit() -> void:
	var center := Vector3.UP*(boss.model_height*.48)
	var outward := Vector3(sin(angle)*cos(pitch),sin(pitch),cos(angle)*cos(pitch))
	camera.look_at_from_position(center+outward*distance,center)

func _toggle_special() -> void:
	pass

func _play(index:int) -> void:
	var strike = boss.strike
	if strike.visible:
		strike.stop_cast()
	spell = ""
	if index==7:
		_toggle_special()
	elif index in [3,6]:
		clock = 0.
		spell = strike.NOVA_SKILL[subject] if index==6 else subject
		strike.begin(0,nova_ticks if index==6 else boss.impact_delay*100.,target,spell)
	else:
		boss._player.stop()
		boss._player.play(CLIPS[index])

func _physics_process(delta:float) -> void:
	if spell.is_empty():
		return
	var strike = boss.strike
	clock += delta*100.
	if clock>=strike.impact and not strike.landed:
		strike.release(strike.impact,target,spell)
	strike.sample(clock)
	if not strike.visible:
		spell = ""

func _input(e:InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo and e.keycode in range(KEY_1,KEY_8+1):
		_play(e.keycode-KEY_1)
	if e is InputEventMouseMotion and e.button_mask & MOUSE_BUTTON_MASK_LEFT:
		angle -= e.relative.x*.01
		pitch = clampf(pitch+e.relative.y*.01,-.12,1.45)
		_orbit()
	if e is InputEventMouseButton and e.pressed and e.button_index in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_DOWN]:
		distance = clampf(distance+(-.6 if e.button_index==MOUSE_BUTTON_WHEEL_UP else .6),5.,32.)
		_orbit()
