extends Node3D
## Standalone cast review. Space cycles gestures, arrows change the group.
const Cast = preload("res://scripts/townsfolk.gd")
var pages: Array[Array] = []
var page := 0
var gesture := 0
var actors: Array[Node3D] = []
const CLIPS = ["Idle","Wave","Talk"]

func _ready():
	var roster = JSON.parse_string(FileAccess.get_file_as_string(Cast.ROSTER))
	var camera := Camera3D.new()
	add_child(camera)
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.size = 3.05
	camera.look_at_from_position(Vector3(0,2.1,8),Vector3(0,.95,0))
	camera.current = true
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("222134")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("fff0ef")
	env.ambient_light_energy = .56
	env.tonemap_exposure = .61
	camera.environment = env
	for key in roster:
		if pages.is_empty() or pages.back().size() == 3 or key in ["crown_watch","fenn","kest"]:
			pages.append([])
		var actor = Cast.create(key)
		pages.back().append(actor)
		add_child(actor)
		actor.rotation.y = .155
		actors.append(actor)
		var label := Label3D.new()
		actor.add_child(label)
		label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		label.position.y = -.337
		label.font_size = 32
		label.pixel_size = .0038
		label.modulate = Color("ffda93")
		label.text = roster[key].name+"\n"+roster[key].role
		var disc := MeshInstance3D.new()
		actor.add_child(disc)
		var shape := CylinderMesh.new()
		shape.top_radius = .76
		shape.bottom_radius = .74
		shape.height = .055
		disc.mesh = shape
		disc.position.y = -.028
		var mat := StandardMaterial3D.new()
		mat.albedo_color = Color("4a4052")
		disc.material_override = mat
	show_cast()

func show_cast():
	for i in actors.size():
		var slot := pages[page].find(actors[i])
		actors[i].visible = slot >= 0
		if slot < 0:
			continue
		actors[i].position.x = (slot - (pages[page].size()-1)*.5)*1.71
		var ap: AnimationPlayer = actors[i].find_child("AnimationPlayer",true,false)
		var clip := String(CLIPS[gesture])
		ap.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
		ap.play(clip,.15)

func _unhandled_key_input(event):
	if event.is_pressed():
		if event.keycode == KEY_SPACE: gesture = (gesture+1)%3
		elif event.keycode == KEY_RIGHT: page = (page+1)%pages.size()
		elif event.keycode == KEY_LEFT: page = posmod(page-1,pages.size())
		show_cast()
