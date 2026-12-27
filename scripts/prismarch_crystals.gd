extends RefCounted
## Matching facets for the spine, gauntlet bursts and Faultline Crown.
const COUNT := 7
const BLUE := Color("218cff")
const ICE := Color("e6ffff")

static func fan(index:int, charge:float) -> Transform3D:
	var spread := (index-3.)/3.
	var tilt := Basis(Vector3.BACK,-spread*(.43+.23*charge))*Basis(Vector3.RIGHT,-.31-.17*charge)
	var scale := Vector3(.84,1.94-.53*absf(spread)+.38*charge,.84)
	return Transform3D(tilt.scaled_local(scale),Vector3(spread*1.04,1.06,-.61))

static func mesh(crystal:Material) -> Mesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_material(crystal)
	for i in 6:
		var a: Vector3 = Vector3.RIGHT.rotated(Vector3.DOWN,i*TAU/6.)
		var b: Vector3 = Vector3.RIGHT.rotated(Vector3.DOWN,(i+1)*TAU/6.)
		var vertices := [a*.32,b*.32,a*.226+Vector3.UP*.71,b*.226+Vector3.UP*.71,Vector3.UP,Vector3.DOWN*.43]
		var uv := [Vector2.ZERO,Vector2.RIGHT,Vector2(0,.71),Vector2(1,.71),Vector2(.5,1),Vector2(.5,1)]
		for j in [0,1,2,2,1,3,2,3,4,0,5,1]:
			st.set_uv(uv[j])
			st.add_vertex(vertices[j])
	st.generate_normals()
	return st.commit()
