extends MeshInstance3D
## A single shared mesh per trophy. Model coordinates are relative to Spine2.
## Outline, ridge light, magic, hot core, scale, wing beat, frequency.
const STYLES := {
	"kharoz": ["57201c","ef9836","ffcb42","fff6bf",.73,.34,1.85],
	"vorrakh": ["161531","697ba0","ff4d21","ffdf81",.76,.24,1.75],
	"ossivar": ["261f35","cfac87","72ed46","edffc3",.80,.59,2.1],
	"prismarch": ["24104d","8051db","bb60ff","adffff",.81,.10,1.2],
	"vesperion": ["1f163f","efb85b","ff83f7","fff2ef",.82,.16,1.65],
	"rimefang": ["193663","71b2e8","61efff","f6ffff",.86,.75,2.32],
	"veyl": ["1a1328","716788","49ffbc","d5fffb",.87,.46,1.94],
	"azure_dragon": ["081746","235ddf","23bfff","e5ffff",.91,.89,2.65],
	"eclipse_seraph": ["251635","d57b36","ffb637","fffada",.92,.67,2.0],
	"orivane": ["210e46","9d49cf","fc73e9","7effff",.97,.94,4.35],
	"black_dragon": ["100920","543385","ad46ff","ffac43",1.08,1.0,2.45],
}
static var forms := {}
var _surface: SurfaceTool
var _flares: SurfaceTool
var _bloom: ShaderMaterial
var _dark: Color
var _rim: Color
var _arc: Color
var _hot: Color
var _side := 1.0
var _time := 0.0
var _age := 0.0
var _synced := false
var circle: ShaderMaterial
# All beat frequencies use hundredths. Bound GPU time without breaking the stroke.
const PERIOD := TAU * 100.0
var _glide := 0.0
var _rate: float
var _wearer: Node
var _boss: String

func build(boss: String, wearer: Node = null) -> void:
	_boss = boss
	_wearer = wearer
	name = "BossRelic"
	var style: Array = STYLES[boss]
	_dark = Color(style[0])
	_rim = Color(style[1])
	_arc = Color(style[2])
	_hot = Color(style[3])
	_rate = style[6]
	if not forms.has(boss):
		_surface = SurfaceTool.new()
		_surface.begin(Mesh.PRIMITIVE_TRIANGLES)
		_flares = SurfaceTool.new()
		_flares.begin(Mesh.PRIMITIVE_TRIANGLES)
		for hand in [-1.0, 1.0]:
			_side = hand
			match boss:
				"black_dragon", "azure_dragon", "rimefang", "ossivar": _dragon()
				"prismarch", "vesperion": _crown()
				"veyl": _shackles()
				"orivane": _elytra()
				_: _plumes()
		_arc = Color(style[2])
		_gem(Vector3(0,.06,-.12), .22, _hot)
		forms[boss] = _surface.commit()
		_flares.commit(forms[boss])
		_flares = null
		_surface = null
	mesh = forms[boss]
	scale = Vector3.ONE * float(style[4])
	position.z = -.21
	extra_cull_margin = 1.4
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var silk := ShaderMaterial.new()
	silk.shader = preload("res://shaders/boss_relic.gdshader")
	silk.set_shader_parameter("arc",Color(style[2]))
	silk.set_shader_parameter("storm",boss in ["black_dragon","azure_dragon"])
	set_surface_override_material(0,silk)
	_bloom = ShaderMaterial.new()
	_bloom.shader = preload("res://shaders/relic_bloom.gdshader")
	set_surface_override_material(1,_bloom)
	if not wearer:
		process_mode = Node.PROCESS_MODE_DISABLED
	if wearer:
		for material in [silk,_bloom]:
			material.set_shader_parameter("beat",style[5])
			material.set_shader_parameter("unfold",0.)
		_stars()

func _process(delta: float) -> void:
	_age += delta
	_time += delta
	# Match the movement timeline, including late arrivals. Keep flapping through
	# retransmission stalls and ease small corrections in without reversing.
	var net: Node = _wearer.get_meta("presentation_clock") if _wearer.has_meta("presentation_clock") else _wearer.network
	if is_instance_valid(net) and net.clock >= 0.:
		var target: float = net.clock * .01
		var drift := target - _time
		if not _synced or absf(drift) > .5:
			_time = target
			_synced = true
		else:
			_time += maxf(-.5*delta,drift*(1.-exp(-14.*delta)))
	var flying: bool = _wearer._walk_latch > 0.0
	_glide = lerpf(_glide,float(flying),1.0-exp(-6.0*delta))
	var seconds := fposmod(_time,PERIOD)
	if circle:
		circle.set_shader_parameter("flight_time",seconds)
	for material in [get_surface_override_material(0),_bloom]:
		material.set_shader_parameter("clock",seconds*_rate)
		material.set_shader_parameter("stride",_glide)
		material.set_shader_parameter("unfold",smoothstep(0.,.78,_age))

# Faceted tapered shafts, cut gemstones and thin luminous seams.
func _v(p: Vector3, color: Color, channel: Vector2) -> void:
	_surface.set_color(color)
	_surface.set_uv(channel)
	_surface.add_vertex(_position(p))

func _position(p: Vector3) -> Vector3:
	# Spread the upper joints away from the back so the membranes read from above.
	return Vector3(p.x*_side,p.y+absf(p.x)*.09,p.z-.55*p.y)

func _glint(center: Vector3,r: float,c: Color,star := false) -> void:
	for corner in [Vector2.ZERO,Vector2.RIGHT,Vector2.ONE,Vector2.ONE,Vector2.DOWN,Vector2.ZERO]:
		_flares.set_color(c)
		_flares.set_uv(corner)
		_flares.set_uv2(Vector2(r,float(star)))
		_flares.add_vertex(_position(center))

func _rod(a: Vector3,b: Vector3,r: float,t: float,dye: Color,lit := false) -> void:
	var axis := (b-a).normalized()
	var n := axis.cross(Vector3.BACK).normalized()
	if n.is_zero_approx():
		n = Vector3.RIGHT
	var channel := Vector2(float(lit),0)
	var u := n
	for i in 5:
		var v := n.rotated(axis,(i+1)*TAU/5.)
		var c: Color = dye.darkened([.32,0.,.28,.53,.14][i]) if not lit else dye
		_v(a+u*r,c,channel)
		_v(a+v*r,c,channel)
		_v(b+u*t,c,channel)
		if t > 0.:
			_v(b+u*t,c,channel)
			_v(a+v*r,c,channel)
			_v(b+v*t,c,channel)
		u = v

func _blade(a: Vector3,b: Vector3,width: float,c: Color,split := .36) -> void:
	var mid := a.lerp(b,split)
	_rod(a,mid,width*.22,width,_dark)
	_rod(mid,b,width,0.,c)
	for z in [-1,1]:
		var ridge: Vector3 = mid + Vector3.BACK*z*width*.89
		_rod(a,ridge,.003,width*.19,_arc,true)
		_rod(ridge,b,width*.19,0.,_hot,true)

func _gem(p: Vector3,r: float,c: Color) -> void:
	_glint(p,r*3.3,c,true)
	_blade(p-Vector3.UP*r*1.6,p+Vector3.UP*r*1.6,r,_rim,.5)
	for z in [-1,1]:
		var eye: Vector3 = p+Vector3.BACK*r*z*.86
		_rod(eye-Vector3.UP*r*.85,eye,.001,r*.47,c,true)
		_rod(eye,eye+Vector3.UP*r*.85,r*.47,0.,c,true)

func _arch(p: Vector3,a: Vector3,b: Vector3,dye: Color,curve: float) -> void:
	# Scalloped trailing edge and quilted ridges between the fingers.
	var prev := a
	for i in 10:
		var u := (i+1)*.1
		var wave := sin(PI*u)
		var q := a.lerp(b,u).lerp(p,wave*curve)
		q.z -= wave*.12
		var shade := dye.lerp(_rim,.32*wave*wave)
		_v(p,_dark,Vector2.DOWN)
		_v(prev,shade,Vector2.DOWN)
		_v(q,shade,Vector2.DOWN)
		if _boss != "orivane" and i%2 == 0:
			_glint(q,.29,_arc)
		_rod(prev,q,.017,.017,_arc,true)
		prev = q

func _dragon() -> void:
	var ice := _boss == "rimefang"
	var bone := _boss == "ossivar"
	var black := _boss == "black_dragon"
	var root := Vector3(.06,0,-.08)
	var elbow := Vector3(.71,.34,-.53)
	var crown := Vector3(1.38,1.28,-.85)
	var ends := [Vector3(2.62,.28,-1.31),Vector3(2.26,-.46,-1.49),
		Vector3(1.63,-.93,-1.61),Vector3(.88,-1.13,-1.39),Vector3(.24,-.67,-.64)]
	var frame := Color("352046") if black else _rim
	for joint in [[root,elbow],[elbow,crown]]:
		_rod(joint[0],joint[1],.145,.116,frame)
		_glint(joint[1],.65,_arc)
		_rod(joint[0]+Vector3.UP*.105,joint[1]+Vector3.UP*.10,.032,.022,_arc,true)
		for n in 4:
			var start: Vector3 = joint[0].lerp(joint[1],n*.24)
			_blade(start,start+Vector3(.08,.27+.055*n,-.16),.116,frame)
	_blade(crown,crown+Vector3(.19,.57,-.15),.14,_rim)
	_gem(crown,.158,_hot)
	for i in ends.size():
		var tip: Vector3 = ends[i]
		_glint(tip,.3,_arc,true)
		if black:
			_blade(crown.lerp(tip,.74),tip,.054,Color("f45f43"))
		var knuckle := crown.lerp(tip,.53) + Vector3(.19,.12,-.12)
		if not bone:
			var next: Vector3 = ends[i+1] if i<4 else elbow
			_arch(crown,tip,next,_dark.lerp(_arc,.27 if black else .53),.23)
		_rod(crown,knuckle,.094,.069,frame)
		_rod(knuckle,tip,.071,.01,frame)
		_blade(knuckle,tip+(tip-knuckle)*.19,.095 if not ice else .18,_rim,.16)
		_rod(crown,knuckle+Vector3.FORWARD*.05,.022,.012,_arc,true)
		if bone:
			_gem(knuckle,.088,_arc)
		if ice or black or i == 0:
			for n in 3:
				var p := crown.lerp(knuckle,.33+n*.25)
				var d := Vector3(.19,.27,-.15) if i == 0 else Vector3(.19,-.28,-.24)
				_blade(p,p+d*(1.45 if ice else .86),.077,frame)
	if black or not (ice or bone):
		for n in 3:
			var a := elbow.lerp(root,.22*n)
			_blade(a,a+Vector3(.32,-.86+.12*n,-.91),.13,_rim)
		_rod(elbow,ends[-1],.094,.008,_dark)

func _plumes() -> void:
	var sun := _boss == "eclipse_seraph"
	var iron := _boss == "vorrakh"
	var pivot := Vector3(.74,.58,-.63)
	_rod(Vector3.ZERO,pivot,.17,.12,_rim)
	for layer in 2:
		for i in 9:
			var u := i/8.
			var start := pivot.lerp(Vector3.ZERO,u*.83)
			start.z += layer*.15
			var tip := Vector3(2.42-1.82*u*u,1.88-3.1*u,-1.23-u*.21)
			if iron:
				tip.x += .26*(i%2)
				tip.y -= .43
			var end := start.lerp(tip,1.-layer*.45)
			if layer == 0:
				_glint(end,.28,_arc)
			var color := _rim if layer == 0 else _dark
			if sun and layer == 0:
				color = Color("fff2d6")
			_blade(start,end,.198-layer*.04,color,.42)
			var eye: Vector3 = start.lerp(end,.48)+Vector3.BACK*.13
			_gem(eye,.065,_hot if i%2 else _arc)
	_gem(pivot,.27,_arc)
	if sun:
		_ring(Vector3(0,1.05,-.97),.88,.028,_hot,true,0.,PI)
		_ring(Vector3(0,1.05,-.97),.79,.019,_arc,true,0.,PI)
		for i in 8:
			var d := Vector3(sin(PI*i/8.),cos(PI*i/8.),0)
			_blade(Vector3(0,1.05,-.97)+d*.86,Vector3(0,1.05,-.97)+d*(1.16+.2*(i%2)),.07,_rim)

func _ring(p: Vector3,r: float,width: float,c: Color,lit: bool,first: float,last: float,squash := 1.) -> void:
	var count := 26 if r>.5 else 10
	var a := p+Vector3(sin(first)*squash,cos(first),0)*r
	for i in count:
		var t := lerpf(first,last,(i+1.)/count)
		var b := p+Vector3(sin(t)*squash,cos(t),0)*r
		_rod(a,b,width,width,c,lit)
		a = b

func _crown() -> void:
	var center := Vector3(0,.35,-.84)
	var prism := _boss == "prismarch"
	_ring(center,1.38,.034,_rim,true,0.,2.65)
	_ring(center,1.27,.018,_hot,true,.18,2.52)
	var hues := [Color("46faff"),Color("fc4a85"),Color("ffba32"),Color("8eff80"),Color("805dff"),Color("fa63ff")]
	var count := 9 if prism else 3
	for i in count:
		var d := Vector3(sin(.43+1.85*i/(count-1)),cos(.43+1.85*i/(count-1)),-.25)
		var a := center+d*1.32
		if prism:
			_blade(a-d*.32,a+d*(1.16-.48*(i%2)),.24,_rim)
		else:
			_arc = hues[i if _side>0 else i+3]
			var cross := d.cross(Vector3.BACK).normalized()
			_rod(a-d*.6,a,.055,.06,_rim)
			_blade(a-cross*.34,a+cross*.34,.123,_rim,.5)
			_blade(a,a+d*1.4,.175,_arc,.22)
		_gem(a,.123,_arc)

func _shackles() -> void:
	_blade(Vector3.ZERO,Vector3(1.44,1.65,-1.07),.19,_rim)
	for j in 3:
		var prev := Vector3(1.18,.98,-.84).lerp(Vector3.ZERO,j*.32)
		for i in 9:
			var u := (i+1.)/9.
			var q := Vector3(1.18,.98,-.84).lerp(Vector3.ZERO,j*.32)
			q += Vector3(1.21*u,.52*sin(PI*u)-u*(.39+j*.52),-.55*u)
			_rod(prev,q,.029,.029,_arc,true)
			_ring(q,.139,.04,_rim,false,0.,TAU,.52 if i%2 else 1.)
			prev = q
		_blade(prev,prev+Vector3(-.15,-.83,-.2),.148,_rim)
		_gem(prev,.148,_hot)

func _elytra() -> void:
	for j in 3:
		var center := Vector3(.09,.04,-.11-j*.08)
		var d := Vector3(cos(.77-j*.69),sin(.77-j*.69),-.44)
		var across := d.cross(Vector3.BACK).normalized()
		var prev := center
		for i in 16:
			var u := (i+1.)/16.
			var q := center+d*(1.-cos(TAU*u))*(1.37-j*.23)+across*sin(TAU*u)*(.58-j*.075)
			q.z -= absf(sin(TAU*u))*.27
			_arch(center,prev,q,_rim.lerp(_hot,u),.025)
			_rod(prev,q,.034,.034,_hot,true)
			if i%2 == 0:
				_rod(center,q,.021,.015,_dark)
			prev = q
		_gem(center+d*(2.-j*.42),.2,_hot)

func _stars() -> void:
	# Two small trails of cinders. No scene lights or world-space collisions.
	for side in [-1,1]:
		var sparks := CPUParticles3D.new()
		sparks.amount = 18 if _boss == "black_dragon" else 10
		sparks.lifetime = 1.35
		sparks.position = Vector3(1.42*side,.59,-1.)
		sparks.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
		sparks.emission_box_extents = Vector3(.83,.74,.34)
		sparks.direction = Vector3(.36*side,-.85,-.35)
		sparks.gravity = Vector3.ZERO
		sparks.initial_velocity_min = .32
		sparks.initial_velocity_max = 1.24
		sparks.scale_amount_min = .35
		sparks.scale_amount_max = 1.2
		var gradient := Gradient.new()
		gradient.offsets = PackedFloat32Array([0,.18,.61,1])
		gradient.colors = PackedColorArray([Color.TRANSPARENT,_hot,_arc,Color.TRANSPARENT])
		sparks.color_ramp = gradient
		var spark := SphereMesh.new()
		spark.radius = .033
		spark.height = .121
		spark.radial_segments = 4
		spark.rings = 1
		var mat := StandardMaterial3D.new()
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.vertex_color_use_as_albedo = true
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
		spark.material = mat
		sparks.mesh = spark
		sparks.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(sparks)
