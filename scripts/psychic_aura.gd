extends Node3D
## Aetherling's purple aura. It clings to whoever he hit, follows them and burns out,
## or drains into the ground after his skill. He wears one himself while he charges.
## Runs on its own clock, because it lasts longer than the attack. Purely visual.
const SPARKS := 26
var wearer: Node3D
var flames := MeshInstance3D.new()
var ink := ShaderMaterial.new()
var embers := MultiMesh.new()
var hues: Array[Color] = []
var clock := 0.
var life := 1.2
var drain := 0.  # Seconds after which it runs into the ground. 0: it just burns out.
var reach := 1.

func setup(tone: Color, edge: Color) -> void:
	top_level = true
	hues = [tone,edge]
	ink.shader = preload("res://shaders/psychic_aura.gdshader")
	ink.set_shader_parameter("tone",tone)
	ink.set_shader_parameter("edge",edge)
	flames.mesh = _shroud()
	flames.material_override = ink
	flames.custom_aabb = AABB(Vector3(-2,-.5,-2),Vector3(4,4,4))
	flames.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(flames)
	var quad := QuadMesh.new()
	quad.material = ShaderMaterial.new()
	quad.material.shader = preload("res://shaders/prismarch_glare.gdshader")
	embers.transform_format = MultiMesh.TRANSFORM_3D
	embers.use_colors = true
	embers.mesh = quad
	embers.instance_count = SPARKS
	embers.custom_aabb = AABB(Vector3(-2,-.5,-2),Vector3(4,4,4))
	var node := MultiMeshInstance3D.new()
	node.multimesh = embers
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(node)
	hide()
	set_process(false)

## A closed shape a little wider than a body, two metres tall and pointed on top.
static func _shroud() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for j in 17:
		var v := j/16.
		var wide := .66*pow(sin(PI*(.18+.80*v)),.75)
		for i in 33:
			var a := i*TAU/32.
			st.set_uv(Vector2(i/32.,v))
			st.set_normal(Vector3(cos(a),.2,sin(a)).normalized())
			st.add_vertex(Vector3(cos(a)*wide,v*2.25,sin(a)*wide))
	for j in 16:
		for i in 32:
			var a := j*33+i
			for k in [a,a+1,a+33,a+1,a+34,a+33]:
				st.add_index(k)
	return st.commit()

func go(target: Node3D, lasts: float, drains := 0., size := 1.) -> void:
	wearer = target
	life = lasts
	drain = drains
	reach = size
	clock = 0.
	show()
	set_process(true)
	_process(0.)

func _process(delta: float) -> void:
	clock += delta
	if clock >= life or not is_instance_valid(wearer) or not wearer.is_inside_tree():
		hide()
		set_process(false)
		return
	# Once it starts to drain it belongs to the ground, not to the runner.
	var sink := smoothstep(drain,life,clock) if drain > 0. else 0.
	if sink <= 0.:
		global_position = wearer.global_position
	var fade := smoothstep(0.,.07,clock)*(1.-smoothstep(.8 if drain > 0. else .45,1.,clock/life))
	draw(fade,clock,sink,reach*(.8+.2*smoothstep(0.,.12,clock)))

func draw(power: float, time: float, sink: float, size: float) -> void:
	flames.scale = Vector3.ONE*maxf(size,.01)
	ink.set_shader_parameter("power",power)
	ink.set_shader_parameter("clock",time)
	ink.set_shader_parameter("sink",sink)
	for i in SPARKS:
		var f := fposmod(time*(.8+.6*_chance(i,1.))+_chance(i,2.),1.)
		var a := i*2.39996+f*3.5+time*2.
		var high := lerpf(f*2.1,(1.-f)*.5,sink)
		var wide := (.5+.25*sin(f*PI)+.9*sink*f)*size
		var spark := .30*sin(PI*f)*power*(.5+.5*_chance(i,floorf(time*14.)))
		embers.set_instance_transform(i,Transform3D(Basis.IDENTITY.scaled(Vector3.ONE*maxf(spark,.0001)),Vector3(cos(a)*wide,high*size,sin(a)*wide)))
		embers.set_instance_color(i,Color(hues[i%2],.95))

static func _chance(i: int, salt: float) -> float:
	return fposmod(sin(i*12.9898+salt*78.233)*4375.85,1.)
