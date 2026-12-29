extends "res://scripts/island_sanctums.gd"
## Shared masonry and brasswork. The XY ring is centred on the pick volume.
## Reuse the sanctum triangle batcher. UV.x selects masonry, brass or light.
const CENTER := Vector3(0,1.86,0)
const INNER := 1.26
const STONE := Color.WHITE
const BRASS := Color("ffcd73")
const GEM := Color("ffffff")
const N := 24

func _radial(angle: float) -> Vector3:
	return X*cos(angle)+UP*sin(angle)

func _ring() -> void:
	# Separate wedge stones with chamfered fronts and recessed gold channels.
	for i in N:
		var mid := TAU*i/N
		var u := _radial(mid-PI/N+.006)
		var v := _radial(mid+PI/N-.006)
		var radial := _radial(mid)
		var tangent := _radial(mid+PI/2)
		var depth := .24 if i%3 else .29
		var radius := 1.69 if i%3 else 1.76
		var slab := STONE.darkened(.054*(i%4))
		# Closed cross-section from inner reveal around both carved faces.
		var profile := [Vector2(INNER,-.14),Vector2(INNER,.14),Vector2(1.31,depth),
			Vector2(radius-.075,depth),Vector2(radius,depth-.08),
			Vector2(radius,.08),Vector2(radius-.05,.055),Vector2(radius-.05,-.055),
			Vector2(radius,-.08),Vector2(radius,-depth+.08),Vector2(radius-.075,-depth),Vector2(1.31,-depth)]
		for j in profile.size():
			var a: Vector2 = profile[j]
			var b: Vector2 = profile[(j+1)%profile.size()]
			var p := CENTER+u*a.x+Z*a.y
			var q := CENTER+v*a.x+Z*a.y
			var r := CENTER+v*b.x+Z*b.y
			var s := CENTER+u*b.x+Z*b.y
			quad(p,q,r,s,slab)
			tri(CENTER+u*1.45,p,s,slab)
			tri(CENTER+v*1.45,r,q,slab)
		for side in [-1,1]:
			var face: Vector3 = CENTER+Z*side*(depth+.009)
			for band in [1.32,radius-.115]:
				quad(face+u*band,face+v*band,face+v*(band+.032),face+u*(band+.032),BRASS,1.)
			var socket := face+radial*1.48
			# Cut diamonds set into the keystones, smaller chevrons in between.
			for sign_x in [-1,1]:
				var end: Vector3 = socket+tangent*sign_x*.149
				tri(end,socket+radial*.10,socket-radial*.10,BRASS,1.)
				var tip: Vector3 = socket+Z*side*.021
				if i%3==0:
					tri(tip+tangent*sign_x*.099,tip+radial*.067,tip-radial*.067,GEM,2.)
				else:
					shaft(tip+radial*.054,tip+tangent*sign_x*.081-radial*.036,.015,.013,GEM,2.,4)
		# A continuous luminous line remains visible even from high above.
		var next := _radial(mid+TAU/N)
		shaft(CENTER+radial*1.255,CENTER+next*1.255,.039,.039,GEM,2.)
		shaft(CENTER+radial*1.66,CENTER+next*1.66,.039,.039,GEM,2.)

func _plinth() -> void:
	# Layered oval footing. Only the buried lower course extends into the slope.
	var layers := [[-1.6,.01,1.96,2.1,STONE,0.],[.01,.12,2.1,2.03,STONE,0.],
		[.12,.15,2.01,2.,BRASS,1.],[.15,.24,1.97,1.88,STONE,0.]]
	for layer in layers:
		var a: Vector3 = UP*layer[0]
		var b: Vector3 = UP*layer[1]
		for i in N:
			var u := ray(TAU*i/N)*Vector3(1,1,.49)
			var v := ray(TAU*(i+1)/N)*Vector3(1,1,.49)
			var col: Color = layer[4].darkened(.043*(i%3))
			quad(a+u*layer[2],b+u*layer[3],b+v*layer[3],a+v*layer[2],col,layer[5])
			tri(b,b+u*layer[3],b+v*layer[3],col,layer[5])
	for side in [-1,1]:
		var p: Vector3 = X*side*1.46
		shaft(p+UP*.19,p+UP*.37,.51,.46,STONE,0.,8)
		shaft(p+UP*.37,p+UP*.43,.46,.43,BRASS,1.,8)
		shaft(p+UP*.43,p+UP*1.38,.40,.29,STONE,0.,8)
		shaft(p+UP*1.36,p+UP*1.43,.34,.36,BRASS,1.,8)
		shaft(p+UP*1.43,p+UP*1.57,.37,.31,STONE,0.,8)
		for front in [-1,1]:
			var inset: Vector3 = p+Z*front*.38+UP*.9
			shaft(inset-UP*.28,inset,.016,.115,BRASS,1.,4)
			shaft(inset,inset+UP*.28,.115,0.,BRASS,1.,4)
			shaft(inset+Z*front*.085-UP*.15,inset+Z*front*.085,.01,.063,GEM,2.,4)
			shaft(inset+Z*front*.085,inset+Z*front*.085+UP*.15,.063,0.,GEM,2.,4)

func frame() -> ArrayMesh:
	st = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	_ring()
	_plinth()
	for i in [-1,0,1]:
		var dir := _radial(PI/2+i*PI/4)
		var foot := CENTER+dir*1.71
		shaft(foot,foot+dir*.14,.25,.16,BRASS,1.,8)
		shaft(foot+dir*.14,foot+dir*.24,.14,.18,GEM,2.)
		shaft(foot+dir*.24,foot+dir*(.59 if i==0 else .44),.18,0.,GEM,2.)
	st.index()
	return st.commit()

func disc() -> ArrayMesh:
	st = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_normal(Z)
	for i in N*2:
		for v: Vector3 in [Vector3.ZERO,_radial(PI*(i+1)/N),_radial(PI*i/N)]:
			st.set_uv(Vector2(.5+v.x*.5,.5-v.y*.5))
			st.add_vertex(v*(INNER+.012))
	return st.commit()
