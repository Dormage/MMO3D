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
		var tween := cage.create_tween()
		tween.tween_property(cage,"scale",Vector3(1.47,.01,1.47),.24)
		tween.tween_callback(cage.queue_free)
