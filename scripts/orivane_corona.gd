extends Node3D
## Presentation only. All positions are functions of the sampled strike clock.
const GOLD := Color(2.4,.74,.08)
const CYAN := Color(.16,1.8,1.5)
const WHITE := Color(2.6,2.,.85)
const SPECTRUM := [Color("31f9ed"),Color("ffb22f"),Color("ad63ff"),Color("ff487b")]
const SPOKES := 36
const MAX_HITS := 12
const SALVO := 4
var strike
@onready var settings := get_node("/root/Controls")
var light := OmniLight3D.new()
var rig: Skeleton3D
var sun: int
var wing_tips: Array[int]
var jaws: Array[int]
var field := ShaderMaterial.new()
var glass := ShaderMaterial.new()
var gems := MultiMesh.new()
var flares := MultiMesh.new()
var gem_count := 0
var flare_count := 0
var hits := PackedVector3Array()

func _ready() -> void:
	strike = get_parent()
	rig = strike.actor._model.find_children("*","Skeleton3D",true,false)[0]
	sun = rig.find_bone("Sun")
	wing_tips = [rig.find_bone("Tassel-1"),rig.find_bone("Tassel1")]
	jaws = [rig.find_bone("Sickle-1"),rig.find_bone("Sickle1")]
	light.light_energy = 0.
	light.omni_range = 10.
	add_child(light)
	field.shader = preload("res://shaders/orivane_corona.gdshader")
	glass.shader = preload("res://shaders/orivane_glass.gdshader")
	_batch(gems,_lance(),SPOKES*2 + MAX_HITS*SALVO)
	var glow := QuadMesh.new()
	glow.size = Vector2.ONE
	var star := ShaderMaterial.new()
	star.shader = preload("res://shaders/prismarch_glare.gdshader")
	glow.material = star
	_batch(flares,glow,3 + SPOKES + MAX_HITS)

func _batch(batch: MultiMesh, mesh: Mesh, count: int) -> void:
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.mesh = mesh
	batch.use_colors = true
	batch.instance_count = count
	batch.visible_instance_count = 0
	var node := MultiMeshInstance3D.new()
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.multimesh = batch
	node.extra_cull_margin = 2.
	node.add_to_group("particle_emitters")
	add_child(node)

func _lance() -> Mesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_material(glass)
	for i in 5:
		var a: Vector3 = strike._rad(i*TAU/5.)*.17 - Vector3.UP*.15
		var b: Vector3 = strike._rad((i+1)*TAU/5.)*.17 - Vector3.UP*.15
		for tip in [1.,0.]:
			st.set_uv(Vector2(.5,tip))
			st.add_vertex(Vector3.UP*(tip-.5))
			st.set_uv(Vector2(0,.35))
			st.add_vertex(a if tip>0. else b)
			st.set_uv(Vector2(1,.35))
			st.add_vertex(b if tip>0. else a)
	st.generate_normals()
	return st.commit()

func _joint(bone: int) -> Vector3:
	return to_local(rig.to_global(rig.get_bone_global_pose(bone).origin))

func _gem(point: Vector3, axis: Vector3, size: float, hue: Color) -> void:
	if size < .005:
		return
	var basis := Basis(Quaternion(Vector3.UP,axis.normalized())).scaled(Vector3.ONE*size)
	gems.set_instance_transform(gem_count,Transform3D(basis,point))
	gems.set_instance_color(gem_count,hue)
	gem_count += 1

func _glow(point: Vector3, size: float, hue: Color, power: float) -> void:
	if power < .005:
		return
	flares.set_instance_transform(flare_count,Transform3D(Basis.IDENTITY.scaled(Vector3.ONE*size),point))
	flares.set_instance_color(flare_count,Color(hue,power))
	flare_count += 1

func impact(nova: bool) -> void:
	hits.clear()
	if nova:
		var game := get_tree().current_scene
		if game and game.has_method("impact_tremor"):
			game.impact_tremor(global_position,1.08)

# Snapshot actual damage positions in strike space. A dodging player is never
# pursued and a departing peer cannot leave a dangling reference.
func hit_at(point: Vector3) -> void:
	if strike.landed and strike.role=="nova" and hits.size()<MAX_HITS:
		hits.append(to_local(point+Vector3.UP*.94))

func sample(p: float,r: float,nova: bool,_ground: Vector3) -> void:
	gem_count = 0
	flare_count = 0
	strike.seal.material_override = field if nova else strike.ink
	light.light_color = Color("ffae48") if not strike.landed else Color("75eaff")
	if nova:
		field.set_shader_parameter("charge",p)
		field.set_shader_parameter("release_phase",r)
		light.position = _joint(sun)+Vector3.UP*.6
		light.light_energy = 4.5*pow(1.-r,3.) if strike.landed else 1.75*p*p
		if settings.options.particles:
			_corona(p,r)
	else:
		light.position = strike.dest+Vector3.UP
		light.light_energy = 1.8*(1.-r)*(1.-r) if strike.landed else .72*p*p
		if settings.options.particles:
			# The sickle tips travel with the mask, even during the asymmetric hook.
			for i in 2:
				var joint := rig.get_bone_global_pose(jaws[i])
				var tip := joint * Vector3(.43 if i==0 else -.43,.34,1.68)
				_glow(to_local(rig.to_global(tip)),2.35,strike.primary,p*p*(1.-r))
		if strike.role == "reap":
			_reap(p,r)
		else:
			_shear(p,r)
	gems.visible_instance_count = gem_count
	flares.visible_instance_count = flare_count

func _corona(p: float,r: float) -> void:
	var fade := 1.-smoothstep(.55,1.,r)
	var power := smoothstep(.08,.75,p)*fade
	glass.set_shader_parameter("phase",p+r)
	_glow(light.position,4.+2.*r,GOLD,.63*power)
	for tip in wing_tips:
		_glow(_joint(tip),2.6,CYAN,power)
	var radius: float = strike.nova_range
	# Stagger two flights of suspended glass, then plunge them through the
	# shock front. One short trail per lance keeps the common line batch bounded.
	var count := 18 if settings.quality==1 else SPOKES
	for i in count:
		var hue: Color = SPECTRUM[i%4]
		var seed := fposmod(i*.618034,1.)
		var rise := smoothstep(.03+.32*seed,.68+.14*seed,p)
		var landing := .36+.215*seed
		var u := clampf((r-.075*seed)/(landing-.075*seed),0.,1.)
		var angle := TAU*i/count - 1.95*(1.-p*p) + .36*sin(PI*u)
		var radial: Vector3 = strike._rad(angle)
		var side := radial.cross(Vector3.UP)
		var crown := radial*(3.05+1.34*seed) + Vector3.UP*(3.52+1.26*sin(angle*3.+4.*p))
		var pos := light.position.lerp(crown,rise)
		var end := radial*radius*(.68+.29*seed)+Vector3.UP*.13
		var axis := (end-pos).normalized()
		pos = pos.lerp(end,u*u)+Vector3.UP*.72*sin(PI*u)
		var size := (.77+.68*seed)*rise*fade
		var direction := Vector3.UP.lerp(axis,smoothstep(.69,.98,p))
		_gem(pos,direction,size,hue)
		strike._line(pos,pos-direction*(.48+u*1.53)*size,.045*size,hue*1.6)
		_glow(pos,1.6+.54*u,hue,.34*rise*fade)
		if r>=landing:
			var bounce := (r-landing)/(1.-landing)
			var kick := side*(seed-.5)*2.1 + radial*.88
			_gem(end+kick*bounce+Vector3.UP*4.*bounce*(1.-bounce),kick,.45*fade,hue)
	if strike.landed:
		for i in hits.size():
			_volley(hits[i],i,r)

func _volley(target: Vector3,index: int,r: float) -> void:
	var bearing := Vector3(target.x,0,target.z).normalized()
	var tangent := bearing.cross(Vector3.UP)
	var flash := smoothstep(.22,.31,r)*(1.-smoothstep(.35,.68,r))
	_glow(target,3.2,CYAN,flash)
	for j in SALVO:
		var hue: Color = SPECTRUM[(j+index)%4]
		var u := clampf((r-.033*j)/.27,0.,1.)
		var side := tangent*(j-1.5)
		var launch := Vector3.UP*(3.5+.34*j)+bearing*1.13+side*.84
		var bend := side*.67+Vector3.UP*.63
		var axis := (target-launch+PI*cos(u*u*PI)*bend).normalized()
		var pos := launch.lerp(target,u*u)+bend*sin(u*u*PI)
		var size := smoothstep(.0,.05,r)*(1.-smoothstep(.82,1.,u))
		_gem(pos,axis,1.12*size,hue)
		strike._line(pos,pos-axis*size*(.32+u*1.61),.077*size,hue*2.2)
		if u>=1.:
			var scatter := (r-.27-.033*j)/.51
			var axis_out := side+bearing*.76+Vector3.UP*(1.9-4.*scatter)
			_gem(target+axis_out*scatter,axis_out,.47*flash,hue)


func _shear(p: float,r: float) -> void:
	var close := smoothstep(.72,1.,p)
	var fade := 1.-r
	for s in [-1.,1.]:
		# Twin arcs sweep in from the tips of the mandibles.
		var last := Vector3.ZERO
		for i in 21:
			var t := i/20.
			var angle := (1.-close)*1.12+t*1.4-.27-r*.63
			var point := Vector3(s*sin(angle)*2.1,1.18+.65*(1.-t)+.24*sin(t*PI),cos(angle)*2.)
			point.z += (float(strike.dest.z)-2.)*close
			if i:
				strike._line(last,point,.073*sin(PI*t)*p*fade,WHITE if i<6 else CYAN)
			last = point
	if strike.landed:
		strike._burst(r)

func _reap(p: float,r: float) -> void:
	var turn := smoothstep(.57,1.,p)
	var reach: float = minf(strike.length_m,3.55)
	for band in 3:
		var last := Vector3.ZERO
		for i in 28:
			var t := i/27.
			var angle := 1.65-1.95*turn+t*1.22-r*.72
			var point := Vector3(sin(angle)*2.,.37+turn*1.6-t+band*.21,reach-1.6+cos(angle)*1.6)
			if i:
				var tint := Color(1.48,.29,2.1).lerp(WHITE,1.-t)
				strike._line(last,point,.086*sin(PI*t)*p*(1.-r),tint)
			last = point
	if strike.landed:
		strike._burst(r)
