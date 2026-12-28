extends Node3D
## What a golem's smash leaves behind: a glowing crack for the first golem, a
## burst of stones and crystals for the other two. The Vampire Countess's greatsword
## uses it too, with nothing but red crystals. Runs on its own clock, because
## it lasts longer than the swing. Purely visual; nothing here can be hit.
const CRACK_LIFE := 2.6
const STONE_LIFE := 1.9
const GRAVITY := 9.8
## Stone colours, crystal colours, shine.
const LOOKS := {
	"golem1":[["8a5a3e","a96542","6d4430"],[],0.],
	"golem2":[["d6c9b0","b3a7b8","8f86a0"],["8a28cc","c94cf5","ffb8fa"],0.],
	"golem3":[["1f5fd6","3d8dff","174aa8"],["0f8dff","2fb0ff","7fd6ff"],1.],
	"vampire_countess":[["8e0820","c30f2b","5e0616"],["d80f2c","f5203a","ff5560"],1.],
}
var actor
var stones: MultiMesh
var crystals: MultiMesh
var glints: MultiMesh
var crack: MeshInstance3D
var ink: ShaderMaterial
var clock := 0.
var life := 0.
var cut := 0. # Length of the cut the pieces fly out of, back towards the attacker.

func setup(owner_actor: Node3D) -> void:
	actor = owner_actor
	top_level = true
	var look: Array = LOOKS[actor.species]
	var many: bool = actor.species != "golem1"
	var ruby: bool = actor.species == "vampire_countess"
	cut = 1.4 if ruby else 0.
	stones = _batch(_crystal_mesh() if ruby else _stone_mesh(),44 if ruby else 24 if many else 14,_surface(look[2],false))
	if many:
		crystals = _batch(_crystal_mesh(),44 if ruby else 24,_surface(1.,true))
		var quad := QuadMesh.new()
		var glare := ShaderMaterial.new()
		glare.shader = preload("res://shaders/prismarch_glare.gdshader")
		glints = _batch(quad,10,glare)
	else:
		crack = MeshInstance3D.new()
		ink = ShaderMaterial.new()
		ink.shader = preload("res://shaders/ground_crack.gdshader")
		ink.set_shader_parameter("ember",Color("ff5a14"))
		ink.set_shader_parameter("hot",Color("ffd070"))
		crack.material_override = ink
		crack.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(crack)
	for i in stones.instance_count:
		stones.set_instance_color(i,Color(look[0][i%3]))
	if many:
		for i in crystals.instance_count:
			crystals.set_instance_color(i,Color(look[1][i%3]))
	hide()
	set_process(false)

func _surface(shine: float, clear: bool) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.vertex_color_is_srgb = true
	mat.roughness = lerpf(.85,.16,shine)
	mat.metallic = .35*shine
	mat.metallic_specular = lerpf(.3,.9,shine)
	if shine > 0.:
		mat.rim_enabled = true
		mat.rim = .8
		mat.rim_tint = .4
		mat.emission_enabled = true
		mat.emission = Color(LOOKS[actor.species][1 if clear else 0][0])
		mat.emission_energy_multiplier = .3 if clear else .22
	return mat

func _batch(shape: Mesh, count: int, mat: Material) -> MultiMesh:
	if shape is QuadMesh:
		shape.material = mat
	else:
		shape.surface_set_material(0,mat)
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.use_colors = true
	batch.mesh = shape
	batch.instance_count = count
	batch.custom_aabb = AABB(Vector3(-6,-2,-6),Vector3(12,8,12))
	var node := MultiMeshInstance3D.new()
	node.multimesh = batch
	if shape is QuadMesh:
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(node)
	return batch

static func _faceted(points: Array[Vector3], faces: Array) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for f in faces:
		var a := points[f[0]]
		var b := points[f[1]]
		var c := points[f[2]]
		# Godot's front faces wind clockwise.
		var n := (c-a).cross(b-a).normalized()
		if n.dot(a+b+c) < 0.:
			n = -n
			var d := b
			b = c
			c = d
		for v in [a,b,c]:
			st.set_normal(n)
			st.add_vertex(v)
	return st.commit()

static func _stone_mesh() -> ArrayMesh:
	var points: Array[Vector3] = [Vector3(.1,.8,0)]
	for ring in 2:
		for i in 5:
			var a := (i+ring*.5)*TAU/5.
			var wide := .85+.3*sin(i*4.1+ring*2.3)
			points.append(Vector3(cos(a)*wide,.38-.75*ring+.14*sin(i*2.7+ring),sin(a)*wide*.85))
	points.append(Vector3(-.08,-.75,.05))
	var faces := []
	for i in 5:
		var j := (i+1)%5
		faces.append_array([[0,1+i,1+j],[1+i,6+i,1+j],[1+j,6+i,6+j],[11,6+i,6+j]])
	return _faceted(points,faces)

static func _crystal_mesh() -> ArrayMesh:
	var points: Array[Vector3] = [Vector3(0,1.5,0),Vector3(0,-1.1,0)]
	for y in [.75,-.7]:
		for i in 5:
			points.append(Vector3(cos(i*TAU/5.)*.42,y,sin(i*TAU/5.)*.42))
	var faces := []
	for i in 5:
		var j := (i+1)%5
		faces.append_array([[0,2+i,2+j],[2+i,7+i,2+j],[2+j,7+i,7+j],[1,7+i,7+j]])
	return _faceted(points,faces)

func go(point: Vector3, heading: float) -> void:
	global_transform = Transform3D(Basis(Vector3.UP,heading),point)
	clock = 0.
	life = CRACK_LIFE if crack else STONE_LIFE
	if crack:
		crack.mesh = _split()
	show()
	set_process(true)
	_draw_state()

func _process(delta: float) -> void:
	clock += delta
	if clock >= life:
		hide()
		set_process(false)
		return
	_draw_state()

func _draw_state() -> void:
	if crack:
		ink.set_shader_parameter("front",1.-pow(1.-clampf(clock/.28,0.,1.),2.5))
		ink.set_shader_parameter("heat",pow(1.-clampf(clock/(CRACK_LIFE*.85),0.,1.),1.4))
		ink.set_shader_parameter("fade",1.-smoothstep(CRACK_LIFE*.62,CRACK_LIFE,clock))
	_throw(stones,0.)
	if crystals:
		_throw(crystals,3.7)

static func _chance(i: int, salt: float) -> float:
	return fposmod(sin(i*12.9898+salt*78.233)*4375.85,1.)

## One arc, one bounce, then it lies still and shrinks away.
func _throw(batch: MultiMesh, salt: float) -> void:
	var gems := batch == crystals
	var small := .72 if cut > 0. else 1.
	for i in batch.instance_count:
		var a := i*2.39996+salt
		var speed := .7+2.3*_chance(i,salt+1.)
		var up := 3.+3.6*_chance(i,salt+2.)
		var size := (.07+.10*_chance(i,salt+3.))*small
		if crack:
			# Only loosened chips here; the crack is the point.
			speed *= .55
			up *= .5
			size *= .85
		elif gems:
			size *= .95
		var first := 2.*up/GRAVITY
		var hop := up*.32
		var last := first+2.*hop/GRAVITY
		var t := minf(clock,last)
		var far := speed*minf(t,first)+speed*.4*maxf(0.,t-first)
		var high := up*t-.5*GRAVITY*t*t if t < first else hop*(t-first)-.5*GRAVITY*(t-first)*(t-first)
		var at := Vector3(cos(a),0,sin(a))*(.25+far)+Vector3.UP*(maxf(0.,high)+size*.6)+Vector3.FORWARD*cut*pow(_chance(i,salt+6.),2.)
		var axis := Vector3(sin(i*1.3),cos(i*2.1)*.6,sin(i*3.7+1.)).normalized()
		var spin := Basis(axis,t*(6.+9.*_chance(i,salt+4.))+i)
		var shrink := smoothstep(0.,.05,clock)*(1.-smoothstep(life*.72,minf(life,STONE_LIFE)*.98,clock))
		if crack:
			shrink = smoothstep(0.,.05,clock)*(1.-smoothstep(1.1,1.5,clock))
		batch.set_instance_transform(i,Transform3D(spin.scaled(Vector3.ONE*maxf(.0001,size*shrink)),at))
		if gems and i < glints.instance_count:
			# Facets catch the light in turn as they tumble.
			var wink := pow(maxf(0.,sin(clock*(9.+3.*_chance(i,8.))+i*1.9)),6.)*shrink
			glints.set_instance_transform(i,Transform3D(Basis.IDENTITY.scaled(Vector3.ONE*maxf(.0001,.75*wink)),at))
			glints.set_instance_color(i,Color(Color(LOOKS[actor.species][1][2]),.9*wink))

## Jagged split running on from the fists, with branches, laid over the terrain.
func _split() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_custom_format(0,SurfaceTool.CUSTOM_RGB_FLOAT)
	var spine := _branch(st,Vector3.ZERO,PI/2.,2.9,.17,1.,0.)
	_branch(st,Vector3.ZERO,-PI/2.-.25,.8,.12,2.,0.)
	for i in 6:
		var a: float = PI/2.+[-2.35,-1.35,-.72,.68,1.42,2.3][i]
		_branch(st,Vector3.ZERO,a,1.15+.6*_chance(i,5.),.10,3.+i,0.)
	for i in 5:
		# Twigs leave the main split on alternating sides.
		var from: Vector3 = spine[3+i*2]
		_branch(st,from,PI/2.+(.85 if i%2 else -.85),.75-.07*i,.07,20.+i,from.length())
	return st.commit()

func _branch(st: SurfaceTool, from: Vector3, angle: float, length: float, width: float, salt: float, begun: float) -> Array[Vector3]:
	var steps := maxi(4,ceili(length/.2))
	var points: Array[Vector3] = [from]
	var at := from
	for i in steps:
		var turn := angle+(.75 if i%2 else -.75)*(.35+.65*_chance(i,salt))
		at += Vector3(cos(turn),0,sin(turn))*length/steps*1.18
		points.append(at)
	var rows := []
	for i in points.size():
		var along := points[mini(i+1,points.size()-1)]-points[maxi(i-1,0)]
		var side := along.normalized().cross(Vector3.UP)
		var taper := 1.-pow(float(i)/steps,1.5)
		rows.append([_on_ground(points[i]),side*width*taper*(.75+.5*_chance(i,salt+9.)),(begun+length*i/steps)/2.9])
	for i in steps:
		for corner in [[0,-1.],[1,-1.],[0,1.],[0,1.],[1,-1.],[1,1.]]:
			var row: Array = rows[i+corner[0]]
			st.set_uv(Vector2(corner[1],row[2]))
			# The shader pushes each edge out along this as the crack opens.
			var push: Vector3 = row[1]*corner[1]
			st.set_custom(0,Color(push.x,push.y,push.z))
			st.add_vertex(row[0])
	return points

func _on_ground(point: Vector3) -> Vector3:
	var world := get_world_3d()
	if not world:
		return point+Vector3.UP*.05
	var above := to_global(point)
	var ray := PhysicsRayQueryParameters3D.create(above+Vector3.UP*1.2,above+Vector3.DOWN*1.2,actor.ground_mask)
	ray.exclude = [actor.get_rid()]
	var hit := world.direct_space_state.intersect_ray(ray)
	return to_local(hit.position if hit else above)+Vector3.UP*.05
