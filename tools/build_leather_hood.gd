extends SceneTree
## Rebuild with godot --headless --path . --script tools/build_leather_hood.gd
## All measurements are in the player Head joint's local frame (+Z forward).
const OUT := "res://assets/models/player/leather_hood.res"
const N := 48
var mesh := ArrayMesh.new()
var surface := SurfaceTool.new()


func _initialize() -> void:
	# Loft the cowl from the rolled lip over the crown to the folded back.
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	for row in range(10):
		var loop := PackedVector3Array()
		for i in N:
			var a := TAU*i/N
			var x := sin(a)
			var y := cos(a)
			var fold := sin(5*a+0.68*row)*0.012 + cos(8*a)*0.006
			var p := Vector3.ZERO
			match row:
				0: p = _rim(a,0.0,0.0)
				1: p = _rim(a,0.012,0.006)
				2: p = _rim(a,0.033,-0.009)
				3: p = _rim(a,0.054,-0.05)
				4: p = Vector3(x*.272, .174+y*.267, .104+y*.045)
				5: p = Vector3(x*.288, .18+y*.293, -.02+y*.025)
				6: p = Vector3(x*.258, .198+y*.272, -.134)
				7: p = Vector3(x*.19, .23+y*.201, -.237)
				8: p = Vector3(x*.112, .246+y*.104, -.303)
				9: p = Vector3(x*.029, .226+y*.028, -.334)
			if row >= 3:
				fold *= 1.0 - smoothstep(6.0, 9.0, row)
				p += Vector3(x*fold, y*fold, .6*fold)
			loop.append(p)
		_ring(loop,row)
	_cap(9,Vector3(0,.222,-.34))
	# Two overlapping folds, swept down into a point at the throat.
	var hem := PackedVector3Array()
	for layer in 2:
		for row in 5:
			var loop := PackedVector3Array()
			for i in N:
				var a := TAU*i/N
				var r: float = [.18,.27,.325,.31,.215][row] - .026*layer
				var h: float = [.029,-.021,-.078,-.093,-.074][row] + .05*layer
				var dip := .038*pow(maxf(cos(a),0.),6.) + .009*sin(3.*a+layer)
				loop.append(Vector3(sin(a)*r, h-dip, cos(a)*r*.87))
			if layer == 0 and row == 2:
				hem = loop
			_ring(loop,row,10+layer*5)
	_finish("RegaliaFabric")

	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	for row in 3:
		var loop := PackedVector3Array()
		for i in N:
			var a := TAU*i/N
			var p := _rim(a, -.004, -.003)
			if row == 1:
				p.z -= .058
			elif row == 2:
				p = Vector3(.255*sin(a),.16+.25*cos(a),.065)
			loop.append(p)
		_ring(loop,row)
	_finish("RegaliaLining")

	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in N:
		var a := TAU*i/N
		var b := TAU*(i+.73)/N
		_stitch(_rim(a,.015,.009), _rim(b,.015,.009), Vector3.BACK)
		var p := hem[i]
		var q := hem[(i+1)%N]
		var lift := Vector3.UP*.009 - Vector3(p.x,0,p.z)*.012
		_stitch(p+lift,p.lerp(q,.68)+lift,Vector3(p.x,0,p.z).normalized())
	_diamond(.054,.27,.298)
	_finish("RegaliaGold")
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	_diamond(.032,.289,.31)
	_finish("RegaliaStone")
	var err := ResourceSaver.save(mesh,OUT,ResourceSaver.FLAG_COMPRESS)
	print(OUT," ",mesh.get_faces().size()/3," triangles, ",mesh.get_aabb())
	quit(err)


func _rim(a: float, margin: float, forward: float) -> Vector3:
	var x := sin(a)
	var y := cos(a)
	var crest := pow(absf(y),16.)
	return Vector3(x*(.2+margin), .151+y*(.173+margin+.042*crest),
			.158+.112*y*y+.04*y+forward)


func _ring(loop: PackedVector3Array, row: int, base := 0) -> void:
	for v in loop:
		surface.add_vertex(v)
	if not row:
		return
	for i in N:
		var p := (base+row)*N+i
		var q := (base+row)*N+(i+1)%N
		# The collar runs down from its inner edge, opposite to the crown.
		var face := [p-N,p,q,q,q-N,p-N]
		if base > 0:
			face.reverse()
		for idx in face:
			surface.add_index(idx)


func _cap(row: int, point: Vector3) -> void:
	surface.add_vertex(point)
	for i in N:
		for idx in [row*N+i,(row+1)*N,row*N+(i+1)%N]:
			surface.add_index(idx)


func _stitch(p: Vector3, q: Vector3, normal: Vector3) -> void:
	var side := (q-p).normalized().cross(normal).normalized()*.003
	for v in [p-side,p+side,q+side,q+side,q-side,p-side]:
		surface.add_vertex(v)


func _diamond(radius: float, z: float, peak: float) -> void:
	var center := Vector3(0,-.074,z)
	for i in 4:
		surface.add_vertex(center+Vector3.UP.rotated(Vector3.FORWARD,i*PI*.5)*radius)
		surface.add_vertex(center+Vector3.UP.rotated(Vector3.FORWARD,(i+1)*PI*.5)*radius)
		surface.add_vertex(Vector3(0,center.y,peak))


func _finish(label: String) -> void:
	var mat := StandardMaterial3D.new()
	mat.resource_name = label
	surface.set_material(mat)
	surface.generate_normals()
	surface.commit(mesh)
	surface.clear()
