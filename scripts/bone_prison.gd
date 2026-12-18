extends "res://scripts/island_sanctums.gd"
## Curved ribs grow out of a loose mound. One mesh for the entire cage.
func build_cage() -> ArrayMesh:
	st = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	rng.seed = 832
	for i in 12:
		var arm := ray(i*TAU/12)
		var prev := arm*.54
		for j in 7:
			var t := (j+1)/7.0
			var tip := arm*(.54+.29*sin(t*PI)-.44*t*t)+UP*(1.93+.18*(i%2))*t
			shaft(prev,tip,.11-.011*j,.095-.012*j,Color("eed5a6"))
			prev = tip
		shaft(prev,prev+UP*.19,.055,0,Color("41fce3"),2)
		for j in 3:
			var p := arm*rng.randf_range(.41,.78)+UP*(.08+j*.13)
			var span := ray(rng.randf_range(0,TAU))*.34+UP*rng.randf_range(-.12,.12)
			shaft(p-span,p+span,.061,.061,Color("d4b68f"))
			for side in [-1,1]:
				var end: Vector3 = p+span*side
				shaft(end-UP*.09,end+UP*.09,.093,.083,Color("ecd4ab"))
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/sanctum.gdshader")
	st.set_material(mat)
	st.index()
	return st.commit()

static func show_on(actor: Node3D, trapped: bool) -> void:
	var cage := actor.get_node_or_null("BonePrison") as MeshInstance3D
	if trapped and not cage:
		cage = MeshInstance3D.new()
		cage.name = "BonePrison"
		cage.mesh = new().build_cage()
		actor.add_child(cage)
		cage.scale.y = .015
		cage.create_tween().tween_property(cage,"scale:y",1.0,.38).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	elif not trapped and cage:
		cage.name = "BreakingBones"
		_shatter(cage)
		var tween := cage.create_tween()
		tween.tween_property(cage,"scale",Vector3(1.47,.01,1.47),.24)
		tween.tween_callback(cage.queue_free)

static func _shatter(cage: MeshInstance3D) -> void:
	var burst := MultiMeshInstance3D.new()
	var parts := MultiMesh.new()
	var shard := PrismMesh.new()
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.vertex_color_use_as_albedo = true
	shard.material = mat
	parts.mesh = shard
	parts.transform_format = MultiMesh.TRANSFORM_3D
	parts.use_colors = true
	parts.instance_count = 36
	for i in parts.instance_count:
		parts.set_instance_color(i,Color("fce5b5") if i%3 else Color("21ffd2"))
	burst.multimesh = parts
	burst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	burst.top_level = true
	cage.get_parent().add_child(burst)
	burst.global_position = cage.global_position
	var tween := burst.create_tween()
	tween.tween_method(func(t:float):
		for i in parts.instance_count:
			var dir := Vector3.RIGHT.rotated(Vector3.UP,i*2.4)
			var pos := dir*(.56+t*(1.3+.6*cos(i)))
			pos.y = maxf(.04,.3+(i%7)*.23+t*(3.+sin(i))-11.*t*t)
			var scale := .085*(1.-smoothstep(.26,.64,t))
			var basis := Basis(dir,t*13.+i).scaled_local(Vector3(scale,scale*3.,scale))
			parts.set_instance_transform(i,Transform3D(basis,pos))
	,0.,.64,.64)
	tween.tween_callback(burst.queue_free)
