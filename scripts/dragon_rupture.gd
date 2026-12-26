extends MeshInstance3D
## One surface per wave. UV2 carries each vent's delay and duration, so
## a late sample can skip straight to the proper point in the eruption.
const COLORS := [Color(1.,.114,.012), Color(.04,.64,1.), Color(.62,.27,1.)]
var rng := RandomNumberGenerator.new()
var surface := SurfaceTool.new()
var lifetime := 0.
var age := 0.

func build(kind: String, cast_seed: int, reach: float, cone: bool, economy: bool) -> void:
	rng.seed = cast_seed
	var adult := kind=="Void"
	var count := (12 if adult else 5) if not cone else (8 if adult else 3)
	if economy:
		count = 6 if adult else 3
	var first := rng.randi_range(0,2) if adult else ["Fire","Frost","Thunder"].find(kind)
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in count:
		var step := (i+rng.randf_range(.15,.85))/count
		var angle := rng.randf_range(-.34,.34) if cone else i*2.4+rng.randf_range(-.35,.35)
		var distance := reach*(lerpf(.88,.4,step) if cone else lerpf(.34,.85,step))
		var pos := Vector3(sin(angle),0.,cos(angle))*distance
		var size := minf(1. if adult else .45,reach*.103)*rng.randf_range(.76,1.23)
		var mode := (first+i)%3 if adult else first
		var delay := step*(.31 if cone else .42)
		var life: float = [.64,1.02,.52][mode]
		lifetime = maxf(lifetime,delay+life)
		surface.set_uv2(Vector2(delay,life))
		_vent(pos,mode,size,economy)
	mesh = surface.commit()
	surface = null
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/dragon_rupture.gdshader")
	material_override = mat
	extra_cull_margin = 2.

func _process(delta: float) -> void:
	sample(age+delta)

func sample(elapsed: float) -> void:
	age = elapsed
	if age >= lifetime:
		queue_free()
	else:
		material_override.set_shader_parameter("age",age)

func _vent(pos: Vector3, mode: int, size: float, economy: bool) -> void:
	var color: Color = COLORS[mode]
	# Flattened, forked incandescent seams.
	surface.set_color(Color(color,.05))
	for i in (4 if economy else 7):
		var dir := Vector3.BACK.rotated(Vector3.UP,rng.randf()*TAU)
		var side := dir.cross(Vector3.UP)
		var mid := pos+(dir*.57+side*rng.randf_range(-.21,.21))*size
		_strip(pos,mid,side*size*.14,side*size*.065)
		_strip(mid,mid+(dir*.59+side*.24)*size,side*size*.065,Vector3.ZERO)
	# Flame tongues, faceted lances of ice, or forked plasma arcs.
	surface.set_color(Color(color,.3+.3*mode))
	for i in (3 if economy else 6):
		var dir := Vector3.BACK.rotated(Vector3.UP,i*2.4)
		var side := dir.cross(Vector3.UP)
		var length := size*(rng.randf_range(3.3,4.7) if i==0 else rng.randf_range(1.3,3.2))
		var base := pos+dir*size*.12
		var tip := pos+Vector3.UP*length+dir*size*(.16 if i==0 else .97)
		if mode==1:
			var shoulder := base.lerp(tip,.64)
			for j in 4:
				var a := dir.rotated(Vector3.UP,j*PI*.5)*size*.22
				var b := a.rotated(Vector3.UP,PI*.5)
				_triangle(base+a,base+b,shoulder+a)
				_triangle(base+b,shoulder+b,shoulder+a)
				_triangle(shoulder+a,shoulder+b,tip)
			continue
		var last := base
		for j in range(1,9):
			var t := j/8.
			var point := base.lerp(tip,t)
			var width := .095 if mode==2 else .46
			if mode==2:
				point += side*size*rng.randf_range(-.42,.42)
				if j==4:
					_strip(point,point+size*(dir+Vector3.UP),side*size*.05,Vector3.ZERO)
			else:
				point += side*size*.13*sin(t*7.)
			for axis in [side,dir]:
				_strip(last,point,axis*size*width*(1.125-t),axis*size*width*(1.-t))
			last = point

func _triangle(a: Vector3,b: Vector3,c: Vector3) -> void:
	surface.set_uv(Vector2(-1.,0.))
	surface.add_vertex(a)
	surface.set_uv(Vector2(1.,0.))
	surface.add_vertex(b)
	surface.set_uv(Vector2(0.,1.))
	surface.add_vertex(c)

func _strip(a: Vector3,b: Vector3,w: Vector3,v: Vector3) -> void:
	for point in [a-w,a+w,b-v,b-v,a+w,b+v]:
		surface.set_uv(Vector2(-1. if point==a-w or point==b-v else 1.,0.))
		surface.add_vertex(point)
