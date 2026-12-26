extends MultiMeshInstance3D
## Instanced camera-facing forks shared by the cast and the residual charge.
var electricity := ShaderMaterial.new()
var bolts := MultiMesh.new()
var active := 0

func setup(capacity: int) -> void:
	electricity.shader = preload("res://shaders/azure_arc.gdshader")
	var strip := SurfaceTool.new()
	strip.begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	strip.set_material(electricity)
	for i in 21:
		for j in 2:
			strip.set_uv(Vector2(i/20.,j))
			strip.add_vertex(Vector3(j*2.-1.,0.,i/20.))
	bolts.mesh = strip.commit()
	bolts.transform_format = MultiMesh.TRANSFORM_3D
	bolts.use_custom_data = true
	bolts.instance_count = capacity
	bolts.visible_instance_count = 0
	multimesh = bolts
	extra_cull_margin = 2.
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

func begin(step_id: float) -> void:
	active = 0
	electricity.set_shader_parameter("step_id",step_id)

func finish() -> void:
	bolts.visible_instance_count = active

func arc(a:Vector3,b:Vector3,width:float,seed_angle:float,energy:float) -> void:
	var axis := b-a
	if axis.length_squared()<.0001 or energy<.01:
		return
	var dir := axis.normalized()
	var side := dir.cross(Vector3.UP if absf(dir.y)<.95 else Vector3.RIGHT).normalized()
	var basis := Basis(side,dir.cross(side),axis)
	bolts.set_instance_transform(active,Transform3D(basis,a))
	bolts.set_instance_custom_data(active,Color(seed_angle,width,minf(.54,axis.length()*.13),energy))
	active += 1
