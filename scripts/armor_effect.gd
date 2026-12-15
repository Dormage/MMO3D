extends Node3D
## Short-lived geometry, separate from the status-driven ward and weapon layers.
var action: String
var tier: int
var pigment: StandardMaterial3D
var accent: StandardMaterial3D
var fx: Node3D
var size_factor: float
var count: int

func play(id: String, rank: int, color: Color, source: Node3D, origin: Vector3) -> void:
	fx = source
	action = id
	tier = rank
	count = 3 + tier
	size_factor = 0.78 + tier*0.075
	pigment = _ink(color)
	accent = _ink(color.lerp(Color.WHITE,0.64))
	global_transform = fx.player._pivot.global_transform.orthonormalized()
	global_position = fx.player.global_position
	var life := 0.87
	match id:
		"chood_focus":
			_crown(2.07,0.47,false)
			_orbit(1.48,0.65,0.68,1.1)
		"lhelmet_hunters_speed":
			_wings(1.84,0.36)
		"coif_cleanse":
			_rise(0.13,2.4)
			fx._healing(global_position,tier)
		"phelmet_iron_will":
			_crown(1.97,0.58,true)
			_ring(self,1.72,0.64,accent)
		"robe_time_skip":
			life = 1.16
			_clock()
		"tunic_vanish":
			_rise(2.0,0.05)
			for i in count:
				var smoke := fx._flare(self,Color("7134bd"),0.84) as Node3D
				smoke.position = Vector3.RIGHT.rotated(Vector3.UP,i*2.4)*0.63 + Vector3.UP*(0.2+i*0.18)
				create_tween().tween_property(smoke,"scale",Vector3.ONE*0.01,0.55+i*0.026)
		"mail_hauberk_revenge":
			_wings(1.26,0.64)
			fx._flash(self,Vector3.UP*1.25,color,tier,"slash",0.48)
		"plate_chestplate_guardian":
			for i in 2+int(tier/2.0):
				_orbit(1.03,1.04,0.94,i*PI/(2+int(tier/2.0)))
		"pants_haste":
			life = 1.25
			_bloom()
			fx._healing(global_position,tier)
		"life_charge":
			for i in 2+int(tier/3.0):
				_orbit(0.77+i*0.32,0.86,0.49,i*1.9)
		"leggings_kick":
			fx._healing(global_position,tier)
			_rise(0.18,1.34)
		"pleggings_brace":
			_ramparts()
		"shoes_blink":
			_gate(Vector3.ZERO,false)
			if origin.distance_to(global_position)>0.2:
				_gate(to_local(origin),true)
		"lboots_dash":
			_chevrons(origin)
		"mboots_run_away":
			_wings(0.24,0.26)
			_orbit(0.29,0.68,0.24,0.65)
		"pboots_charge":
			_ramparts()
			for i in 1+int(tier/2.0):
				var wave := _ring(self,0.09,0.22,accent)
				create_tween().tween_property(wave,"scale",Vector3.ONE*(1.9-i*0.32),0.49).set_delay(0.16+i*0.054)
	scale = Vector3.ONE*0.92
	var tween := create_tween().set_parallel()
	tween.tween_property(self,"scale",Vector3.ONE,0.22)
	for mat in [pigment,accent]:
		tween.tween_property(mat,"albedo_color:a",0.0,life*0.43).set_delay(life*0.57)
	tween.chain().tween_callback(queue_free)

func _ink(color: Color) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.albedo_color = color
	mat.emission_enabled = true
	mat.emission = color
	mat.emission_energy_multiplier = 0.42
	return mat

func _ring(parent: Node3D, height: float, radius: float, mat: Material) -> Node3D:
	var torus := TorusMesh.new()
	torus.inner_radius = 0.964
	torus.outer_radius = 1.0
	torus.rings = 48
	torus.ring_segments = 6
	torus.material = mat
	var ring: Node3D = fx._mesh(parent,torus)
	ring.position.y = height
	ring.scale = Vector3.ONE*radius
	return ring

func _bar(parent: Node3D, a: Vector3, b: Vector3, width: float, mat: Material, taper := false) -> Node3D:
	var bar := CylinderMesh.new()
	bar.height = a.distance_to(b)
	bar.radial_segments = 5
	bar.bottom_radius = width
	bar.top_radius = 0.001 if taper else width
	bar.material = mat
	var part: Node3D = fx._mesh(parent,bar)
	part.position = a.lerp(b,0.5)
	part.quaternion = Quaternion(Vector3.UP,a.direction_to(b))
	return part

func _orbit(y: float, radius: float, tilt: float, phase: float) -> void:
	var pivot := Node3D.new()
	add_child(pivot)
	pivot.position.y = y
	pivot.rotation.y = phase
	var ring := _ring(pivot,0,radius*size_factor,pigment)
	ring.rotation.x = tilt
	for i in count:
		var dir := Vector3.RIGHT.rotated(Vector3.UP,TAU*i/count)
		_bar(ring,dir*0.92,dir*1.13,0.043,accent,true)
	create_tween().tween_property(pivot,"rotation:y",phase+PI*1.3,0.9)

func _crown(y: float, radius: float, spikes: bool) -> void:
	var ring := _ring(self,y,radius*size_factor,pigment)
	for i in count:
		var v := Vector3.RIGHT.rotated(Vector3.UP,i*TAU/count)
		var tip := v*1.18+Vector3.UP*0.53 if spikes else v*1.55
		_bar(ring,v,tip,0.12,accent,true)
	create_tween().tween_property(ring,"rotation:y",PI if spikes else -TAU,0.9)

func _wings(y: float, span: float) -> void:
	for sign_x in [-1,1]:
		var wing := Node3D.new()
		add_child(wing)
		wing.position = Vector3(sign_x*0.23,y,-0.19)
		for i in 2+ceili(tier/2.0):
			var base := Vector3(0,-0.09*i,0)
			var tip := Vector3(sign_x*span*(2.0-i*0.23),span*(1.31-i*0.23),-0.31)
			_bar(wing,base,base+tip,0.085,accent if i==0 else pigment,true)
		wing.scale = Vector3.ONE*0.1
		create_tween().tween_property(wing,"scale",Vector3.ONE*size_factor,0.33).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)

func _rise(a: float,b: float) -> void:
	for i in 1+ceili(tier/2.0):
		var ring := _ring(self,a,0.58+0.07*i,pigment if i%2 else accent)
		create_tween().tween_property(ring,"position:y",b,0.53).set_delay(i*0.082)

func _clock() -> void:
	var dial := _ring(self,0.13,1.48*size_factor,pigment)
	for i in 12:
		var v := Vector3.RIGHT.rotated(Vector3.UP,i*PI/6)
		_bar(dial,v*0.81,v,0.025,accent)
	for i in 2:
		var hand := Node3D.new()
		dial.add_child(hand)
		_bar(hand,Vector3.ZERO,Vector3.RIGHT*(0.73-i*0.25),0.045,accent,true)
		create_tween().tween_property(hand,"rotation:y",TAU*(2-i),1.08)
	if tier>=3:
		_orbit(1.07,0.92,0.88,0.0)

func _bloom() -> void:
	var flower := _ring(self,0.08,0.97*size_factor,pigment)
	for i in count+2:
		var v := Vector3.RIGHT.rotated(Vector3.UP,i*TAU/(count+2))
		var petal := _ring(flower,0.0,1.0,accent)
		petal.position = v*0.72+Vector3.UP*0.18
		petal.rotation.y = i*TAU/(count+2)
		petal.rotation.z = 0.35
		petal.scale = Vector3(0.57,1.0,0.23)
	create_tween().tween_property(flower,"rotation:y",PI*0.5,1.2)

func _ramparts() -> void:
	for i in count+2:
		var dir := Vector3.RIGHT.rotated(Vector3.UP,i*TAU/(count+2))
		var base := dir*0.93
		var post := _bar(self,base,base+Vector3.UP*0.73*size_factor,0.104,pigment,true)
		post.position.y -= 0.82
		create_tween().tween_property(post,"position:y",post.position.y+0.82,0.23).set_delay(0.12)
	_ring(self,0.08,0.95,accent)

func _gate(offset: Vector3, closing: bool) -> void:
	var disk := _ring(self,1.02,0.82,pigment)
	disk.position += offset
	disk.rotation.x = PI/2
	_ring(disk,0,0.83,accent)
	for i in count:
		var dir := Vector3.RIGHT.rotated(Vector3.UP,i*TAU/count)
		_bar(disk,dir,dir*1.36,0.07,accent,true)
	var end := Vector3.ONE*size_factor
	if closing:
		end = Vector3.ONE*0.01
	else:
		disk.scale = Vector3.ONE*0.01
	create_tween().tween_property(disk,"scale",end,0.48)

func _chevrons(origin: Vector3) -> void:
	var from := to_local(origin)
	for i in count:
		var peak := from.lerp(Vector3.ZERO,(i+1.0)/count)+Vector3.UP*0.12
		for side in [-1,1]:
			_bar(self,peak+Vector3(0.39*side,0,-0.32),peak,0.055,pigment,true)

