extends "res://scripts/armor_effect.gd"
## Short, additive accents. Follow the animated joint without inheriting rig scale.
const Gear := preload("res://scripts/equipment.gd")
var anchor: Node3D
var follow := false

func _process(_delta: float) -> void:
	if follow:
		if not is_instance_valid(anchor):
			queue_free()
			return
		global_position = anchor.global_position

func pulse(source: Node3D, id: String, rank: int, joint: Node3D, victim: Node3D = null) -> void:
	fx = source
	action = id
	tier = rank
	count = 3 + rank
	size_factor = 0.72 + rank * 0.09
	anchor = joint
	follow = true
	global_basis = fx.player._pivot.global_basis.orthonormalized()
	global_position = anchor.global_position
	var hue := Color(Gear.GEMS.get(id,"ffb65c")).lightened(0.13)
	if id == "gloves":
		hue = Gear.Aura.COLORS[rank-1]
	pigment = _ink(hue)
	accent = _ink(hue.lerp(Color.WHITE,0.68))
	pigment.emission_energy_multiplier = 0.32 + rank * 0.13
	var life := 0.56
	match id:
		"stormglass_amulet":
			if victim:
				follow = false
				_lightning(to_local(victim.global_position + Vector3.UP*0.68))
				life = 0.32
			else:
				_star(0.34,0.5)
		"sunward_amulet":
			_star(0.46,0.69)
			_orbit(0.0,0.54,0.4,0.0)
		"veilstitch_amulet":
			for i in 2 + int(rank/2.0):
				_orbit(0.0,0.53,1.04,i*PI/4)
		"verdant_amulet":
			_petals(0.43,0.8)
		"nullstone_amulet":
			for i in count:
				var dir := Vector3.RIGHT.rotated(Vector3.FORWARD,i*TAU/count)
				var shard := _bar(self,dir*0.25,dir*0.54,0.07,pigment,true)
				create_tween().tween_property(shard,"position",dir*1.03,0.47).set_trans(Tween.TRANS_CUBIC)
			_orbit(0.0,0.38,PI/2,0.0)
		"gloves":
			for i in 1 + int(rank/2.0):
				_orbit(i*0.046,0.16+i*0.012,0.55,i*0.46)
		"ashen_oath_ring":
			_star(0.11,0.35)
		"brookglass_ring":
			_orbit(0.0,0.26,0.83,0.0)
			_orbit(0.0,0.21,-0.83,1.5)
		"embercoil_ring":
			for i in count:
				var v := Vector3.RIGHT.rotated(Vector3.UP,i*TAU/count)*0.17
				_bar(self,v,v*1.4+Vector3.UP*(0.16+i*0.025),0.032,pigment,true)
		"mossbound_ring":
			_petals(0.18,0.28)
		"starling_ring":
			_feathers(0.39)
		"ironroot_ring":
			_crown(-0.06,0.22,true)
		"gilded_moth_ring":
			_feathers(0.24)
			_orbit(0.0,0.2,PI/2,0.0)
		"hollow_moon_ring":
			var moon := _ring(self,0.0,0.28,pigment)
			moon.rotation.x = PI/2
			for i in count:
				var dir := Vector3.RIGHT.rotated(Vector3.FORWARD,i*PI/count)
				_bar(self,dir*0.26,dir*0.18,0.032,accent,true)
		"thornsignet_ring":
			_star(0.19,0.32)
			_orbit(0.0,0.2,0.3,0.0)
		"deepdelver_ring":
			for i in count:
				var dir := Vector3.RIGHT.rotated(Vector3.UP,i*TAU/count)
				_bar(self,dir*0.16,dir*0.24+Vector3.UP*0.21,0.055,accent,true)
	if rank >= 4:
		_motes(hue)
	var tween := create_tween().set_parallel()
	if follow:
		scale = Vector3.ONE*0.19
		tween.tween_property(self,"scale",Vector3.ONE*size_factor,life*0.45).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		tween.tween_property(self,"rotation:y",rotation.y+0.86,life)
	for mat in [pigment,accent]:
		tween.tween_property(mat,"albedo_color:a",0.0,life*0.62).set_delay(life*0.38)
	tween.chain().tween_callback(queue_free)

func _star(inner: float, outer: float) -> void:
	var disk := _ring(self,0.0,inner,pigment)
	disk.rotation.x = PI/2
	for i in count*2:
		var dir := Vector3.RIGHT.rotated(Vector3.FORWARD,i*PI/count)
		_bar(self,dir*inner,dir*outer*(1.0 if i%2 else 0.79),0.026,accent if i%2 else pigment,true)

func _petals(radius: float, rise: float) -> void:
	for i in count:
		var dir := Vector3.RIGHT.rotated(Vector3.UP,i*TAU/count)
		var leaf := _bar(self,dir*radius*0.4,dir*radius+Vector3.UP*radius,0.065,pigment if i%2 else accent,true)
		create_tween().tween_property(leaf,"position:y",rise,0.52).from(-rise)

func _feathers(span: float) -> void:
	for sign_x in [-1,1]:
		for i in 2+int(tier/2.0):
			var dir := Vector3(sign_x,0.92-i*0.4,0.0)
			var vane := _bar(self,dir*0.08,dir*span,0.04,accent if i%2 else pigment,true)
			create_tween().tween_property(vane,"position:z",0.24,0.4).from(-0.23)

func _lightning(end: Vector3) -> void:
	for strand in 1+int(tier/3.0):
		var last := Vector3.ZERO
		for i in range(1,count+1):
			var point := end*i/count
			if i < count:
				point += Vector3(sin(i*7.7+strand),cos(i*4.2+strand),0.0)*(0.12+strand*0.08)
			_bar(self,last,point,0.021 if strand == 0 else 0.012,accent if strand == 0 else pigment)
			last = point
	_motes(pigment.albedo_color).position = end

func _motes(hue: Color) -> CPUParticles3D:
	var sparks: CPUParticles3D = fx._sparks(self,hue,tier,true,0.1)
	sparks.amount = tier*2 + 3
	sparks.mesh = Gear.Aura._mote(hue,true,0.095 + tier*0.019,0.85)
	sparks.initial_velocity_min = 0.6
	sparks.initial_velocity_max = 1.65
	sparks.gravity = Vector3.DOWN*2.5
	return sparks
