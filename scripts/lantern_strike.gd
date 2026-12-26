extends Node3D
## Additional light and blades on the shared MonsterStrike timeline.
const STYLES := {"cinderclasp":0,"gloamstalker":1,"veilbloom":2}
var ribbons: Array[ShaderMaterial] = []
var flare: MeshInstance3D
var style: int

func layer(mesh: Mesh, shader: Shader, tone: Color) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.mesh = mesh
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var material := ShaderMaterial.new()
	material.shader = shader
	material.set_shader_parameter("tone",tone)
	node.material_override = material
	add_child(node)
	return node

func setup(strike: Node3D) -> void:
	style = STYLES[strike.actor.species]
	var edge := Color(strike.move[2])
	var tone := Color(strike.move[1])
	strike.ink.shader = preload("res://shaders/lantern_strike.gdshader")
	strike.ink.set_shader_parameter("style",style)
	strike.ink.set_shader_parameter("edge",edge)
	strike.ink.set_shader_parameter("lobes",float(strike.move[5]))
	var strip := PlaneMesh.new()
	strip.subdivide_width = 40
	for i in (4 if style == 2 else 2):
		var blade := layer(strip,preload("res://shaders/lantern_ribbon.gdshader"),tone)
		# Vertex displacement follows the victim out to Veilbloom's full range.
		blade.custom_aabb = AABB(Vector3(-2,-3,-2),Vector3(4,8,14))
		var mat := blade.material_override as ShaderMaterial
		mat.set_shader_parameter("strand",float(i))
		mat.set_shader_parameter("style",style)
		mat.set_shader_parameter("edge",edge)
		ribbons.append(mat)
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE*3.5
	flare = layer(quad,preload("res://shaders/lantern_flare.gdshader"),tone)

func sample(origin: Vector3, dest: Vector3, p: float, recovery: float, landed: bool) -> void:
	for mat in ribbons:
		mat.set_shader_parameter("source",origin)
		mat.set_shader_parameter("target",dest)
		mat.set_shader_parameter("phase",p+recovery)
	var flight := smoothstep(.71 if style == 2 else .44,1.,p)
	flare.position = origin.lerp(dest,flight)
	var heat := 2.4*(1.-smoothstep(.0,.72,recovery)) if landed else .82*p
	flare.material_override.set_shader_parameter("heat",heat)
