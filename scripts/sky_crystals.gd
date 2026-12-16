extends Node3D
## Anchors come from the same seeded placement pass as the Blender meshes.
const SITES = preload("res://data/sky_crystals.json")
var centers: Array[Vector3] = []
var lights: Array[OmniLight3D] = []
var elapsed := 0.0

func _ready() -> void:
	var gems: Array[Transform3D] = []
	var phases: Array[Color] = []
	var halos: Array[Transform3D] = []
	for row in SITES.data:
		var s := float(row[3])
		var tree: bool = row[4] == "tree"
		var pos := Vector3(row[0],row[1],row[2])+Vector3.UP*s*(2.45 if tree else 1.48)
		centers.append(pos)
		halos.append(Transform3D(Basis.IDENTITY.scaled(Vector3.ONE*s*5.4),pos))
		if tree:
			gems.append(Transform3D(Basis.IDENTITY.scaled(Vector3(.64,1.34,.64)*s),pos))
			phases.append(Color(fposmod(pos.x,1.),0.,0.))
			for j in 5:
				var radius := .24 if j%2==0 else .15
				gems.append(Transform3D(Basis.IDENTITY.scaled(Vector3.ONE*radius*s),pos))
				phases.append(Color(fposmod(pos.z+j*.2,1.),2.24/radius,0.))
	# Two pyramids joined at their widest edges give a sharp, faceted cut.
	var cut := SurfaceTool.new()
	cut.begin(Mesh.PRIMITIVE_TRIANGLES)
	cut.set_smooth_group(-1)
	for i in 5:
		var a := Vector3.RIGHT.rotated(Vector3.UP,i*TAU/5.)
		var b := Vector3.RIGHT.rotated(Vector3.UP,(i+1)*TAU/5.)
		for v in [a,b,Vector3.UP,b,a,Vector3.DOWN]:
			cut.add_vertex(v)
	cut.generate_normals()
	_batch(cut.commit(),preload("res://shaders/sky_heart.gdshader"),gems,phases)
	_batch(QuadMesh.new(),preload("res://shaders/sky_halo.gdshader"),halos,[])
	for i in 4:
		var light := OmniLight3D.new()
		light.light_color = Color("46eaff")
		light.omni_range = 6.2
		light.omni_attenuation = .86
		light.visible = false
		add_child(light)
		lights.append(light)

func _batch(mesh: Mesh, shader: Shader, transforms: Array, phases: Array) -> void:
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.use_custom_data = not phases.is_empty()
	batch.mesh = mesh
	batch.instance_count = transforms.size()
	for i in transforms.size():
		batch.set_instance_transform(i,transforms[i])
		if batch.use_custom_data:
			batch.set_instance_custom_data(i,phases[i])
	var node := MultiMeshInstance3D.new()
	node.multimesh = batch
	var mat := ShaderMaterial.new()
	mat.shader = shader
	node.material_override = mat
	node.extra_cull_margin = 5.
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(node)

func _process(delta: float) -> void:
	elapsed += delta
	if elapsed < .15: return
	elapsed = 0.
	var camera := get_viewport().get_camera_3d()
	if not camera: return
	var near: Array[Vector3] = []
	var eye := camera.global_position
	for p in centers:
		if p.distance_squared_to(eye)<1600. and camera.is_position_in_frustum(p):
			near.append(p)
	near.sort_custom(func(a: Vector3,b: Vector3): return a.distance_squared_to(eye)<b.distance_squared_to(eye))
	for i in lights.size():
		var lamp := lights[i]
		lamp.visible = i<near.size()
		if lamp.visible:
			lamp.position = near[i]
			lamp.light_energy = 2.4*(1.-smoothstep(28.,40.,eye.distance_to(near[i])))
