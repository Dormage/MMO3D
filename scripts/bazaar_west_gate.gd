extends RefCounted
## Ashkari's caravan gate. Coordinates are in the imported rampart's frame,
## which coincides with world space. Keep the deck, stair and nav bake together.
const INNER := -44.5
const OUTER := -49.6
const RADIUS := 2.45
const SPRING := 3.05
const LINTEL := 5.85
const HALF_WIDTH := 2.3
const STREET := Vector3(-31.5,.11,0)
const LANDING := Vector3(-50.5,.11,0)
const FOOT := Vector3(-62.5,-5.09,0)
const PAD := Vector3(-72,-5.94,0)
const STEPS := 20


# A wall face spans more than 80 metres. Split the triangle at the aperture
# planes before building the render shell, shadow silhouette and physics.
static func open_wall(source: Mesh) -> ArrayMesh:
	var result := ArrayMesh.new()
	var cut := AABB(Vector3(-54,-5,-RADIUS),Vector3(10,LINTEL+5,2*RADIUS))
	var planes := [Plane(Vector3.RIGHT,-44), Plane(Vector3.UP,LINTEL),
		Plane(Vector3.BACK,RADIUS), Plane(Vector3.FORWARD,RADIUS)]
	for surface in source.get_surface_count():
		var a := source.surface_get_arrays(surface)
		var points: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
		var normals: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
		var uv: PackedVector2Array = a[Mesh.ARRAY_TEX_UV]
		var indices: PackedInt32Array = a[Mesh.ARRAY_INDEX]
		var kept := PackedInt32Array()
		for i in range(0,indices.size(),3):
			var u := indices[i]
			var v := indices[i+1]
			var w := indices[i+2]
			var bounds := AABB(points[u],Vector3.ZERO).expand(points[v]).expand(points[w])
			if not cut.intersects(bounds):
				kept.append(u)
				kept.append(v)
				kept.append(w)
				continue
			var polygon := PackedVector3Array([points[u],points[v],points[w]])
			for plane: Plane in planes:
				var outside := Geometry3D.clip_polygon(polygon,-plane)
				if outside.size()>=3:
					var base := points.size()
					for p in outside:
						var b := Geometry3D.get_triangle_barycentric_coords(p,points[u],points[v],points[w])
						points.append(p)
						normals.append((normals[u]*b.x+normals[v]*b.y+normals[w]*b.z).normalized())
						uv.append(uv[u]*b.x+uv[v]*b.y+uv[w]*b.z)
					for j in range(1,outside.size()-1):
						kept.append(base)
						kept.append(base+j)
						kept.append(base+j+1)
				polygon = Geometry3D.clip_polygon(polygon,plane)
				if polygon.size()<3: break
		if kept.is_empty(): continue
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = points
		arrays[Mesh.ARRAY_NORMAL] = normals
		arrays[Mesh.ARRAY_TEX_UV] = uv
		arrays[Mesh.ARRAY_INDEX] = kept
		result.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
		result.surface_set_material(result.get_surface_count()-1,source.surface_get_material(surface))
	return result

static func ramp_faces() -> PackedVector3Array:
	var faces := PackedVector3Array()
	var side := Vector3.BACK*HALF_WIDTH
	for pair in [[STREET,LANDING],[LANDING,FOOT],[FOOT,PAD]]:
		var a: Vector3 = pair[0]
		var b: Vector3 = pair[1]
		faces.append_array([a-side,a+side,b+side,a-side,b+side,b-side])
	return faces

# Tunnel reveals and retaining walls keep players out of the hollow rampart.
static func side_faces() -> PackedVector3Array:
	var faces := PackedVector3Array()
	for sign_z in [-1,1]:
		var side: Vector3 = Vector3.BACK*sign_z*HALF_WIDTH
		for pair in [[Vector3(INNER,SPRING,0),Vector3(OUTER,SPRING,0)],
				[Vector3(OUTER,.65,0),LANDING+Vector3.UP*.54],
				[LANDING+Vector3.UP*.54,FOOT+Vector3.UP*.54]]:
			var a: Vector3 = pair[0]+side
			var b: Vector3 = pair[1]+side
			var c := Vector3(b.x,-6, b.z)
			var d := Vector3(a.x,-6, a.z)
			faces.append_array([a,b,c,a,c,d,c,b,a,d,c,a])
	return faces
