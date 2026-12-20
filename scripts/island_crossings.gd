extends RefCounted
## Coordinates in island space. Each axis is the direction of travel.
const SPANS := [
	[Vector3(-35,0,-18.5),Vector3.BACK,15.5,0.84],
	[Vector3(-36.25,0,10.5),Vector3.BACK,9.0,0.52],
	[Vector3(-19,0,27.75),Vector3.RIGHT,20.0,1.05],
	[Vector3(-84,0,-29),Vector3.BACK,14.0,.76],
	[Vector3(-84,0,2),Vector3.BACK,14.0,.76],
	[Vector3(-9.5,0,88),Vector3.RIGHT,14.0,.76]
]
const HALF := 1.65
const TIMBER := Color("593028")
const EDGE := Color("294153")
const GOLD := Color("e6ad58")
const STONE := Color("768198")
const LIGHT := Color("8cfff3")
var surface := SurfaceTool.new()
var glow := SurfaceTool.new()
var frame: Basis
var origin: Vector3
var length_m: float
var rise: float

func _set_span(span: Array) -> void:
	origin = span[0]
	frame = Basis(Vector3.UP.cross(span[1]),Vector3.UP,span[1])
	length_m = span[2]
	rise = span[3]

func _height(z: float) -> float:
	var f := clampf(z/length_m,0.0,1.0)
	return 0.035 + rise*4.0*f*(1.0-f)

func _pt(x: float, y: float, z: float) -> Vector3:
	return origin + frame * Vector3(x,y+_height(z),z)

# One coloured surface for all masonry, timber, ironwork and brass per span.
func _box(center: Vector3, size: Vector3, color: Color, tilt := 0.0, roll := 0.0) -> void:
	var st := glow if color == LIGHT else surface
	var basis := frame * Basis(Vector3.RIGHT,tilt) * Basis(Vector3.FORWARD,roll)
	for axis in 3:
		var u := basis[(axis+1)%3]*size[(axis+1)%3]*0.5
		var v := basis[(axis+2)%3]*size[(axis+2)%3]*0.5
		for side in [-1,1]:
			var normal: Vector3 = basis[axis]*side
			var c := center + normal*size[axis]*0.5
			var points := [c-u-v,c-u+v,c+u+v,c+u-v]
			st.set_color(color)
			st.set_normal(normal)
			for k in ([0,1,2,0,2,3] if side == 1 else [0,2,1,0,3,2]):
				st.add_vertex(points[k])

func _beam(x: float, y: float, a: float, b: float, width: float, height: float, color: Color) -> void:
	var pa := _pt(x,y,a)
	var pb := _pt(x,y,b)
	_box((pa+pb)*0.5,Vector3(width,height,pa.distance_to(pb)+0.01),color,-atan2(pb.y-pa.y,b-a))

func _post(x: float, z: float, tower: bool) -> void:
	_box(_pt(x,0.34,z),Vector3(0.23,1.53,0.23),TIMBER)
	_box(_pt(x,0.06,z),Vector3(0.34,0.46,0.34),EDGE)
	for y in [0.26,0.88,1.07]:
		_box(_pt(x,y,z),Vector3(0.26,0.065,0.26),GOLD)
	_box(_pt(x,1.15,z),Vector3(0.33,0.10,0.33),EDGE)
	if tower:
		_box(_pt(x,-0.65,z),Vector3(0.6,1.48,0.64),STONE)
		_box(_pt(x,1.46,z),Vector3(0.26,0.49,0.26),LIGHT)
		for a in [-0.145,0.145]:
			for b in [-0.145,0.145]:
				_box(_pt(x+a,1.45,z+b),Vector3(0.045,0.50,0.045),GOLD)
		_box(_pt(x,1.75,z),Vector3(0.51,0.11,0.51),EDGE)
		_box(_pt(x,1.84,z),Vector3(0.34,0.09,0.34),GOLD)
		_box(_pt(x,1.98,z),Vector3(0.21,0.21,0.21),EDGE,0.0,PI/4)

func build(parent: Node3D) -> void:
	for i in SPANS.size():
		_set_span(SPANS[i])
		surface.begin(Mesh.PRIMITIVE_TRIANGLES)
		glow.begin(Mesh.PRIMITIVE_TRIANGLES)
		var boards := ceili(length_m/0.43)
		var step := length_m/boards
		for k in boards:
			var a := k*step
			var wood := Color("97542f").lerp(Color("bd804c"),fmod(k*0.618,1.0))
			_beam(0.0,-0.085,a+0.013,a+step-0.013,HALF*2,0.17,wood)
			for sign_x in [-1,1]:
				_box(_pt(sign_x*1.14,0.01,a+step*0.5),Vector3(0.065,0.022,0.065),EDGE)
		var bays := ceili(length_m/2.5)
		for sign_x in [-1,1]:
			var x: float = sign_x*(HALF-0.12)
			for k in bays+1:
				var a := length_m*k/bays
				_post(x,a,k == 0 or k == bays)
				if k == bays:
					continue
				var b := length_m*(k+1)/bays
				_beam(x,-0.28,a,b,0.29,0.39,TIMBER)
				_beam(x,0.06,a,b,0.24,0.17,EDGE)
				_beam(x,0.95,a,b,0.16,0.13,TIMBER)
				_beam(x,1.025,a,b,0.16,0.035,GOLD)
				_beam(x,0.47,a,b,0.075,0.08,EDGE)
				_box(_pt(x,0.49,(a+b)*0.5),Vector3(0.12,0.31,0.31),GOLD,PI/4)
				_box(_pt(x,0.49,(a+b)*0.5),Vector3(0.135,0.18,0.18),LIGHT,PI/4)
		var mesh := ArrayMesh.new()
		for st in [surface,glow]:
			var mat := StandardMaterial3D.new()
			mat.vertex_color_use_as_albedo = true
			mat.vertex_color_is_srgb = true
			mat.roughness = 0.78
			if st == glow:
				mat.emission_enabled = true
				mat.emission = LIGHT
				mat.emission_energy_multiplier = 2.4
			else:
				mat.resource_name = "moonspan_oak"
			st.set_material(mat)
			st.index()
			st.commit(mesh)
		var span := MeshInstance3D.new()
		span.mesh = mesh
		span.name = "Moonspan%d" % i
		parent.add_child(span)
		span.global_transform = Transform3D.IDENTITY

func collision(map: Node3D) -> void:
	for i in SPANS.size():
		_set_span(SPANS[i])
		var deck := PackedVector3Array()
		var rails := PackedVector3Array()
		var segments := ceili(length_m/0.8)
		for k in segments:
			var a := length_m*k/segments
			var b := length_m*(k+1)/segments
			var w := HALF-0.19
			var left := _pt(-w,0.0,a)
			var right := _pt(w,0.0,a)
			var end_l := _pt(-w,0.0,b)
			var end_r := _pt(w,0.0,b)
			deck.append_array([left,right,end_r,left,end_r,end_l])
			for pair in [[left,end_l],[end_r,right]]:
				var p: Vector3 = pair[0]
				var q: Vector3 = pair[1]
				rails.append_array([p,q,p+Vector3.UP,q,q+Vector3.UP,p+Vector3.UP])
		map._make_body(deck,"Walkable_Bridge_Moonspan%d"%i,map.layer_ground)
		map._make_body(rails,"MoonspanRails%d"%i,map.layer_solid)

# Keep turns outside the posts. The narrower navigation strip continues onto
# both banks so the route cannot leave through the side of a railing.
func add_navigation(faces: PackedVector3Array) -> void:
	for span in SPANS:
		_set_span(span)
		var count := ceili(length_m/0.8)
		for i in range(-1,count+1):
			var a := length_m*i/count if i>=0 else -1.35
			var b := length_m*(i+1)/count if i<count else length_m+1.35
			var left := _pt(-0.88,0,maxf(0,a))+frame.z*minf(0,a)
			var right := left+frame.x*1.76
			var end_l := _pt(-0.88,0,minf(b,length_m))+frame.z*maxf(0,b-length_m)
			var end_r := end_l+frame.x*1.76
			faces.append_array([left,right,end_r,left,end_r,end_l])
