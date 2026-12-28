extends Node3D
## A sword of fused crystals. +Y runs up the blade and +X is the cutting edge.
## `length` is measured from the grip to the tip.
const GHOSTS := 5
const GAP := .024 # Seconds between two silhouettes.
var ink := ShaderMaterial.new()
var body := MeshInstance3D.new()
var trail: Node3D
var ghosts: Array[MeshInstance3D] = []
var length := 2.
var _path := [] # Recent [clock, transform] pairs.
var _last := 0.

func setup(long: float, wide: float, thick: float, tone: Color, edge: Color) -> void:
	length = long
	ink.shader = preload("res://shaders/crystal_blade.gdshader")
	body.mesh = _forge(long,wide,thick)
	body.material_override = ink
	add_child(body)
	for i in GHOSTS:
		var ghost := MeshInstance3D.new()
		ghost.mesh = body.mesh
		var mat := ShaderMaterial.new()
		mat.shader = preload("res://shaders/blade_ghost.gdshader")
		mat.set_shader_parameter("tone",tone)
		mat.set_shader_parameter("edge",edge)
		ghost.material_override = mat
		ghost.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		ghosts.append(ghost)
		add_child(ghost)
	# The very same swept cut the players' weapons leave.
	# Loaded late because it names an autoload, which tools and tests register last.
	trail = load("res://scripts/weapon_trail.gd").new()
	add_child(trail)
	trail.setup(body,long,tone,4)
	trail.set_paint(tone)
	hide()

## `cut` runs 0..1 over the swing and is negative outside it.
func pose(at: Transform3D, form: float, melt: float, clock: float, cut: float) -> void:
	visible = form > .001 and melt < .999
	if not visible:
		stop()
		return
	body.transform = at
	ink.set_shader_parameter("form",form)
	ink.set_shader_parameter("melt",melt)
	ink.set_shader_parameter("clock",clock)
	var live := cut >= 0. and cut <= 1.
	ink.set_shader_parameter("heat",sin(PI*clampf(cut,0.,1.)) if live else 0.)
	if live and _path.is_empty():
		trail.set_active(true)
		_last = clock
	if live:
		_path.append([clock,at])
		trail.sample_swing(lerpf(.12,.9,cut),clock-_last)
		_last = clock
	elif not _path.is_empty():
		stop()
	for i in GHOSTS:
		var ghost := ghosts[i]
		var when := clock-GAP*(i+1)
		var power := .62*(1.-float(i)/GHOSTS)*sin(PI*pow(clampf(cut,0.,1.),.8))
		ghost.visible = live and _path.size() > 1 and when >= _path[0][0] and power > .02
		if ghost.visible:
			ghost.transform = _at(when)
			ghost.material_override.set_shader_parameter("power",power)

func stop() -> void:
	_path.clear()
	trail.set_active(false)
	for ghost in ghosts:
		ghost.hide()

func _at(when: float) -> Transform3D:
	for i in range(_path.size()-1,0,-1):
		if _path[i-1][0] <= when:
			var span: float = _path[i][0]-_path[i-1][0]
			return _path[i-1][1].interpolate_with(_path[i][1],clampf((when-_path[i-1][0])/maxf(span,.0001),0.,1.))
	return _path[0][1]

## A long faceted blade, smaller crystals grown onto its base and edges, a gold
## collar, a dark grip and a crystal pommel.
static func _forge(long: float, wide: float, thick: float) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var base := .2
	_spire(st,Vector3(0,base,0),Vector3(wide*.10,long,0),wide,thick,.70,long)
	_spire(st,Vector3(-wide*.25,base,thick*.3),Vector3(-wide*.62,long*.60,thick*.2),wide*.55,thick*.8,.55,long)
	_spire(st,Vector3(wide*.25,base,-thick*.3),Vector3(wide*.92,long*.74,-thick*.1),wide*.5,thick*.8,.6,long)
	for i in 3:
		# Teeth along both edges.
		var y := long*(.30+.15*i)
		_spire(st,Vector3(wide*.25,y-.1,0),Vector3(wide*(1.25-.12*i),y+.24,0),wide*.26,thick*.55,.45,long)
		_spire(st,Vector3(-wide*.2,y,0),Vector3(-wide*(1.02-.12*i),y+.27,0),wide*.24,thick*.5,.45,long)
	for side in [-1.,1.]:
		_spire(st,Vector3(0,base-.02,0),Vector3(side*wide*1.75,base+.20,0),.10,.10,.4,long)
		_spire(st,Vector3(side*wide*.3,base,0),Vector3(side*wide*1.15,base+.40,0),.10,.10,.45,long)
	_spire(st,Vector3(0,-.42,0),Vector3(0,-.70,0),.10,.10,.35,long)
	for ring in [[-.42,.05],[.13,.075],[.21,.10]]:
		_spire(st,Vector3(0,ring[0]-.05,0),Vector3(0,ring[0]+.05,0),ring[1],ring[1],.5,long,1.)
	_spire(st,Vector3(0,-.46,0),Vector3(0,.24,0),.042,.042,.5,long,1.)
	return st.commit()

## Six-sided crystal from `a` to `b`, widest at `belly`, with a flat ridge front and back.
static func _spire(st: SurfaceTool, a: Vector3, b: Vector3, wide: float, thick: float, belly: float, long: float, metal := 0.) -> void:
	var y := (b-a).normalized()
	var x := y.cross(Vector3.BACK).normalized()
	var z := x.cross(y)
	var rows := []
	for part in [[.02,.62],[belly,1.]]:
		var ring: Array[Vector3] = []
		for i in 6:
			var t := i*TAU/6.
			ring.append(a.lerp(b,part[0])+(x*cos(t)*wide+z*sin(t)*thick)*part[1])
		rows.append(ring)
	var middle := (a+b)*.5
	for i in 6:
		var j := (i+1)%6
		var shade: float = [.95,.45,.7,.25,.85,.55][i]
		_face(st,[rows[0][i],rows[0][j],rows[1][j]],middle,shade*.8,long,metal)
		_face(st,[rows[0][i],rows[1][j],rows[1][i]],middle,shade*.8,long,metal)
		_face(st,[rows[1][i],rows[1][j],b],middle,minf(1.,shade+.15),long,metal)
		_face(st,[rows[0][j],rows[0][i],a],middle,shade*.5,long,metal)

static func _face(st: SurfaceTool, points: Array, middle: Vector3, shade: float, long: float, metal: float) -> void:
	var n: Vector3 = (points[2]-points[0]).cross(points[1]-points[0]).normalized()
	if n.dot((points[0]+points[1]+points[2])/3.-middle) < 0.:
		n = -n
		points = [points[0],points[2],points[1]]
	for v: Vector3 in points:
		st.set_normal(n)
		st.set_color(Color(shade,metal,0))
		st.set_uv(Vector2(v.x,v.y/long))
		st.add_vertex(v)
