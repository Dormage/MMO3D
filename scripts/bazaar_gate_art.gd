extends "res://scripts/bazaar_west_gate.gd"
## Two batches: the vault cuts away with the rampart, the road stays visible.
const TILES := preload("res://scripts/bazaar.gd").TILES
const X := Vector3.RIGHT
const Y := Vector3.UP
const Z := Vector3.BACK
const SEGMENTS := 24
var lamps := PackedVector3Array()
var st := SurfaceTool.new()

func _quad(a: Vector3,b: Vector3,c: Vector3,d: Vector3,tile: String) -> void:
	var normal := (c-a).cross(b-a).normalized()
	var kind := 0
	if tile in ["gold","lamp_glass","ceramic_teal"]: kind = 6
	if tile == "cloth_magenta": kind = 1
	if tile == "dome_teal": kind = 5
	st.set_uv2(Vector2(TILES.find(tile),kind))
	st.set_normal(normal)
	var n := normal.abs()
	for p: Vector3 in [a,b,c,a,c,d]:
		var uv := Vector2(p.x,p.z) if n.y>.7 else Vector2(p.z if n.x>n.z else p.x,p.y)
		st.set_uv(uv*.28)
		st.add_vertex(p)

func _box(p: Vector3, size: Vector3, tile: String, roll := 0.) -> void:
	var axes := [X*size.x*.5,Y.rotated(X,roll)*size.y*.5,Z.rotated(X,roll)*size.z*.5]
	for i in 3:
		var u: Vector3 = axes[(i+1)%3]
		var v: Vector3 = axes[(i+2)%3]
		var face: Vector3 = p+axes[i]
		_quad(face-u-v,face-u+v,face+u+v,face+u-v,tile)
		face = p-axes[i]
		_quad(face-u-v,face+u-v,face+u+v,face-u+v,tile)

func _arch(x: float, angle: float, radius: float) -> Vector3:
	return Vector3(x,SPRING+radius*sin(angle),radius*cos(angle))

func _portal(x: float, out: float) -> void:
	var face := x+.18*out
	for i in SEGMENTS:
		var a := PI*i/SEGMENTS
		var b := PI*(i+1)/SEGMENTS
		var u := _arch(face,a,RADIUS)
		var v := _arch(face,b,RADIUS)
		# Fill the spandrels above the vault and dress them in glazed voussoirs.
		_quad(u,v,Vector3(face,6.42,v.z),Vector3(face,6.42,u.z),"stone_warm")
		for band in [[0.,.09,"gold"],[.09,.41,"dome_teal" if i%2 else "ceramic_teal"],
				[.41,.48,"gold"],[.48,.69,"stone_pale"]]:
			var r: float = RADIUS+band[0]
			var s: float = RADIUS+band[1]
			var front := face+out*.07
			_quad(_arch(front,a,r),_arch(front,b,r),_arch(front,b,s),_arch(front,a,s),band[2])
		var mid := (a+b)*.5
		_box(_arch(face+out*.10,mid,RADIUS+.25),Vector3(.09,.15,.15),"gold",PI/4-mid)
	_box(Vector3(face,6.45,0),Vector3(.4,.23,7.36),"stone_pale")
	_box(Vector3(face,6.66,0),Vector3(.5,.19,7.56),"dome_teal")
	_box(Vector3(face,6.78,0),Vector3(.54,.075,7.62),"gold")
	var crest := Vector3(face+out*.25,6.23,0)
	for angle in [0.,PI/4]:
		_box(crest,Vector3(.24,.91,.91),"gold",angle)
		_box(crest+X*out*.1,Vector3(.17,.72,.72),"dome_teal",angle)
	_box(crest+X*out*.22,Vector3(.16,.42,.42),"ceramic_teal",PI/4)
	for side in [-1,1]:
		var base := Vector3(face,0,side*(RADIUS+.46))
		_box(base-X*out*.43+Y*3.2,Vector3(.86,6.4,.94),"stone_warm")
		_box(base+Y*1.54,Vector3(.46,3.08,.72),"dome_teal")
		for h in [.22,.63,2.77,3.0]:
			_box(base+Y*h,Vector3(.6,.15,.91),"gold" if h in [.63,2.77] else "stone_pale")
		for h in [1.01,1.52,2.03,2.54]:
			_box(base+X*out*.25+Y*h,Vector3(.085,.18,.18),"gold",PI/4)
		_lamp(base+X*out*.25+Y*4.2)

func _lamp(p: Vector3) -> void:
	lamps.append(p)
	_box(p,Vector3(.31,.53,.31),"lamp_glass")
	for h in [-.31,.31]:
		_box(p+Y*h,Vector3(.45,.11,.45),"gold")
	_box(p+Y*.49,Vector3(.31,.25,.31),"dome_teal",PI/4)
	for a in [-1,1]:
		for b in [-1,1]:
			_box(p+Vector3(.16*a,0,.16*b),Vector3(.04,.55,.04),"iron")

func _vault() -> void:
	var west := OUTER-.04
	var east := INNER+.04
	_box(Vector3(-49.13,6.1,0),Vector3(1.38,.49,6.74),"stone_warm")
	for side in [-1,1]:
		_box(Vector3(-49.13,4.45,side*(RADIUS+.46)),Vector3(1.38,2.8,.92),"stone_warm")
		_box(Vector3((west+east)/2,SPRING*.5,side*(RADIUS+.15)),
			Vector3(east-west+.6,SPRING,.3),"stone_warm")
	for i in SEGMENTS:
		var a := PI*i/SEGMENTS
		var b := PI*(i+1)/SEGMENTS
		_quad(_arch(west-.25,a,RADIUS),_arch(west-.25,b,RADIUS),
			_arch(east+.25,b,RADIUS),_arch(east+.25,a,RADIUS),"stone_dress")
	_portal(west,-1)
	_portal(east,1)

func _paving(a: Vector3,b: Vector3) -> void:
	var edge := Z*HALF_WIDTH
	_quad(a-edge,a+edge,b+edge,b-edge,"paving_alt")
	for side in [-1,1]:
		var s: Vector3 = Z*side
		for band in [[1.63,1.7,"gold"],[1.7,1.97,"dome_teal"],[1.97,2.04,"gold"]]:
			var l: Vector3 = s*band[0]+Y*.012
			var r: Vector3 = s*band[1]+Y*.012
			_quad(a+l,a+r,b+r,b+l,band[2])

func _causeway() -> void:
	_paving(STREET,LANDING)
	_paving(FOOT,PAD)
	# Treads straddle the continuous walk plane by half a riser.
	for i in STEPS:
		var a := LANDING.lerp(FOOT,float(i)/STEPS)
		var b := LANDING.lerp(FOOT,float(i+1)/STEPS)
		var mid := (a+b)*.5
		var step := Vector3(a.x-b.x,.26,HALF_WIDTH*2)
		_box(mid-Y*.13,step,"stone_pale" if i%2 else "stone_dress")
		_box(mid+Y*.009,Vector3(step.x,.02,2.8),"cloth_magenta")
		for side in [-1,1]:
			var post := mid+Vector3(0,0,side*(HALF_WIDTH+.23))
			_box(mid+Vector3(0,.015,side*1.43),Vector3(step.x,.025,.095),"gold")
			_box(post-Y*2.52,Vector3(step.x,6,.47),"stone_warm")
			_box(post+Y*.49,Vector3(step.x,.15,.54),"stone_cap")
			if i in [0,6,13,19]:
				_box(post+Y*.73,Vector3(.58,.58,.58),"dome_teal")
				_lamp(post+Y*1.33)
	# Landing and the low foundation below the road beyond the stairs.
	_box(Vector3((LANDING.x+OUTER)/2,-2.39,0),Vector3(OUTER-LANDING.x,4.98,5.51),"stone_warm")
	for side in [-1,1]:
		var edge := Vector3(0,0,side*HALF_WIDTH)
		_quad(FOOT+edge,PAD+edge,PAD+edge-Y,FOOT+edge-Y,"stone_warm")

func build(parent: Node3D, wall: MeshInstance3D, shell: ShaderMaterial) -> PackedVector3Array:
	for part in ["WestGateFrame","WestGateRoad"]:
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		if part=="WestGateFrame": _vault()
		else: _causeway()
		st.index()
		var mesh := MeshInstance3D.new()
		mesh.name = part
		mesh.mesh = st.commit()
		mesh.material_override = shell
		parent.add_child(mesh)
		if part=="WestGateFrame":
			if not wall.has_meta(&"obstruction_trim"):
				wall.set_meta(&"obstruction_trim",[])
			wall.get_meta(&"obstruction_trim").append(mesh)
	return lamps
