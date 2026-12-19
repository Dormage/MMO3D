extends Node3D
## The same combat sample drives the blade tips, eclipse, field and skinned pose.
## No collision or damage lives on the summoned swords.
const TOTALITY := preload("res://shaders/seraph_totality.gdshader")
const BLADE := preload("res://shaders/seraph_blade.gdshader")
const GOLD := Color("ffbf52")
const NIGHT := Color("af5dff")
const CROWN := 12
const RING := .635 # Inside the flower beds in the Pines sanctuary.
var strike: Node3D
var rig: Skeleton3D
var halo: int
var hands: Array[int]
var field := ShaderMaterial.new()
var sun := MeshInstance3D.new()
var corona := ShaderMaterial.new()
var light := OmniLight3D.new()
var blades := MultiMesh.new()

func _ready() -> void:
	strike = get_parent()
	rig = strike.actor._model.find_children("*","Skeleton3D",true,false)[0]
	halo = rig.find_bone("Orrery")
	hands = [rig.find_bone("Palm.R"),rig.find_bone("Palm.L")]
	field.shader = TOTALITY
	field.set_shader_parameter("ring",RING)
	strike.seal.material_override = field
	corona.shader = TOTALITY
	corona.set_shader_parameter("sun",true)
	sun.mesh = QuadMesh.new()
	sun.material_override = corona
	sun.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(sun)
	light.light_color = Color("ffb763")
	add_child(light)
	blades.transform_format = MultiMesh.TRANSFORM_3D
	blades.use_custom_data = true
	blades.mesh = _sword()
	blades.instance_count = CROWN
	blades.visible_instance_count = 0
	var batch := MultiMeshInstance3D.new()
	batch.multimesh = blades
	batch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(batch)

# Each facet is a kite. UV.x selects its enamel, UV.y follows the cutting edge.
static func _kite(st:SurfaceTool,a:Vector2,b:Vector2,w:float,metal:float) -> void:
	var cross := (b-a).orthogonal().normalized()*w
	var mid := a.lerp(b,.63)
	for side in [-1,1]:
		var ridge := Vector3(mid.x,mid.y,side*w*.44)
		for edge in [-1,1]:
			var q:Vector2 = mid+cross*edge
			for point in [Vector3(a.x,a.y,0),Vector3(q.x,q.y,0),ridge,
					ridge,Vector3(q.x,q.y,0),Vector3(b.x,b.y,0)]:
				st.set_uv(Vector2(metal+.18*edge,point.y))
				st.add_vertex(point)

static func _sword() -> ArrayMesh:
	# Two surfaces for the whole crown, including the translucent descent trails.
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var mat := ShaderMaterial.new()
	mat.shader = BLADE
	st.set_material(mat)
	_kite(st,Vector2.ZERO,Vector2(0,2.38),.196,1.)
	_kite(st,Vector2(0,2.06),Vector2(0,3.31),.093,2.)
	for s in [-1,1]:
		_kite(st,Vector2(0,2.18),Vector2(s*.73,2.53),.12,2.)
		_kite(st,Vector2(s*.22,2.24),Vector2(s*.53,2.74),.079,1.)
		_kite(st,Vector2(s*.12,2.15),Vector2(s*.48,1.76),.081,2.)
	_kite(st,Vector2(0,1.83),Vector2(0,2.58),.258,3.)
	_kite(st,Vector2(0,3.),Vector2(0,3.47),.13,3.)
	var mesh := st.commit()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var veil := ShaderMaterial.new()
	veil.shader = preload("res://shaders/seraph_ray.gdshader")
	st.set_material(veil)
	for axis in [Vector3.RIGHT,Vector3.BACK]:
		for uv in [Vector2.ZERO,Vector2.RIGHT,Vector2.ONE,Vector2.ONE,Vector2.DOWN,Vector2.ZERO]:
			st.set_uv(uv)
			st.add_vertex(axis*(uv.x-.5)*1.6+Vector3.UP*uv.y*6.4)
	return st.commit(mesh)

func joint(index:int) -> Vector3:
	return to_local(rig.to_global(rig.get_bone_global_pose(index).origin))

func impact(big:bool) -> void:
	var point := strike.global_position if big else strike.to_global(Vector3(0,strike.height+.085,strike.length_m))
	var game := get_tree().current_scene
	if game and game.has_method("impact_tremor"):
		game.impact_tremor(point,1. if big else .4)

# The point of the sword is the origin. On the contact tick it reaches the
# ground regardless of blade length, angle, frame rate or when the cast arrived.
func blade_pose(i:int,big:bool,center:Vector3,radius:float,p:float,r:float) -> Transform3D:
	var fall := pow(smoothstep(.79 if big else .69,1.,p),2.)
	var raise := smoothstep(.04,.54,p)
	var angle := (i+.5)*TAU/CROWN + (1.-raise)*1.04
	var h := (1.-fall)*(1.2+raise*1.72+.38*cos(i*PI))-.43*smoothstep(0.,.16,r)
	var span := .92 if i%2 else 1.19
	var tilt := .39-.31*fall
	var distance := radius*lerpf(.41,RING,raise)
	if not big:
		# Two smaller blades peel away from the raised hand before converging.
		angle = -.71 if i==0 else (i-1)*PI+.67*(1.-raise)
		h = (1.-fall)*(1.47+raise*(1.71 if i==0 else .58))-.28*smoothstep(0.,.17,r)
		distance = 0. if i==0 else .78+.61*(1.-fall)
		tilt = -.21 if i==0 else .85-.48*fall
		span = 1.14 if i==0 else .71
	var dir:Vector3 = strike._rad(angle)
	var up := Vector3.UP.rotated(Vector3.UP.cross(dir),tilt)
	var side := dir.cross(Vector3.UP)
	var basis := Basis(side,up,side.cross(up))
	# Twist the flat of each sword towards the viewer as it falls.
	basis = basis.rotated(up,.37*fall).scaled(Vector3.ONE*span)
	# Retract into the seal from the tip rather than popping out of existence.
	basis = basis.scaled_local(Vector3.ONE*maxf(.001,raise*(1.-smoothstep(.42,.99,r))))
	return Transform3D(basis,center+dir*distance+Vector3.UP*h)

func sample(p:float,r:float,big:bool,ground:Vector3) -> void:
	var center := Vector3.UP*.13 if big else ground
	var radius:float = strike.nova_range if big else 1.28
	var eclipse:bool = strike.actor.eclipsed()
	var age:float = r*strike.recovery if strike.landed else -1.
	strike.seal.visible = true
	strike.seal.scale = Vector3.ONE*radius
	for mat in [field,corona]:
		mat.set_shader_parameter("charge",p)
		mat.set_shader_parameter("age",age)
		mat.set_shader_parameter("eclipse",eclipse)
		mat.set_shader_parameter("crown",big)
	var fall := pow(smoothstep(.79 if big else .69,1.,p),2.)
	# Keep the disk behind her crown so the top-down camera sees her hands.
	var focus := joint(halo)+Vector3(0,2.48,-.53) if big else center+Vector3.UP*4.3
	sun.visible = big and r<.31
	sun.position = focus.lerp(center+Vector3.UP*.61,fall)
	sun.scale = Vector3.ONE*maxf(.001,5.75*smoothstep(.04,.61,p)*(1.-fall*.59+r*3.))
	light.position = center+Vector3.UP*1.3 if strike.landed else sun.position
	light.light_color = Color("e889ff") if eclipse else GOLD
	light.omni_range = radius+1.
	light.light_energy = 4.1*exp(-7.*r) if strike.landed else p*1.3
	var fade := 1.-smoothstep(.23,1.,r)
	var count := CROWN if big else 3
	var fire := smoothstep(.71,.96,p)*(1.-smoothstep(.0,.56,r))
	for i in count:
		blades.set_instance_transform(i,blade_pose(i,big,center,radius,p,r))
		blades.set_instance_custom_data(i,Color(float(i%2),p*fade,fire,float(eclipse)))
	blades.visible_instance_count = count
	if not strike.landed:
		for side in range(0 if big else 1,2):
			var hand := joint(hands[side])
			for j in 22:
				var u := fposmod(j/22.+p*1.6,1.)
				var drift:Vector3 = strike._rad(u*8.+side*PI)*sin(u*PI)*.57
				var pos := hand.lerp(sun.position,u)+drift
				strike._line(pos,pos.lerp(sun.position,.094),.041*p,NIGHT if side==0 else GOLD)
	else:
		# Short streaks curve down under gravity after the initial shock.
		for i in (84 if big else 40):
			var dir:Vector3 = strike._rad(i*2.39996)
			var origin := center
			if big:
				origin += strike._rad((i%CROWN+.5)*TAU/CROWN)*radius*RING
			var speed := dir*(1.2+sin(i*3.43))+Vector3.UP*(3.+4.*absf(sin(i*1.71)))
			var spark := origin+speed*r-Vector3.UP*r*r*8.2
			var tail := (speed-Vector3.UP*16.4*r)*.09
			strike._line(spark,spark+tail,.048*fade,GOLD if i%2 else NIGHT)
