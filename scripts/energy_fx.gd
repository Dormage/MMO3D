extends "res://scripts/strike_fx.gd"
## A charged ball of energy with electricity around it that flies off with a comet
## tail and bursts, plus the streaks, currents and crystal shards that go with it.
## Used by Aurora Ray, Glass Stinger, Opal Cobra and Aetherling. Presentation only: the damage lands once,
## on the damage tick, which is when the shot arrives.
const ARCS := 18
var shot := .78  # Windup fraction at which the ball leaves, shared with the Charge clip.
var full := .46  # Radius of the charged ball in metres.
var bolt := 1.   # How far the ball stretches in flight.
var pale := Color("dffcff") # Colour of the hottest currents.
var hues := ["16c4f5","7a45f5","f04fbe"]
var tails := MultiMesh.new()
var arcs := MultiMesh.new()
var tail_count := 0
var arc_count := 0
var ball: MeshInstance3D
var halo: MeshInstance3D
var core := ShaderMaterial.new()
var shell := ShaderMaterial.new()
## Where each shot left him, kept so a turning body cannot drag it along.
var muzzles: Array[Vector3] = []
var begun := -1.

func prepare_energy(max_tails: int, shots := 1) -> void:
	muzzles.resize(shots)
	var comet := ShaderMaterial.new()
	comet.shader = preload("res://shaders/comet_tail.gdshader")
	_group(tails,_strip(20),comet,max_tails)
	var spark := ShaderMaterial.new()
	spark.shader = preload("res://shaders/spark_arc.gdshader")
	_group(arcs,_strip(16),spark,ARCS)
	ball = _sphere(core,0.)
	halo = _sphere(shell,1.)

func _gem(glow: Color, energy: float) -> StandardMaterial3D:
	var gem := StandardMaterial3D.new()
	gem.vertex_color_use_as_albedo = true
	gem.vertex_color_is_srgb = true
	gem.roughness = .12
	gem.metallic_specular = .9
	gem.rim_enabled = true
	gem.rim = .9
	gem.emission_enabled = true
	gem.emission = glow
	gem.emission_energy_multiplier = energy
	return gem

## Where the ball is held, and the points its currents jump to.
func _cradle() -> Vector3:
	return Vector3.ZERO

func _anchor(_i: int) -> Vector3:
	return Vector3.ZERO

func clear() -> void:
	super()
	tail_count = 0
	arc_count = 0
	light.light_energy = 0.
	if begun != strike.start:
		begun = strike.start
		muzzles.fill(Vector3.INF)

func show_energy() -> void:
	tails.visible_instance_count = tail_count
	arcs.visible_instance_count = arc_count
	show_batches()

func _place(along: float) -> void:
	strike.actor._model.position = Vector3(0,strike.actor.foot_offset,along)

## Called when the attack ends or is interrupted.
func rest() -> void:
	_place(0.)

func _strip(cuts: int) -> PlaneMesh:
	var strip := PlaneMesh.new()
	strip.size = Vector2.ONE
	strip.subdivide_width = cuts
	return strip

func _group(batch: MultiMesh, shape: Mesh, mat: Material, count: int) -> void:
	if shape is PrimitiveMesh:
		shape.material = mat
	else:
		shape.surface_set_material(0,mat)
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.use_colors = true
	batch.use_custom_data = true
	batch.mesh = shape
	batch.instance_count = count
	batch.visible_instance_count = 0
	batch.custom_aabb = AABB(Vector3(-5,-3,-5),Vector3(10,9,18))
	var node := MultiMeshInstance3D.new()
	node.multimesh = batch
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(node)

func _sphere(mat: ShaderMaterial, outer: float) -> MeshInstance3D:
	mat.shader = preload("res://shaders/energy_ball.gdshader")
	mat.set_shader_parameter("tone",Color(strike.move[1]))
	mat.set_shader_parameter("edge",Color(strike.move[2]))
	mat.set_shader_parameter("outer",outer)
	mat.set_shader_parameter("heart_hue",pale)
	mat.render_priority = 1 if outer == 0. else 2
	var node := MeshInstance3D.new()
	var shape := SphereMesh.new()
	shape.radius = 1.
	shape.height = 2.
	shape.radial_segments = 32
	shape.rings = 16
	node.mesh = shape
	node.material_override = mat
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(node)
	return node

static func _shard(st: SurfaceTool, tip: Vector3, tail: Vector3, width: float, at: float) -> void:
	var axis := (tip-tail).normalized()
	var side := axis.cross(Vector3.RIGHT if absf(axis.x) < .8 else Vector3.UP).normalized()
	var over := side.cross(axis)
	var waist := tail.lerp(tip,at)
	var centre := (tip+tail)*.5
	for i in 6:
		var a := waist+(side*cos(i*TAU/6.)+over*sin(i*TAU/6.))*width
		var b := waist+(side*cos((i+1)*TAU/6.)+over*sin((i+1)*TAU/6.))*width
		for end in [tip,tail]:
			var c := a
			var d := b
			var n: Vector3 = (end-c).cross(d-c).normalized()
			# Godot's front faces wind clockwise.
			if n.dot((c+d+end)/3.-centre) < 0.:
				n = -n
				c = b
				d = a
			for v in [c,d,end]:
				st.set_normal(n)
				st.add_vertex(v)

## Seconds since the damage tick, undoing the eased recovery.
func _since(r: float) -> float:
	return (1.-pow(1.-r,1./1.55))*strike.recovery if strike.landed else 0.

static func _chance(i: int, salt: float) -> float:
	return fposmod(sin(i*12.9898+salt*78.233)*4375.85,1.)

## Basis with +Y along `way`, rolled by `spin`.
static func _along(way: Vector3, spin := 0.) -> Basis:
	var y := way.normalized()
	var x := y.cross(Vector3.UP if absf(y.y) < .95 else Vector3.RIGHT).normalized()
	return Basis(x,y,x.cross(y)).rotated(y,spin)

func _tail(head: Vector3, back: Vector3, width: float, hue: Color, power: float, plume := 0.) -> void:
	if tail_count >= tails.instance_count or power < .01 or back.length_squared() < .0004:
		return
	tails.set_instance_transform(tail_count,Transform3D(_along(back)*Basis.from_scale(Vector3(1.,back.length(),1.)),head))
	tails.set_instance_color(tail_count,Color(hue.srgb_to_linear(),power))
	tails.set_instance_custom_data(tail_count,Color(width,plume,tail_count*.37,0.))
	tail_count += 1

## A jagged current from one point to another, bowed towards `bulge`.
func _arc(a: Vector3, b: Vector3, bulge: Vector3, width: float, hue: Color, power: float, seed: float) -> void:
	if arc_count >= ARCS or power < .02 or a.distance_squared_to(b) < .0004:
		return
	arcs.set_instance_transform(arc_count,Transform3D(Basis(b-a,bulge+Vector3.UP*.001,(b-a).cross(bulge+Vector3.UP*.013)),a))
	arcs.set_instance_color(arc_count,Color(hue.srgb_to_linear(),power))
	arcs.set_instance_custom_data(arc_count,Color(width,seed,a.distance_to(b)*.13,0.))
	arc_count += 1

func _muzzle(i: int, spot: Vector3, away: bool) -> Vector3:
	if not away:
		return spot
	if muzzles[i] == Vector3.INF:
		muzzles[i] = spot
	return muzzles[i]

func _charge(p: float, s: float, ground: Vector3) -> void:
	var cradle := _cradle()
	var time: float = p*strike.impact_seconds()+s
	var grow := smoothstep(.1,.74,p)
	var fly := clampf((p-shot)/(1.-shot),0.,1.)
	var start := _muzzle(0,cradle,fly > 0.)
	# Slow for a moment, then faster and faster.
	var u := .4*fly+.6*fly*fly
	var at := start.lerp(strike.dest,u)
	var size := full*(.12+.88*grow)*smoothstep(.1,.16,p)*(1.+.05*sin(time*31.)*(1.-fly))
	if strike.landed:
		_burst(s,ground)
	else:
		var way: Vector3 = (strike.dest-start).normalized()
		# Stretched along its flight.
		var frame := _along(way)
		var stretch := Vector3(1.-.14*fly*bolt,1.+.45*fly*bolt,1.-.14*fly*bolt)
		ball.transform = Transform3D(frame*Basis.from_scale(stretch*maxf(size,.001)),at)
		halo.transform = Transform3D(frame*Basis.from_scale(stretch*maxf(size*1.42,.001)),at)
		for mat in [core,shell]:
			mat.set_shader_parameter("clock",time)
			mat.set_shader_parameter("power",smoothstep(.1,.2,p))
		_glow(at,size*5.6,strike.primary,.4*smoothstep(.1,.4,p))
		if fly > 0.:
			_comet(at,way,start.distance_to(at),size,1.)
			_glow(start,1.6+4.*fly,strike.accent,.9*pow(1.-fly,3.))
			if settings.options.particles:
				# Sparks shed along the path stay behind and sink.
				for i in 40:
					var born := i/40.
					if born >= u: break
					var age := (u-born)
					var off := Vector3(_chance(i,1.)-.5,_chance(i,2.)-.5,0)*(.35+1.1*age)
					var mote := start.lerp(strike.dest,born)+off+Vector3.DOWN*.3*age*age
					strike._line(mote,mote-way*.16,.035*maxf(0.,1.-age*1.3),Color(Color(hues[i%3])*.62,1.))
		elif settings.options.particles:
			# Light streams in from all around while it grows.
			for i in 34:
				var f := fposmod(time*1.9+_chance(i,1.),1.)
				var out := Vector3(_chance(i,2.)-.5,_chance(i,3.)-.5,_chance(i,4.)-.5).normalized()
				var swirl := out.rotated(way,f*2.2)
				var mote := at+swirl*(size+1.35*pow(1.-f,1.5))
				strike._line(mote,mote+swirl*(.10+.16*f),.028*grow*sin(PI*f)*(1.-smoothstep(.70,shot,p)),Color(Color(hues[i%3])*.62,1.))
		_currents(at,size,time,p,fly)
	light.light_color = strike.accent
	light.position = strike.dest if strike.landed else at
	light.light_energy = 3.2*pow(maxf(0.,1.-s/.5),2.) if strike.landed else 1.6*grow+.4*sin(time*47.)*grow

## Electricity crawling over the ball, jumping to the anchors while it is held.
func _currents(at: Vector3, size: float, time: float, p: float, fly: float) -> void:
	var live := smoothstep(.16,.45,p)
	for i in 11:
		var beat := floorf(time*13.+i*.37)
		var a := Vector3(_chance(i,beat)-.5,_chance(i,beat+1.)-.5,_chance(i,beat+2.)-.5).normalized()
		var b := a.rotated(a.cross(Vector3(.3,.9,.2)).normalized(),1.+1.1*_chance(i,beat+3.))
		var wide := size*(1.06+.16*_chance(i,beat+4.))
		_arc(at+a*wide,at+b*wide,(a+b).normalized()*size*(.34+.5*_chance(i,beat+5.)),.030,
			pale if i%3 else strike.primary.lightened(.35),live*(.55+.45*_chance(i,beat+6.)),beat+i*7.)
	if fly > 0.:
		return
	for i in 4:
		var beat := floorf(time*10.+i*.5)
		if _chance(i,beat+8.) < .32: continue
		var anchor := _anchor(i)
		var way := (anchor-at).normalized()
		_arc(anchor,at+way*size*.95,Vector3(0,.2*(_chance(i,beat)-.3),.12),.03,strike.accent.lightened(.4),live,beat+i*3.)

## Three plumes streaming behind the ball: violet outside, cyan within, a pale core.
func _comet(at: Vector3, way: Vector3, flown: float, size: float, power: float) -> void:
	var length := minf(flown+size,5.)
	_tail(at+way*size*.6,-way*length,size*1.9,strike.primary,power,1.)
	_tail(at+way*size*.3,-way*length*.86,size*1.25,strike.accent,power,1.)
	_tail(at,-way*length*.7,size*.5,pale.lerp(strike.accent,.12),power,1.)

func _burst(s: float, ground: Vector3) -> void:
	var t := minf(1.,s/.7)
	var left := 1.-t
	var out := 1.-pow(left,3.)
	var hit: Vector3 = strike.dest
	# The tail catches up with the ball and burns out.
	if s < .3 and muzzles[0] != Vector3.INF:
		var path: Vector3 = hit-muzzles[0]
		_comet(hit,path.normalized(),path.length()*pow(1.-s/.3,1.5),full,1.-s/.3)
	# The ball swells and tears open.
	if s < .26:
		var f := s/.26
		ball.visible = true
		halo.visible = true
		ball.transform = Transform3D(Basis.from_scale(Vector3.ONE*full*(1.+1.1*sqrt(f))),hit)
		halo.transform = Transform3D(Basis.from_scale(Vector3.ONE*full*(1.5+2.*sqrt(f))),hit)
		for mat in [core,shell]:
			mat.set_shader_parameter("clock",3.+s*2.)
			mat.set_shader_parameter("power",pow(1.-f,1.4))
	_glow(hit,3.+1.4*t,strike.accent,.7*pow(left,5.))
	_glow(hit,4.4+1.4*t,strike.primary,.5*pow(left,3.))
	for i in 14:
		var beat := floorf(s*15.+i*.29)
		var fade := pow(maxf(0.,1.-s/.62),1.2)*(.5+.5*_chance(i,beat))
		var way: Vector3 = strike._rad(i*2.39996+beat*.7)
		if i < 7:
			# Currents earth themselves around the victim.
			_arc(hit+way*.25,Vector3(0,ground.y,hit.z)+way*(.7+1.1*out),(way*.5+Vector3.UP*.35),.04,pale if i%2 else strike.accent,fade,beat+i)
		else:
			var up := Vector3.UP*(.6*sin(i*2.1))
			_arc(hit+(way+up)*.2,hit+(way+up).normalized()*(.55+.9*out),way.cross(Vector3.UP)*.25,.034,strike.primary.lightened(.4),fade,beat+i*5.)
	for i in 30:
		var a := i*TAU/30.
		var wide := .35+1.9*out
		strike._line(ground+strike._rad(a)*wide,ground+strike._rad(a+TAU/36.)*wide,.055*left*left,Color(strike.accent*.62,1.))
	if settings.options.particles:
		for i in 32:
			var way: Vector3 = (strike._rad(i*2.39996)+Vector3.UP*(1.5*_chance(i,2.)-.35)).normalized()
			var spark: Vector3 = hit+way*(.3+(1.+1.1*_chance(i,3.))*out)+Vector3.DOWN*.9*t*t
			strike._line(spark-way*.26*left,spark,.04*left,Color(Color(hues[i%3])*.62,1.))
		for i in 12:
			var way: Vector3 = strike._rad(i*2.39996)
			_puff(Vector3(0,ground.y+.12+.25*out,hit.z)+way*(.3+1.2*out),.24+.5*out,.4*left*left,Color("8f8fd6"))
