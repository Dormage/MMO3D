extends Node3D
const VAPOR := preload("res://assets/worlds/island/vapor.png")
const Spans := preload("res://scripts/wetland_spans.gd")

func _ready() -> void:
	var sound := AudioStreamPlayer.new()
	sound.stream = preload("res://assets/worlds/wetlands/reed_song.ogg")
	sound.volume_db = -16
	add_child(sound)
	sound.play()
	var rng := RandomNumberGenerator.new()
	rng.seed = 1524
	var sites := [Vector3(0,1,0),Vector3(-13,2,-10),Vector3(72,1.3,10),Vector3(81,2.5,-57)]
	for span in Spans.SPANS:
		var mid: Vector2 = span[0].lerp(span[1],0.5)
		sites.append(Vector3(mid.x,0.36,mid.y))
		_lotus(span,rng)
	for center in sites:
		var fog := MeshInstance3D.new()
		var plane := PlaneMesh.new()
		plane.size = Vector2(30,26)
		plane.subdivide_width = 10
		plane.subdivide_depth = 10
		var mist := ShaderMaterial.new()
		mist.shader = preload("res://shaders/island_vapor.gdshader")
		mist.set_shader_parameter("tint",Color("a7dac7"))
		mist.set_shader_parameter("vapor",VAPOR)
		plane.material = mist
		fog.mesh = plane
		fog.position = center
		fog.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		fog.visibility_range_end = 48
		add_child(fog)
		var motes := MultiMeshInstance3D.new()
		var batch := MultiMesh.new()
		batch.transform_format = MultiMesh.TRANSFORM_3D
		batch.use_custom_data = true
		var quad := QuadMesh.new()
		var glow := ShaderMaterial.new()
		glow.shader = preload("res://shaders/sanctum_motes.gdshader")
		glow.set_shader_parameter("tint",Color("ffde61"))
		glow.set_shader_parameter("style",1.0)
		quad.material = glow
		batch.mesh = quad
		batch.instance_count = 44
		for i in batch.instance_count:
			batch.set_instance_transform(i,Transform3D(Basis.IDENTITY,Vector3(rng.randf_range(-10,10),0,rng.randf_range(-10,10))))
			batch.set_instance_custom_data(i,Color(rng.randf(),rng.randf(),rng.randf(),1))
		batch.custom_aabb = AABB(Vector3(-13,-1,-13),Vector3(26,6,26))
		motes.multimesh = batch
		motes.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		motes.visibility_range_end = 36
		motes.position = center
		add_child(motes)


func _lotus(span: Array, rng: RandomNumberGenerator) -> void:
	var art := preload("res://scripts/island_sanctums.gd").new()
	art.st = SurfaceTool.new()
	art.st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var side: Vector2 = (span[1]-span[0]).normalized().orthogonal()
	var count := 0
	for i in 36:
		var bank: Vector2 = span[0].lerp(span[1],rng.randf_range(0.13,0.87))
		bank += side*rng.randf_range(3.0,9.0)*(-1 if i%2 else 1)
		var y: float = get_parent()._ground_height(bank.x,bank.y)
		if not is_finite(y) or y > -0.07 or y < -1.6:
			continue
		count += 1
		var p := Vector3(bank.x,0.055+0.001*i,bank.y)
		var size := rng.randf_range(0.24,0.53)
		for j in 11:
			art.tri(p,p+art.ray(j*PI/6)*size,p+art.ray((j+1)*PI/6)*size,Color("529950"))
		if count%3!=1:
			continue
		for j in 12:
			var dir := art.ray(j*PI/6)
			var rim := dir.cross(Vector3.UP)*0.084
			var tip := p+dir*(0.16 if j%2 else 0.3)+Vector3.UP*(0.31 if j%2 else 0.17)
			art.quad(p,p.lerp(tip,0.55)-rim,tip,p.lerp(tip,0.55)+rim,Color("ffdadd" if j%2 else "fb749b"),0.5)
		art.shaft(p,p+Vector3.UP*0.19,0.09,0.065,Color("ffb52e"),1.4)
	if count==0:
		return
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/sanctum.gdshader")
	art.st.set_material(mat)
	art.st.index()
	var flowers := MeshInstance3D.new()
	flowers.mesh = art.st.commit()
	flowers.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	flowers.visibility_range_end = 48
	add_child(flowers)
