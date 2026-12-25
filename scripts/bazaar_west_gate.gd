extends RefCounted
## Runtime Ashkari Bazaar west gate.
##
## The city wall is an imported mesh, so the opening is made in two matching
## places: the rendered rampart shader discards the arch volume, and collision
## skips the same volume when the wall bodies are built.  A small stone frame,
## reused south-gate glass arch and a ramp give the route its readable shape.

const WALL_X := -52.0
const GATE_Z := 0.0
const FLOOR_Y := -3.8
const SPRING_Y := 0.2
const RADIUS := 2.6
const FRAME_BAND := 0.6
const FRAME_DEPTH := 0.5
const WALL_CUT_DEPTH := 2.4
const RAMP_END_X := -72.0
const RAMP_END_Y := -5.974
const RAMP_WIDTH := 3.4
const FRAME_TILE := 68
const ROAD_TILE := 55


static func inside(point: Vector3, include_x: bool = true) -> bool:
	if include_x and absf(point.x - WALL_X) > WALL_CUT_DEPTH:
		return false
	if absf(point.z - GATE_Z) > RADIUS:
		return false
	if point.y < FLOOR_Y - 0.2 or point.y > SPRING_Y + RADIUS:
		return false
	if point.y <= SPRING_Y:
		return true
	var rise := point.y - SPRING_Y
	return rise * rise + point.z * point.z <= RADIUS * RADIUS


## Remove the triangles of the rampart that lie inside the west arch.  The
## frame hides the triangle edges; the matching shader discard hides them in
## the rendered shell.
static func cut_faces(faces: PackedVector3Array) -> PackedVector3Array:
	var kept := PackedVector3Array()
	for j in range(0, faces.size(), 3):
		var centre := (faces[j] + faces[j + 1] + faces[j + 2]) / 3.0
		if not inside(centre):
			kept.append(faces[j])
			kept.append(faces[j + 1])
			kept.append(faces[j + 2])
	return kept


static func ramp_faces() -> PackedVector3Array:
	var half := RAMP_WIDTH * 0.5
	var a := Vector3(WALL_X, FLOOR_Y, GATE_Z - half)
	var b := Vector3(WALL_X, FLOOR_Y, GATE_Z + half)
	var c := Vector3(RAMP_END_X, RAMP_END_Y, GATE_Z + half)
	var d := Vector3(RAMP_END_X, RAMP_END_Y, GATE_Z - half)
	return PackedVector3Array([a, b, c, a, c, d])


static func road_mesh() -> ArrayMesh:
	var half := RAMP_WIDTH * 0.5
	var a := Vector3(WALL_X, FLOOR_Y, GATE_Z - half)
	var b := Vector3(WALL_X, FLOOR_Y, GATE_Z + half)
	var c := Vector3(RAMP_END_X, RAMP_END_Y, GATE_Z + half)
	var d := Vector3(RAMP_END_X, RAMP_END_Y, GATE_Z - half)
	var hints := _mesh(half)
	_face(hints, a, b, c, d, Vector3.UP, ROAD_TILE)
	return _commit(hints)


static func frame_mesh() -> ArrayMesh:
	var hints := _mesh(FRAME_DEPTH)
	var xin := WALL_X - FRAME_DEPTH
	var xout := WALL_X + FRAME_DEPTH
	# Jambs (the opening is the arch, so the sides run only to the springline).
	for sign in [-1.0, 1.0]:
		var z0: float = GATE_Z + sign * RADIUS
		var z1: float = GATE_Z + sign * (RADIUS + FRAME_BAND)
		_box(hints, Vector3(xin, FLOOR_Y, minf(z0, z1)), Vector3(xout, SPRING_Y, maxf(z0, z1)), FRAME_TILE)
	# The arch ring: inner radius is the opening, outer radius is the frame.
	var segments := 28
	for i in segments:
		var a0 := PI * float(i) / segments
		var a1 := PI * float(i + 1) / segments
		var inner0 := RADIUS
		var outer0 := RADIUS + FRAME_BAND
		var p0i := Vector3(xin, SPRING_Y + inner0 * sin(a0), GATE_Z + inner0 * cos(a0))
		var p1i := Vector3(xin, SPRING_Y + inner0 * sin(a1), GATE_Z + inner0 * cos(a1))
		var p0o := Vector3(xin, SPRING_Y + outer0 * sin(a0), GATE_Z + outer0 * cos(a0))
		var p1o := Vector3(xin, SPRING_Y + outer0 * sin(a1), GATE_Z + outer0 * cos(a1))
		var q0i := Vector3(xout, p0i.y, p0i.z)
		var q1i := Vector3(xout, p1i.y, p1i.z)
		var q0o := Vector3(xout, p0o.y, p0o.z)
		var q1o := Vector3(xout, p1o.y, p1o.z)
		# Front and back annulus faces.
		_face(hints, p0i, p1i, p1o, p0o, Vector3.LEFT, FRAME_TILE)
		_face(hints, q0i, q0o, q1o, q1i, Vector3.RIGHT, FRAME_TILE)
		# Inner and outer curved faces.
		_face(hints, p0i, q0i, q1i, p1i, (p0i + p1i) * 0.5 - Vector3(WALL_X, SPRING_Y, GATE_Z), FRAME_TILE)
		_face(hints, p0o, p1o, q1o, q0o, (p0o + p1o) * 0.5 - Vector3(WALL_X, SPRING_Y, GATE_Z), FRAME_TILE)
	return _commit(hints)


static func _mesh(half_depth: float) -> Dictionary:
	return {
		"vertices": PackedVector3Array(),
		"normals": PackedVector3Array(),
		"uv": PackedVector2Array(),
		"uv2": PackedVector2Array(),
		"mesh": ArrayMesh.new(),
		"depth": half_depth,
	}


static func _commit(into: Dictionary) -> ArrayMesh:
	var mesh := ArrayMesh.new()
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = into["vertices"]
	arrays[Mesh.ARRAY_NORMAL] = into["normals"]
	arrays[Mesh.ARRAY_TEX_UV] = into["uv"]
	arrays[Mesh.ARRAY_TEX_UV2] = into["uv2"]
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh


static func _quad(into: Dictionary, a: Vector3, b: Vector3, c: Vector3, d: Vector3, normal: Vector3, tile: int) -> void:
	var vertices: PackedVector3Array = into["vertices"]
	var normals: PackedVector3Array = into["normals"]
	var uv: PackedVector2Array = into["uv"]
	var uv2: PackedVector2Array = into["uv2"]
	for p in [a, b, c, a, c, d]:
		vertices.append(p)
		normals.append(normal.normalized())
		uv.append(Vector2(p.z * 0.24 + p.x * 0.1, p.y * 0.24))
		uv2.append(Vector2(float(tile), 0.0))
	into["vertices"] = vertices
	into["normals"] = normals
	into["uv"] = uv
	into["uv2"] = uv2


static func _face(into: Dictionary, a: Vector3, b: Vector3, c: Vector3, d: Vector3, normal: Vector3, tile: int) -> void:
	_quad(into, a, b, c, d, normal, tile)


static func _box(into: Dictionary, lo: Vector3, hi: Vector3, tile: int) -> void:
	var a := Vector3(lo.x, lo.y, lo.z)
	var b := Vector3(hi.x, lo.y, lo.z)
	var c := Vector3(hi.x, hi.y, lo.z)
	var d := Vector3(lo.x, hi.y, lo.z)
	var e := Vector3(lo.x, lo.y, hi.z)
	var f := Vector3(hi.x, lo.y, hi.z)
	var g := Vector3(hi.x, hi.y, hi.z)
	var h := Vector3(lo.x, hi.y, hi.z)
	_face(into, a, d, c, b, Vector3(0, 0, -1), tile)
	_face(into, e, f, g, h, Vector3(0, 0, 1), tile)
	_face(into, a, b, f, e, Vector3(0, -1, 0), tile)
	_face(into, d, h, g, c, Vector3(0, 1, 0), tile)
	_face(into, a, e, h, d, Vector3(-1, 0, 0), tile)
	_face(into, b, c, g, f, Vector3(1, 0, 0), tile)


static func glass_transform() -> Transform3D:
	# South gate floor is y=0.27 and its facade is z=55.099.  The west city
	# floor is y=-3.8 and the west wall face is x=-52.  Rotate the south arch
	# -90 degrees about Y and move those reference points onto each other.
	var basis := Basis.from_euler(Vector3(0.0, -PI * 0.5, 0.0))
	return Transform3D(basis, Vector3(3.099, -4.07, 0.0))
