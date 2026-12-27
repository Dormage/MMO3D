extends Node3D
## World-locked debris. A single batch survives the end of the cast.
const Crystal := preload("res://scripts/prismarch_crystals.gd")
const STEPS := 46
const ARMS := 3
const FRAGMENTS := 49
var stones := MultiMesh.new()
var bolts := preload("res://scripts/azure_arcs.gd").new()
var quartz := ShaderMaterial.new()
var age := 0.
var reach := 0.
var origins := PackedVector3Array()
var used := 0
var sites := PackedVector3Array()
var surveyed := 0

func _ready() -> void:
	top_level = true
	set_physics_process(false)
	set_process(false)
	hide()
	quartz.shader = preload("res://shaders/prismarch_spire.gdshader")
	quartz.set_shader_parameter("luminous",true)
	stones.transform_format = MultiMesh.TRANSFORM_3D
	stones.use_colors = true
	stones.mesh = Crystal.mesh(quartz)
	stones.instance_count = STEPS*ARMS
	var batch := MultiMeshInstance3D.new()
	batch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	batch.multimesh = stones
	add_child(batch)
	bolts.setup(STEPS*ARMS)
	bolts.electricity.set_shader_parameter("violet",true)
	add_child(bolts)

func fire(frame: Transform3D, radius: float, mantle: Transform3D) -> void:
	global_transform = frame
	age = 0.
	reach = radius
	origins.clear()
	for i in Crystal.COUNT:
		origins.append(mantle*Crystal.fan(i,1.)*Vector3.UP)
	sites.clear()
	surveyed = 0
	if reach>0.:
		for j in STEPS:
			for arm in ARMS:
				var f := float(j+1)/STEPS
				var angle := TAU*arm/ARMS+5.24*f
				sites.append(Vector3(cos(angle),0,sin(angle))*(reach*.95*f))
	else:
		for i in FRAGMENTS:
			var angle := i*2.4
			sites.append(Vector3(cos(angle),0,sin(angle))*(1.9+3.1*fposmod(i*.618,1.)))
	set_physics_process(true)
	set_process(true)
	show()
	_process(0.)

# Probe only once per landing, from the inside out, ahead of the wave.
# Stagger the work so crossing a slope doesn't cost a burst of raycasts.
func _physics_process(_delta:float) -> void:
	var space := get_world_3d().direct_space_state
	var query := PhysicsRayQueryParameters3D.new()
	query.collision_mask = 1 # RegionMap ground, excluding actors and obstacles
	for i in range(surveyed,mini(surveyed+12,sites.size())):
		var point := to_global(sites[i])
		query.from = point+Vector3.UP*3.
		query.to = point-Vector3.UP*3.
		var hit := space.intersect_ray(query)
		if hit:
			sites[i] = to_local(hit.position)
		surveyed += 1
	if surveyed==sites.size():
		set_physics_process(false)

func _process(delta: float) -> void:
	age += delta
	if age >= (2.24 if reach>0. else 1.26):
		hide()
		set_physics_process(false)
		set_process(false)
		return
	used = 0
	quartz.set_shader_parameter("flash",.54*exp(-age*5.))
	bolts.begin(floorf(age*16.))
	if reach>0.:
		for arm in ARMS:
			_spiral(arm)
	else:
		_shower()
	bolts.finish()
	stones.visible_instance_count = used

func _place(basis: Basis, pos: Vector3, tint: Color) -> void:
	stones.set_instance_transform(used,Transform3D(basis,pos))
	stones.set_instance_color(used,tint)
	used += 1

func _spiral(arm:int) -> void:
	var previous := Vector3.UP*.15
	for j in STEPS:
		var f := float(j+1)/STEPS
		var t := age-.31*f
		if t<=0.:
			break
		var base := sites[j*ARMS+arm]+Vector3.UP*.055
		var turn := Basis(Vector3.UP,atan2(base.x,base.z))
		var scale := smoothstep(0.,.069,t)*(1.-smoothstep(1.14,1.92,t))
		if scale<.001:
			previous = base
			continue
		var height := (.39+.52*f+.29*sin(j*4.2))*(1.+.47*exp(-8.*t))*scale
		var width := (.42+.58*f)*scale
		var basis := turn*Basis(Vector3.RIGHT,.32-.17*f)*Basis(Vector3.UP,j*2.4)
		var tip := base+basis.y*height
		var tint := Crystal.BLUE if j%3 else Crystal.ICE
		_place(basis.scaled_local(Vector3(width,height,width)),base,tint.lerp(Color("8535ff"),smoothstep(.57,1.44,t)*.68))
		var current := scale*(.47+.94*pow(.5+.5*cos(t*13.-j*.63+arm),4.))
		bolts.arc(previous,tip,.15,j+arm*STEPS,current)
		previous = tip

func _shower() -> void:
	for i in FRAGMENTS:
		var origin := origins[i%Crystal.COUNT]
		var angle := i*2.4
		var dir := Vector3(cos(angle),0,sin(angle))
		var target := sites[i]+Vector3.UP*.08
		var flight := .48+.34*fposmod(i*.413,1.)
		var t := minf(1.,age/flight)
		var landed := maxf(0.,age-flight)
		var scale := 1.-smoothstep(.16,.43,landed)
		if scale<.001:
			continue
		var pos := origin.lerp(target,t)+Vector3.UP*(4.*t*(1.-t)*(1.32+.19*(i%6)))
		var bounce := sin(PI*minf(1.,landed/.19))
		pos += .21*bounce*Vector3.UP
		var basis := Basis(Vector3.UP,PI/2.-angle)*Basis(Vector3.RIGHT,TAU*t*(i%2+1)+.61+.28*bounce)
		_place(basis.scaled_local(Vector3(.31,.31+.06*(i%4),.31)*scale),pos,Crystal.ICE if i%3==0 else Crystal.BLUE)
		if landed>0.:
			bolts.arc(pos,pos+dir*.59+Vector3.UP*.12,.123,i,exp(-14.*landed))
