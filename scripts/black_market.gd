extends "res://scripts/island_sanctums.gd"
## One static mesh per approach. Coordinates follow the red channel of roads.png.
const WOOD := Color("583a30")
const IRON := Color("302631")
const WINE := Color("77213b")
const COIN := Color("d49546")
const FIRE := Color("ff993a")
const ROADS := [
	[Vector2(7,35.4),Vector2(10,40.2),Vector2(11,44.2),Vector2(5,51),Vector2(-3,59)],
	[Vector2(14,-87.04),Vector2(11,-92.77),Vector2(4,-101.11),Vector2(-9,-110.49),Vector2(-15,-119.34)],
	[Vector2(82.69,-22),Vector2(86.14,-23),Vector2(91.67,-22),Vector2(96.85,-15),Vector2(102.37,-10)],
	[Vector2(-74.78,-30),Vector2(-77.5,-38),Vector2(-81.4,-53),Vector2(-86.46,-63),Vector2(-93.47,-59)]
]

func build(host: Node3D) -> void:
	rng.seed = 76231
	var map := host.get_parent()
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/sanctum.gdshader")
	for road in ROADS:
		_begin_batch()
		for i in road.size():
			var center: Vector2 = road[i]
			var dir: Vector2 = (road[mini(i+1,road.size()-1)]-road[maxi(0,i-1)]).normalized()
			var along := Vector3(dir.x,0,dir.y)
			var side := along.cross(UP)*(1 if i%2 else -1)
			var p := Vector3(center.x,0,center.y)+side*(4.5 if i<4 else 5.5)
			p.y = map._ground_height(p.x,p.z)
			if not p.is_finite() or p.y < -3.0:
				continue
			if i==0 or i==3:
				_beacon(p,-side,2.95 if i==0 else 2.24)
			elif i==2:
				_wreck(p,along,side)
			else:
				_fence(p,along)
			_scatter(map,p,side,along)
		_finish(host,mat)
	_begin_batch()
	# Paired lanterns and torn silk above the two existing awnings.
	for z: float in [-39.0,-12.6]:
		var a := Vector3(-1.32,2.5,z)
		var b := Vector3(10.36,2.5,z)
		_beacon(a,X,4.35)
		_beacon(b,-X,4.35)
		for j in 17:
			var u := j/17.0
			var v := (j+1)/17.0
			var left := a.lerp(b,u)+UP*(4.24-.48*sin(PI*u))
			var right := a.lerp(b,v)+UP*(4.24-.48*sin(PI*v))
			shaft(left,right,.022,.022,WOOD,0,4)
			if j in [3,11,12]:
				continue
			var tip := left.lerp(right,.43)-UP*rng.randf_range(.43,1.14)+Z*.19
			tri(left,right,tip,WINE if j%3 else IRON)
			tri(left,left.lerp(right,.11),tip,COIN)
	# Remains of timber supports around the abandoned outer halls.
	for site in [Vector2(-25,-33),Vector2(-24,-13),Vector2(31,-31),Vector2(27,-5),Vector2(-18,1)]:
		var p := Vector3(site.x,2.46,site.y)
		_fence(p,Z)
		_scatter(map,p,X,Z)
	_finish(host,mat)

func _begin_batch() -> void:
	st = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)

func _finish(host: Node3D, mat: Material) -> void:
	st.set_material(mat)
	st.index()
	var group := MeshInstance3D.new()
	group.mesh = st.commit()
	group.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	group.visibility_range_end = 84
	host.add_child(group)

func _beacon(p: Vector3,d: Vector3,h: float) -> void:
	var top := p+UP*h
	shaft(p-UP*.29,top+UP*.23,.136,.083,WOOD,0,5)
	shaft(top-d*.26,top+d*1.25,.076,.064,WOOD,0,4)
	shaft(top-UP*.7,top+d*.62,.05,.05,WOOD,0,4)
	for k in 3:
		var a := top-UP*(.72+.1*k)
		shaft(a,a+UP*.053,.114,.114,COIN,0,6)
	var hook := top+d*.88
	var c := hook-UP*.72
	shaft(hook,c+UP*.46,.018,.018,IRON,0,4)
	for sign_i: int in [-1,1]:
		var elbow := c+d*sign_i*.375
		shaft(c+UP*.49,elbow,.048,.048,COIN,.22,4)
		shaft(elbow,c-UP*.45+d*sign_i*.095,.048,.027,COIN,.22,4)
	shaft(c-UP*.2,c,.038,.125,FIRE,1.9)
	shaft(c,c+UP*.21,.125,.018,FIRE,1.9)
	for j in 5:
		var a := top-d*.22-UP*(.12+j*.199)
		tri(a,a-UP*.21,a-d*rng.randf_range(.33,.79)-UP*.39,WINE)

func _fence(p: Vector3,d: Vector3) -> void:
	var prev := p
	for i in 4:
		var base := p+d*(i-1.5)*.84
		var end := base+UP*rng.randf_range(.49,1.48)+d*rng.randf_range(-.24,.24)
		shaft(base-UP*.37,end,.115,.084,WOOD,0,4)
		shaft(end,end+UP*.17+d*.071,.081,0,Color("ae8159"),0,4)
		if i==1 or i==3:
			shaft(prev-UP*.24,end-UP*.25,.078,.073,WOOD,0,4)
		prev = end

func _wreck(p: Vector3,d: Vector3,side: Vector3) -> void:
	# A broken cart with one surviving spoked wheel and a spilled load.
	var hub := p+UP*.61-side*.57
	for i in 12:
		var a := i*TAU/12
		var b := (i+1)*TAU/12
		var rim := hub+(d*cos(a)+UP*sin(a))*.63
		shaft(rim,hub+(d*cos(b)+UP*sin(b))*.63,.062,.062,WOOD,0,5)
		if i%2==0:
			shaft(hub,rim,.033,.033,WOOD,0,4)
	shaft(hub-side*.13,hub+side*1.31,.1,.09,IRON)
	for i in 6:
		var a := p+side*(i*.18-.45)+UP*(.67-i*.056)
		shaft(a-d*1.04,a+d*rng.randf_range(.8,1.29),.135,.121,WOOD,0,4)
	for i in 5:
		var a := p+d*(.42*i-1.0)+UP*.73-side*.37
		quad(a,a+d*.41,a+d*.41-side*.39-UP*.52,a-side*.42-UP*.47,WINE if i else COIN)

func _scatter(map: Node,p: Vector3,side: Vector3,d: Vector3) -> void:
	for i in 15:
		var a := p+side*rng.randf_range(-.7,1.2)+d*rng.randf_range(-2.2,2.2)
		a.y = map._ground_height(a.x,a.z)
		if not a.is_finite() or absf(a.y-p.y)>.65:
			continue
		var r := rng.randf_range(.08,.31)
		shaft(a-UP*.04,a+UP*r*.68+d*.037,r,r*.75,Color("83705c").darkened(r),0,5)
		for j in 3:
			var tip := a+UP*rng.randf_range(.16,.54)+ray(j*2.4)*.16
			tri(a-side*.045,a+side*.045,tip,Color("988043").darkened(.13*j))
