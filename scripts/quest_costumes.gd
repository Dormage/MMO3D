extends RefCounted
## Small fittings assembled into one vertex-painted surface per costume.
const GOLD := "da9133"
const HIDE := "563023"
const INK := "182337"
const COPPER := "b45b2a"
var surface := SurfaceTool.new()

func piece(mesh: PrimitiveMesh, at: Vector3, basis: Basis, tint: String) -> void:
	var arrays := mesh.get_mesh_arrays()
	var col := Color(tint).srgb_to_linear()
	for index in arrays[Mesh.ARRAY_INDEX]:
		surface.set_color(col)
		surface.set_normal(basis * arrays[Mesh.ARRAY_NORMAL][index])
		surface.add_vertex(at + basis * arrays[Mesh.ARRAY_VERTEX][index])

func rod(a: Vector3, b: Vector3, radius: float, color: String, top := -1.) -> void:
	var tube := CylinderMesh.new()
	tube.bottom_radius = radius
	tube.top_radius = radius if top < 0 else top
	tube.radial_segments = 10
	tube.rings = 0
	tube.height = a.distance_to(b)
	piece(tube,(a+b)*.5,Basis(Quaternion(Vector3.UP,(b-a).normalized())),color)

func block(at: Vector3, size: Vector3, color: String, angle := 0.) -> void:
	var box := BoxMesh.new()
	box.size = size
	piece(box,at,Basis(Vector3.BACK,angle),color)

func attach(actor: Node3D, key: String) -> void:
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	match key:
		"elara":
			# Leaf-shaped wings, with a second smaller pair below.
			for side in [-1,1]:
				for lower in [false,true]:
					var root := Vector3(side*.1,1.08,-.14)
					var tip := Vector3(side*(.54 if lower else .64),.72 if lower else 1.65,-.34)
					var axis := tip-root
					var cross_axis := Vector3(-axis.y,axis.x,0).normalized()
					var last := root
					for j in range(1,9):
						var t := j/8.0
						var v := root + t*axis + Vector3.UP*.08*sin(t*PI)
						var r := .105 if lower else .14
						rod(last,v,.014,"fce498",.009)
						for edge in [-1,1]:
							var offset: Vector3 = cross_axis*edge*r
							var a := last+offset*sin((t-.125)*PI)
							var b := v+offset*sin(t*PI)
							rod(a,b,.01,"377a9e",.012)
							for vertex in [last,a,b,last,b,v]:
								surface.set_normal(Vector3.BACK)
								surface.set_color(Color("2153ac").lerp(Color("65e9db"),t).srgb_to_linear())
								surface.add_vertex(vertex)
							if j in [3,5,7]:
								rod(last,b,.008,"dbf8fc",.004)
						last = v
		"blaz":
			# Copper coils on his portable dynamo and a blue discharge gap.
			for s in [-1,1]:
				var pin := Vector3(.075*s,1.18,.37)
				rod(pin,pin+Vector3.UP*.14,.015,INK)
				for i in 5:
					var v := pin+Vector3.UP*(.023*i)
					rod(v,v+Vector3.UP*.014,.031,COPPER)
				rod(pin+Vector3.UP*.12,pin+Vector3.UP*.15,.028,GOLD)
			var arc := [Vector3(-.075,1.32,.37),Vector3(.013,1.35,.37),Vector3(-.015,1.29,.37),Vector3(.075,1.32,.37)]
			for i in 3:
				rod(arc[i],arc[i+1],.009,"45faff")
			rod(Vector3(0,1.385,0),Vector3(0,1.44,0),.158,"144a59",.13)
		"thommy":
			# A still-closed book, buckled onto the pack.
			block(Vector3(.19,1.02,-.25),Vector3(.21,.32,.115),"863630",-.16)
			block(Vector3(.21,1.02,-.25),Vector3(.19,.29,.085),"ebc589",-.16)
			block(Vector3(.19,1.02,-.25),Vector3(.24,.045,.13),HIDE)
			rod(Vector3(0,1.27,0),Vector3(0,1.335,0),.207,"b54428",.182)
			block(Vector3(-.109,1.17,.218),Vector3(.084,.258,.04),"d4522a",-.29)
		"jernej":
			rod(Vector3(0,1.695,0),Vector3(0,1.727,0),.282,"aa6921")
			rod(Vector3(0,1.654,0),Vector3(0,1.68,0),.39,"d9a74f",.283)
			for i in 3:
				var p := Vector3(-.112+i*.112,.84,.231)
				rod(p,p+Vector3.UP*.135,.046,"b75a0c")
				rod(p+Vector3.UP*.135,p+Vector3.UP*.16,.04,GOLD)
		"stefan":
			# Broad bush hat with a leather band.
			var p := Vector3(0,1.735,0)
			rod(p,p+Vector3.UP*.033,.377,"a87839",.295)
			rod(p+Vector3.UP*.033,p+Vector3.UP*.165,.262,"b78c52",.18)
			rod(p+Vector3.UP*.03,p+Vector3.UP*.076,.27,HIDE,.246)
			block(Vector3(.096,1.82,.239),Vector3(.065,.049,.024),GOLD)
		"woodcutter_fat","woodcutter_skinny":
			var big := key == "woodcutter_fat"
			var h := 1.38 if big else 1.49
			rod(Vector3(0,h-.065,0),Vector3(0,h,0),.228 if big else .176,"942b1d" if big else "314939",.136)
			var p := Vector3(-.34,.66,-.28)
			var end := Vector3(.38,1.6,-.31)
			rod(p,end,.035,"804026")
			for i in 5:
				var v := p.lerp(end,.03*i)
				rod(v,v+(end-p)*.021,.04,HIDE)
			block(end,Vector3(.32,.132,.093),INK,-.66)
			block(end+Vector3(.125,-.099,0),Vector3(.085,.245,.076),"a4b9bf",-.66)
		"grip":
			# Coiled orange climbing rope over the harness.
			for i in 3:
				var p := Vector3(-.19,1.16,-.075+.024*i)
				for j in 16:
					var a := j*TAU/16
					var b := (j+1)*TAU/16
					rod(p+Vector3(.143*cos(a),.265*sin(a),0),p+Vector3(.143*cos(b),.265*sin(b),0),.016,"de6721")
			block(Vector3(-.19,1.405,-.05),Vector3(.064,.08,.113),HIDE)
		_: return
	var details := MeshInstance3D.new()
	details.name = "Costume"
	details.mesh = surface.commit()
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/quest_cast.gdshader")
	details.material_override = mat
	details.visibility_range_end = 24
	actor.add_child(details)
