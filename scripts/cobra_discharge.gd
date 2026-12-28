extends "res://scripts/golem_impact.gd"
## What the Opal Cobra's charged bite leaves behind: lightning that forks over the
## ground the way the first golem's crack does, branch upon branch. It follows the
## terrain, keeps its own clock and is purely visual.
const LIFE := 1.5
const REACH := 2.5
var span := LIFE    # Seconds until it has faded.
var spread := .26   # Seconds until it has reached its full size.
var curl := 0.      # How far each branch bends over its length, in radians.

func setup(owner_actor: Node3D) -> void:
	actor = owner_actor
	top_level = true
	crack = MeshInstance3D.new()
	ink = ShaderMaterial.new()
	ink.shader = preload("res://shaders/floor_current.gdshader")
	crack.material_override = ink
	crack.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(crack)
	hide()
	set_process(false)

func paint(tone: Color, edge: Color) -> void:
	ink.set_shader_parameter("tone",tone)
	ink.set_shader_parameter("edge",edge)

func go(point: Vector3, heading: float) -> void:
	super(point,heading)
	life = span

func _draw_state() -> void:
	ink.set_shader_parameter("front",1.1*(1.-pow(1.-clampf(clock/spread,0.,1.),2.)))
	ink.set_shader_parameter("power",1.-smoothstep(span*.3,span,clock))
	ink.set_shader_parameter("clock",clock)

func _split() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_custom_format(0,SurfaceTool.CUSTOM_RGBA_FLOAT)
	for i in 7:
		_fork(st,Vector3.ZERO,PI/2.+i*TAU/7.+.3*(_chance(i,2.)-.5),REACH*(.72+.28*_chance(i,3.)),.115,0.,0,i+1.)
	return st.commit()

## One jagged branch, and smaller copies of itself growing off both sides.
func _fork(st: SurfaceTool, from: Vector3, angle: float, length: float, width: float, begun: float, level: int, salt: float) -> void:
	var steps := maxi(3,ceili(length/.17))
	var points: Array[Vector3] = [from]
	var at := from
	for i in steps:
		var turn := angle+curl*(1. if fposmod(salt,2.) < 1. else -1.)*pow(float(i)/steps,1.5)+(.8 if i%2 else -.8)*(.25+.75*_chance(i,salt))
		at += Vector3(cos(turn),0,sin(turn))*length/steps*1.2
		points.append(at)
	for i in points.size():
		# Only the finest twigs trust their parent's height.
		if level < 2:
			var low := _on_ground(Vector3(points[i].x,from.y,points[i].z))
			points[i].y = low.y-.05
		else:
			points[i].y = from.y
	var rows := []
	for i in points.size():
		var way := points[mini(i+1,points.size()-1)]-points[maxi(i-1,0)]
		var side := way.normalized().cross(Vector3.UP)
		rows.append([points[i]+Vector3.UP*(.06+.006*level),side*width*(1.-.8*float(i)/steps),(begun+length*i/steps)/REACH])
	for i in steps:
		for corner in [[0,-1.],[1,-1.],[0,1.],[0,1.],[1,-1.],[1,1.]]:
			var row: Array = rows[i+corner[0]]
			var push: Vector3 = row[1]*corner[1]
			st.set_color(Color(level*.5,0,0))
			st.set_uv(Vector2(corner[1],row[2]))
			st.set_custom(0,Color(push.x,push.y,push.z,salt))
			st.add_vertex(row[0])
	if level == 2:
		return
	for i in range(2 if level == 0 else 1,steps,2):
		var bend := (1. if (i/2)%2 else -1.)*(.65+.45*_chance(i,salt+4.))
		var left := 1.-float(i)/steps
		_fork(st,points[i],angle+bend,length*(.16+.42*left),width*.62,begun+length*i/steps,level+1,salt*3.1+i)
