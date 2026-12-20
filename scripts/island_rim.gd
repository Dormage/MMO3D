extends RefCounted
## Low-poly shelves extend the scenery beyond the playable square. No physics.
var rock := SurfaceTool.new()
var rng := RandomNumberGenerator.new()

func _tri(a: Vector3,b: Vector3,c: Vector3,color: Color) -> void:
	var normal := (c-a).cross(b-a).normalized()
	rock.set_color(color)
	rock.set_normal(normal)
	for v in [a,b,c]:
		rock.add_vertex(v)

func _spire(center: Vector3, radius: float, depth: float, grass: bool) -> void:
	var top := PackedVector3Array()
	var ledge := PackedVector3Array()
	var tip := center+Vector3(radius*0.26,-depth,radius*0.18)
	for i in 7:
		var arm := Vector3.RIGHT.rotated(Vector3.UP,i*TAU/7)*radius*rng.randf_range(0.82,1.14)
		top.append(center+arm*0.78+Vector3.UP*rng.randf_range(-0.2,0.12))
		ledge.append(center+arm-Vector3.UP*minf(1.3,depth*0.24))
	for i in 7:
		var j := (i+1)%7
		var shade := Color("526076").lerp(Color("8795a1"),rng.randf())
		_tri(center,top[j],top[i],Color("74944a") if grass else shade)
		_tri(top[i],top[j],ledge[j],shade)
		_tri(ledge[j],ledge[i],top[i],shade.darkened(0.13))
		_tri(ledge[i],ledge[j],tip,shade.darkened(0.39))

func build(root: Node3D) -> void:
	rng.seed = 8409
	rock.begin(Mesh.PRIMITIVE_TRIANGLES)
	for side in 4:
		var dir := Vector3.RIGHT.rotated(Vector3.UP,side*PI/2)
		var tangent := dir.cross(Vector3.UP)
		for j in 133:
			var p := dir*126.1+tangent*(j*1.9-125.5)
			if (p.x < -124 and (absf(p.z+22)<5 or absf(p.z-9)<5)) or (p.z>124 and absf(p.x+2.6)<6):
				continue
			p.y = rng.randf_range(-1.25,0.12)
			_spire(p,rng.randf_range(1.6,3.8),rng.randf_range(6,14),j%3!=0)
		for i in 11:
			var p := dir*rng.randf_range(137,160)+tangent*rng.randf_range(-125,125)
			p.y = rng.randf_range(-17,-5)
			var radius := rng.randf_range(1.8,5.7)
			_spire(p,radius,2.4*radius,true)
			_spire(p+dir*radius*1.5+Vector3.DOWN*2.5,radius*0.4,1.2*radius,false)
	# Frame the lips with rock, hiding the straight cut through the soil.
	for mouth in [Vector3(-125,-0.1,-22.1),Vector3(-125,-0.1,9),Vector3(-2.55,-0.1,125)]:
		var out := Vector3.LEFT if mouth.x < -40 else Vector3.BACK
		for side in [-1,1]:
			for i in 3:
				var pos: Vector3 = mouth+out*1.1+out.cross(Vector3.UP)*side*(4.5+1.6*i)
				pos.y = rng.randf_range(-0.45,0.22)
				_spire(pos,2.4,rng.randf_range(8,15),i>0)
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.vertex_color_is_srgb = true
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.roughness = 1.0
	rock.set_material(mat)
	rock.index()
	var edge := MeshInstance3D.new()
	edge.mesh = rock.commit()
	edge.name = "SkyCrags"
	edge.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(edge)
	edge.global_transform = Transform3D.IDENTITY
	_add_falls(root)

func _add_falls(root: Node3D) -> void:
	var sheet := SurfaceTool.new()
	sheet.begin(Mesh.PRIMITIVE_TRIANGLES)
	for mouth in [Vector3(-125,-0.1,-22.1),Vector3(-125,-0.1,9),Vector3(-2.55,-0.1,125)]:
		var out := Vector3.LEFT if mouth.x < -40 else Vector3.BACK
		var across := out.cross(Vector3.UP)
		var width := 6.1 if out == Vector3.BACK else 5.3
		for row in 12:
			for corner in [0,1,2,2,1,3]:
				var u := float(corner%2)
				var t := (row+float(corner>>1))/12.0
				sheet.set_uv(Vector2(u,t))
				sheet.add_vertex(mouth+across*(u-0.5)*width+out*(t*3.4-0.14)+Vector3.DOWN*18*t*t)
	var water := ShaderMaterial.new()
	water.shader = preload("res://shaders/island_cascade.gdshader")
	water.set_shader_parameter("field",preload("res://assets/worlds/island/meadow.png"))
	sheet.set_material(water)
	var falls := MeshInstance3D.new()
	falls.name = "Cloudfalls"
	falls.mesh = sheet.commit()
	falls.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(falls)
	falls.global_transform = Transform3D.IDENTITY
