extends MultiMeshInstance3D
## Every spark, droplet, slash and ground mark of every fight in one draw call.
## A ring buffer of quads: the shader moves them, so a busy frame costs nothing
## here and the oldest pieces make room for new ones.
const Tuning := preload("res://scripts/combat_tuning.gd")
enum Kind { SPARK, DROP, STAR, SLASH, GOUGE, CRACK, SCORCH }
const CAPACITY := 768
var clock := 0.
var used := 0
var last_death := 0.
var ink := ShaderMaterial.new()

func _ready() -> void:
	top_level = true
	global_transform = Transform3D.IDENTITY
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ink.shader = preload("res://shaders/hit_fx.gdshader")
	ink.render_priority = 3
	material_override = ink
	var quad := QuadMesh.new()
	quad.size = Vector2(2,2)
	multimesh = MultiMesh.new()
	multimesh.mesh = quad
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.use_colors = true
	multimesh.instance_count = CAPACITY
	multimesh.custom_aabb = AABB(Vector3.ONE*-4000.,Vector3.ONE*8000.)
	for i in CAPACITY:
		multimesh.set_instance_transform(i,Transform3D(Basis(Vector3.RIGHT,Vector3(-99,.01,0),Vector3.ZERO),Vector3.ZERO))
	hide()

func _process(delta: float) -> void:
	if not visible:
		return
	clock += delta
	if clock >= last_death:
		hide()
		# Nothing is alive. Restart the clock so it never loses precision.
		clock = 0.
		last_death = 0.
		for i in mini(used,CAPACITY):
			multimesh.set_instance_transform(i,Transform3D(Basis(Vector3.RIGHT,Vector3(-99,.01,0),Vector3.ZERO),Vector3.ZERO))
		used = 0
		return
	ink.set_shader_parameter("clock",clock)

func piece(kind: Kind, at: Vector3, motion: Vector3, life: float, size: float, color: Color, spare := Vector2(.05,0)) -> void:
	var seed_color := Color(color,randf())
	var index := used%CAPACITY
	multimesh.set_instance_transform(index,Transform3D(Basis(motion,Vector3(clock,life,size),Vector3(kind,spare.x,spare.y)),at))
	multimesh.set_instance_color(index,seed_color)
	used += 1
	last_death = maxf(last_death,clock+life)
	show()

## `direction` points away from the attacker. `shape` is slash, thrust, blunt or magic.
func burst(at: Vector3, direction: Vector3, shape: String, color: Color, ichor: Color, kind: String, scale_up := 1., detail := 1.) -> void:
	var side := direction.cross(Vector3.UP).normalized()
	if side.is_zero_approx():
		side = Vector3.RIGHT
	var big: float = {"tick":.35,"basic":.8,"skill":1.15,"crit":1.5}[kind]*scale_up
	if kind != "tick":
		piece(Kind.STAR,at,direction,.13 if kind=="basic" else .19,.62*big*(1.35 if shape in ["blunt","magic"] else 1.),color,Vector2(.5,0))
		if shape == "slash":
			# The cut crosses the line of attack, tilted a little each time.
			var cut := side.rotated(Vector3.UP,randf_range(-.45,.45))*(1. if used%2 else -1.)
			piece(Kind.SLASH,at+direction*.12,cut,.17 if kind=="basic" else .24,1.02*big,color,Vector2(.55,0))
			if kind == "crit":
				piece(Kind.SLASH,at+direction*.12,cut.rotated(Vector3.UP,1.25),.27,1.02*big,color,Vector2(.6,0))
		elif shape == "thrust":
			piece(Kind.SLASH,at+direction*.35,direction,.17,.95*big,color,Vector2(.55,0))
	if Controls.options.particles:
		var spread := {"slash":.62,"thrust":.28,"blunt":1.25,"magic":1.5}[shape] as float
		for i in ceili(Tuning.sparks[kind]*detail):
			var ray := direction.rotated(Vector3.UP,randfn(0.,spread*.6))
			ray = (ray+Vector3.UP*randf_range(.05,.75)).normalized()
			piece(Kind.SPARK,at,ray*randf_range(5.5,13.)*(.75+.25*big),randf_range(.16,.34),randf_range(.022,.042)*(.8+.3*big),color,Vector2(.034,0))
		for i in floori(Tuning.drops[kind]*detail):
			var ray := direction.rotated(Vector3.UP,randfn(0.,.38))
			ray = (ray+Vector3.UP*randf_range(.25,.95)).normalized()
			piece(Kind.DROP,at,ray*randf_range(2.6,6.4),randf_range(.34,.56),randf_range(.03,.075)*(.8+.25*big),ichor,Vector2(.012,0))

func mark(feet: Vector3, normal: Vector3, direction: Vector3, shape: String, color: Color, size: float) -> void:
	var kind: Kind = {"slash":Kind.GOUGE,"thrust":Kind.GOUGE,"blunt":Kind.CRACK,"magic":Kind.SCORCH}[shape]
	var along := direction.rotated(Vector3.UP,PI*.5+randf_range(-.4,.4)) if shape=="slash" else direction
	piece(kind,feet,along,Tuning.ground_mark_time,size,color,Vector2(normal.x,normal.z))
