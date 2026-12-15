extends Node3D
## White ice eruption. All geometry is sampled from one timeline in server ticks.
var boss
var start := -1.0
var impact := -1.0
var released := false
var local_time := 0.0
var radius := 0.0
var blades := MultiMesh.new()
var splinters := MultiMesh.new()
var field := ShaderMaterial.new()

func _ready() -> void:
	boss = get_parent()
	top_level = true
	hide()
	set_physics_process(false)
	var disc := MeshInstance3D.new()
	disc.mesh = PlaneMesh.new()
	field.shader = preload("res://scripts/rimefang_frost.gdshader")
	disc.material_override = field
	disc.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(disc)
	_batch(blades,24)
	_batch(splinters,56)

func _batch(batch: MultiMesh, count: int) -> void:
	var ice := PrismMesh.new()
	ice.size = Vector3(1,1,1)
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color("c1edff")
	mat.emission_enabled = true
	mat.emission = Color("58bdff")
	mat.emission_energy_multiplier = .85
	mat.roughness = .16
	ice.material = mat
	batch.mesh = ice
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.instance_count = count
	var node := MultiMeshInstance3D.new()
	node.multimesh = batch
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(node)

func begin_local() -> void:
	local_time = 0
	_begin(0,100,boss.attack_reach+boss.body_radius)
	set_physics_process(true)

func _physics_process(delta: float) -> void:
	local_time += delta*100
	_draw_phase(local_time)

func _begin(first: float, last: float, reach: float) -> void:
	start = first
	impact = last
	released = false
	radius = reach
	global_position = boss.global_position + Vector3.UP*.085
	get_child(0).scale = Vector3(reach,1,reach)
	boss.combat_pose("attack",boss.attack_duration)
	show()

func release(tick: float) -> void:
	if boss._dead:
		return
	if not visible or impact != tick:
		_begin(tick-100,tick,boss.attack_reach+boss.body_radius)
	released = true

func stop_cast() -> void:
	if not visible:
		return
	hide()
	set_physics_process(false)
	if not boss._dead and boss._player.current_animation == boss._clips.attack:
		boss._emote_time = 0
		boss._play_idle()

func sample(now: float, cast: Dictionary) -> void:
	if boss._dead:
		stop_cast()
		return
	if not cast.is_empty() and cast.start != start:
		_begin(cast.start,cast.end,cast.reach)
	if visible and cast.is_empty() and not released:
		stop_cast()
	if visible:
		_draw_phase(now)

func _draw_phase(now: float) -> void:
	var t := (now-impact)*.01
	if boss._dead or t >= .8:
		stop_cast()
		return
	if not released:
		t = minf(t,-.001)
		global_position = boss.global_position + Vector3.UP*.085
	# Attack's downward slam is keyed at one second in the 54-frame clip.
	if boss._player.current_animation == boss._clips.attack:
		boss._emote_time = maxf(.04,.8-t)
		boss._player.seek(clampf(1+t,0,1.79),true)
	field.set_shader_parameter("phase",t)
	blades.visible_instance_count = 0 if t < 0 else blades.instance_count
	if t >= 0:
		for i in blades.instance_count:
			var a := TAU*i/blades.instance_count
			var h := (.85+.47*sin(i*7.4))*smoothstep(0,.12,t)*(1-smoothstep(.35,.76,t))
			var base := Basis(Vector3.UP,a)*Basis(Vector3.RIGHT,.42)
			var pos := base.z*radius*(.68+.12*cos(i*4.1))
			pos.y = 0
			blades.set_instance_transform(i,Transform3D(base.scaled_local(Vector3(.32,maxf(.001,h),.18)),pos+base.y*h*.46))
	for i in splinters.instance_count:
		var a := i*2.4
		var axis := Vector3(sin(a),0,cos(a))
		var f := fposmod(i*.618,1)
		var pos := axis*radius*(.26+.7*f)
		var size := .045
		if t < 0:
			pos *= 1.0-.52*(1+t)
			pos.y = fposmod(f+t,1)*1.5
			size *= .25+.75*(1+t)
		else:
			pos *= .55+t
			pos.y = maxf(0,t*(3+6*f)-9*t*t)
			size *= 1.8*(1-smoothstep(.22,.8,t))
		var rot := Basis(axis,i+t*9)
		splinters.set_instance_transform(i,Transform3D(rot.scaled_local(Vector3(size,size*3,size)),pos))
