extends RefCounted
## Eclipse Court wears one of three settings. The model and the walkable floor never change.
## Solid props keep to the strips beside the walls that the server already closes to walking.
const STONE := preload("res://shaders/court_stone.gdshader")
const GROWTH := preload("res://shaders/court_growth.gdshader")
const MOONLIT := 0
const OVERGROWN := 1
const SUNKEN := 2
## The court's meshes sit on their own light layer: their firelight is in the stone shader,
## which leaves the few lights allowed per mesh to spells.
const COURT_LAYER := 1<<9
const LOOKS := [
	{"tint":Color("c3cfe6"),"flame":Color("4a90f0"),"fire":Color("2f7dff"),"heart":Color("8fd4ff"),
		"growth":Color("8d9db8"),"cover":.3,"polish":.75,"sun":Color("a4c0f4"),"power":.6,
		"air":Color("63769f"),"fill":.9,"mote":Color(.45,.75,1.0,.75)},
	{"tint":Color("dedccf"),"flame":Color("ff9a42"),"fire":Color("ff6921"),"heart":Color("ffca52"),
		"growth":Color("414c27"),"cover":.72,"polish":.1,"sun":Color("ffeccb"),"power":.72,
		"air":Color("868c8c"),"fill":.8,"mote":Color(.85,1.0,.45,.6)},
	{"tint":Color("e8d0ac"),"flame":Color("ff8a35"),"fire":Color("ff5a1a"),"heart":Color("ffd062"),
		"growth":Color("a18863"),"cover":.9,"ripple":1.0,"polish":0.0,"sun":Color("ffe0b8"),"power":.72,
		"air":Color("8a7f7c"),"fill":.8,"mote":Color(1.0,.82,.5,.45)},
]
var look: Dictionary
var court: Node3D
var stone: Texture2D
var relief: Texture2D
var rng := RandomNumberGenerator.new()

## Both fighters and every spectator receive the same start and names, so they all see the same setting.
static func choose(data: Dictionary) -> int:
	return rand_from_seed(int(data.start)*1000003+int(data.a)*8191+int(data.b))[0]%LOOKS.size()

func dress(target: Node3D, setting: int) -> void:
	court = target
	look = LOOKS[setting]
	stone = load("res://assets/worlds/arena/court_stone.png")
	relief = load("res://assets/worlds/arena/court_stone_n.png")
	rng.seed = 67+setting
	var made := {}
	for mesh: MeshInstance3D in court.find_children("*","MeshInstance3D",true,false):
		mesh.layers = COURT_LAYER
		var paving := mesh.name.begins_with("Pavement")
		for i in mesh.mesh.get_surface_count():
			var source := mesh.mesh.surface_get_material(i) as BaseMaterial3D
			var key := [source,paving]
			if not made.has(key):
				made[key] = _material(source,paving)
			mesh.set_surface_override_material(i,made[key])
	for side in [-1,1]:
		_light(Vector3(0,2.4,side*21.5),Color("49cdff") if side<0 else Color("ff5530"),7.0)
		for t in [-1,1]:
			for point in [Vector3(t*10.8,2.65,side*24),Vector3(t*24,2.65,side*8),Vector3(t*22.2,5.6,side*22.2)]:
				_light(point,look.flame,5.5)
	match setting:
		OVERGROWN:
			_ivy()
			_grass()
		SUNKEN:
			_drifts()
			_urns()
			_banners()
	_motes()

func _material(source: BaseMaterial3D, paving: bool) -> Material:
	var kind := source.resource_name.get_slice(".",0)
	if kind in ["Fire","Heart"]:
		var glow := source.duplicate() as BaseMaterial3D
		glow.albedo_color = look.fire if kind=="Fire" else look.heart
		glow.emission = glow.albedo_color
		glow.emission_energy_multiplier = 1.1
		return glow
	if kind in ["Witchlight","Sunstone"]:
		return source
	var made := ShaderMaterial.new()
	made.shader = STONE
	made.set_shader_parameter("stone",stone)
	made.set_shader_parameter("relief",relief)
	made.set_shader_parameter("paving",paving and kind!="Mortar")
	made.set_shader_parameter("flame",look.flame)
	made.set_shader_parameter("growth",look.growth)
	made.set_shader_parameter("cover",look.cover)
	made.set_shader_parameter("ripple",look.get("ripple",0.0))
	made.set_shader_parameter("polish",look.polish)
	var plain := kind in ["Old gold","Star brass","Gunmetal","Vermilion","Peacock"]
	made.set_shader_parameter("tint",Color.WHITE if plain else look.tint)
	# The model's flat violet greys down so that each setting's light can colour it
	var grey := source.albedo_color.get_luminance()
	made.set_shader_parameter("base",source.albedo_color if plain else source.albedo_color.lerp(Color(grey,grey,grey),.6))
	made.set_shader_parameter("metal",source.metallic if plain else 0.0)
	return made

func _light(pos: Vector3, color: Color, radius: float) -> void:
	var light := OmniLight3D.new()
	light.position = pos
	light.light_color = color
	light.light_energy = 3.2
	light.omni_range = radius
	light.light_cull_mask = 0xFFFFF & ~COURT_LAYER
	court.add_child(light)

## Every upright face a plant or a drift can lean on: foot, direction along it, normal, length, height.
func _faces() -> Array:
	var out := []
	for side in [-1.0,1.0]:
		for t in [-1.0,1.0]:
			out.append([Vector3(t*12.3,0,side*25.09),Vector3.RIGHT,Vector3(0,0,-side),12.4,3.8,.0])
			var slant := Vector3(side,0,-t).normalized()
			var inward := Vector3(-side,0,-t).normalized()
			out.append([Vector3(side*22.2,0,t*22.2)+inward*.71,slant,inward,9.0,4.35,.0])
			var angle: float = side*t*.56
			var run := Vector3(sin(angle),0,cos(angle))
			for face in [-1.0,1.0]:
				var normal: Vector3 = Vector3(run.z,0,-run.x)*face
				out.append([Vector3(side*13,0,t*6)+normal*.58,run,normal,5.4,2.38,1.0])
		out.append([Vector3(side*25.09,0,0),Vector3.BACK,Vector3(-side,0,0),34.0,3.8,.0])
		for face in [-1.0,1.0]:
			out.append([Vector3(0,0,side*13+face*.58),Vector3.RIGHT,Vector3(0,0,face),5.8,2.38,1.0])
	return out

func _scatter(mesh: Mesh, places: Array, tones: Array, sway := .05, shadow := false) -> void:
	var many := MultiMesh.new()
	many.transform_format = MultiMesh.TRANSFORM_3D
	many.use_colors = true
	many.mesh = mesh
	many.instance_count = places.size()
	for i in places.size():
		many.set_instance_transform(i,places[i])
		many.set_instance_color(i,tones[i])
	var node := MultiMeshInstance3D.new()
	node.multimesh = many
	var look_of := ShaderMaterial.new()
	look_of.shader = GROWTH
	look_of.set_shader_parameter("sway",sway)
	node.material_override = look_of
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	court.add_child(node)

func _blades(points: PackedVector3Array, sway: PackedFloat32Array) -> ArrayMesh:
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in points.size():
		tool.set_color(Color(1,1,1,sway[i]))
		tool.add_vertex(points[i])
	tool.generate_normals()
	return tool.commit()

func _leaf() -> ArrayMesh:
	var a := Vector3(0,.5,0)
	var b := Vector3(-.42,.1,.1)
	var c := Vector3(0,-.55,.04)
	var d := Vector3(.42,.1,.1)
	return _blades([a,b,c,a,c,d],[.2,.6,1.0,.2,1.0,.6])

func _ivy() -> void:
	var places := []
	var tones := []
	for wall in _faces():
		var low: bool = wall[5]>0.0
		for vine in int(wall[3]*(.55 if low else .8)):
			var at: float = rng.randf_range(-.5,.5)*wall[3]
			var drop: float = rng.randf_range(.35,1.0)*wall[4]
			var spread := rng.randf_range(.25,.6)
			var tone := Color("3f6b22").lerp(Color("7c9a35"),rng.randf())
			# Over the coping first, then hanging down the face
			for k in int(drop*(13.0 if low else 16.0)):
				var fall := rng.randf()
				var top: bool = k%4==0
				var height: float = wall[4]+.03 if top else wall[4]*1.0-fall*fall*drop
				var out: float = -rng.randf_range(.0,.75) if top else .05+rng.randf()*.11
				var pos: Vector3 = wall[0]+wall[1]*(at+rng.randfn()*spread*(1.0-fall*.6))+wall[2]*out
				pos.y = height
				var turn := Basis(Vector3(wall[2]).cross(Vector3.UP).normalized()*-1.0,Vector3.UP,wall[2])
				if top:
					turn = turn*Basis(Vector3.RIGHT,-1.35)
				turn = turn*Basis(Vector3.BACK,rng.randf_range(-.9,.9))*Basis(Vector3.RIGHT,rng.randf_range(-.6,.3))
				places.append(Transform3D(turn.scaled(Vector3.ONE*rng.randf_range(.2,.4)),pos))
				tones.append(tone.darkened(rng.randf()*.35))
	_scatter(_leaf(),places,tones,.035)

func _grass() -> void:
	var points := PackedVector3Array()
	var sway := PackedFloat32Array()
	for i in 9:
		var a := i*TAU/9.0+rng.randf()*.5
		var foot := Vector3(cos(a),0,sin(a))*rng.randf_range(.02,.12)
		var side := Vector3(-sin(a),0,cos(a))*.028
		var tip := foot*2.6+Vector3(0,rng.randf_range(.22,.42),0)
		points.append_array([foot-side,foot+side,tip])
		sway.append_array([0,0,1])
	var tuft := _blades(points,sway)
	var places := []
	var tones := []
	var petals := []
	var hues := []
	var plant := func(pos: Vector3, size: float) -> void:
		places.append(Transform3D(Basis(Vector3.UP,rng.randf()*TAU).scaled(Vector3.ONE*size),pos))
		tones.append(Color("4d7327").lerp(Color("a0a044"),rng.randf()*.7))
		if rng.randf()<.17:
			var hue: Color = [Color("f4e9c8"),Color("e8b83c"),Color("a883d8")][rng.randi()%3]
			for k in rng.randi_range(2,4):
				var bloom := pos+Vector3(rng.randfn()*.11,rng.randf_range(.2,.34)*size,rng.randfn()*.11)
				petals.append(Transform3D(Basis(Vector3.RIGHT,-1.2).rotated(Vector3.UP,rng.randf()*TAU).scaled(Vector3.ONE*.12),bloom))
				hues.append(hue)
	for wall in _faces():
		for i in int(wall[3]*3.4):
			var out := absf(rng.randfn())*.28+.06
			plant.call(wall[0]+wall[1]*rng.randf_range(-.52,.52)*wall[3]+wall[2]*out,rng.randf_range(.7,1.35))
	# Low tufts in the joints of the open floor, sparse enough to keep fighters easy to read
	for i in 150:
		var row := rng.randi_range(1,30)
		var pos := Vector3(rng.randf_range(-23,23),0,25.0-row*1.5625)
		if Vector2(pos.x,pos.z).length()>8.6 and absf(pos.x)+absf(pos.z)<41.0:
			plant.call(pos,rng.randf_range(.4,.75))
	_scatter(tuft,places,tones,.06)
	_scatter(_leaf(),petals,hues,.02)
	var fallen := []
	var autumn := []
	for i in 420:
		var a := rng.randf()*TAU
		var pos := Vector3(cos(a),0,sin(a))*24.0*sqrt(rng.randf())+Vector3(0,.045,0)
		fallen.append(Transform3D(Basis(Vector3.UP,rng.randf()*TAU)*Basis(Vector3.RIGHT,-1.5+rng.randf()*.25).scaled(Vector3.ONE*rng.randf_range(.12,.22)),pos))
		autumn.append(Color("6d7a2b").lerp(Color("b8682a"),rng.randf()))
	_scatter(_leaf(),fallen,autumn,0.0)

func _stone_like(color: Color, cover := 0.0) -> ShaderMaterial:
	var made := ShaderMaterial.new()
	made.shader = STONE
	for pair in [["stone",stone],["relief",relief],["base",color],["flame",look.flame],["growth",look.growth],["cover",cover],["ripple",1.0]]:
		made.set_shader_parameter(pair[0],pair[1])
	return made

## Sand banked against the walls, inside the strip nobody can walk.
func _drifts() -> void:
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	var bump := FastNoiseLite.new()
	bump.frequency = .22
	for wall in _faces():
		var steps := int(wall[3]*2.5)
		var rows := []
		for i in steps+1:
			var u: float = float(i)/steps
			var foot: Vector3 = wall[0]+wall[1]*(u-.5)*wall[3]
			var swell: float = clampf(.55+bump.get_noise_2d(foot.x*1.7,foot.z*1.7)*1.7,.08,1.25)*minf(1.0,minf(u,1.0-u)*7.0)
			var line := []
			for k in 6:
				var v := k/5.0
				line.append(foot+wall[2]*(v*.56*(.7+swell*.3))+Vector3(0,swell*.62*(1.0-v)*(1.0-v*.55)+.004,0))
			rows.append(line)
		for i in steps:
			for k in 5:
				var quad := [rows[i][k],rows[i+1][k],rows[i+1][k+1],rows[i][k+1]]
				var flip: bool = (quad[1]-quad[0]).cross(quad[2]-quad[0]).y>0.0
				for n in ([0,2,1,0,3,2] if flip else [0,1,2,0,2,3]):
					tool.add_vertex(quad[n])
	tool.index()
	tool.generate_normals()
	var node := MeshInstance3D.new()
	node.mesh = tool.commit()
	node.material_override = _stone_like(look.growth,1.6)
	node.layers = COURT_LAYER
	court.add_child(node)

func _lathe(profile: Array) -> ArrayMesh:
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	const SIDES := 14
	for i in profile.size()-1:
		for k in SIDES:
			var ring := func(level: int, turn: int) -> Vector3:
				var a := turn*TAU/SIDES
				return Vector3(cos(a)*profile[level].x,profile[level].y,sin(a)*profile[level].x)
			var a: Vector3 = ring.call(i,k)
			var b: Vector3 = ring.call(i,k+1)
			var c: Vector3 = ring.call(i+1,k+1)
			var d: Vector3 = ring.call(i+1,k)
			for point in [a,b,c,a,c,d]:
				tool.add_vertex(point)
	tool.index()
	tool.generate_normals()
	return tool.commit()

## Where the jars stand and how wide they are; tests check them against the server's floor.
func jar_places() -> Array:
	var out := []
	for side in [-1,1]:
		for t in [-1,1]:
			out.append([Vector3(t*5.05,0,side*24.0),.42])
			out.append([Vector3(t*17.0,0,side*24.8),.27])
			out.append([Vector3(t*17.6,0,side*24.82),.22])
			out.append([Vector3(side*24.8,0,t*14.2),.27])
			out.append([Vector3(side*24.8,0,t*2.6),.25])
			out.append([Vector3(t*2.4,0,side*13.78),.2])
	return out

func _urns() -> void:
	var tall := _lathe([Vector2(.01,0),Vector2(.5,0),Vector2(.62,.12),Vector2(.95,.75),Vector2(1.0,1.15),Vector2(.8,1.7),Vector2(.46,2.0),Vector2(.42,2.25),Vector2(.62,2.42),Vector2(.6,2.5),Vector2(.4,2.44),Vector2(.32,2.1),Vector2(.01,2.0)])
	var squat := _lathe([Vector2(.01,0),Vector2(.6,0),Vector2(.95,.4),Vector2(1.0,.8),Vector2(.85,1.2),Vector2(.6,1.38),Vector2(.74,1.52),Vector2(.7,1.58),Vector2(.5,1.48),Vector2(.01,1.4)])
	var clays := [_stone_like(Color("a8552f"),.5),_stone_like(Color("c98a52"),.5),_stone_like(Color("6f3a2c"),.5)]
	for place in jar_places():
		var node := MeshInstance3D.new()
		node.mesh = tall if rng.randf()<.6 else squat
		node.material_override = clays[rng.randi()%3]
		node.layers = COURT_LAYER
		node.position = place[0]
		node.rotation = Vector3(0,rng.randf()*TAU,0)
		node.scale = Vector3.ONE*place[1]
		court.add_child(node)

## Long sun-bleached cloths on the outer walls.
func _banners() -> void:
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	const ROWS := 10
	const TRIM := .86
	var across := [-1.0,-TRIM,-.3,.3,TRIM,1.0]
	for i in ROWS:
		for k in across.size()-1:
			for corner in [[0,0],[1,0],[1,1],[0,0],[1,1],[0,1]]:
				var x: float = across[k+corner[0]]
				var v: float = float(i+corner[1])/ROWS
				var gilt: bool = k in [0,across.size()-2] or i==ROWS-2
				var tone := Color("d9a94e") if gilt else (Color("a5402b") if k!=2 else Color("bd5533"))
				tone = tone.lerp(Color("d3a764"),v*.35)
				tone.a = v*v
				tool.set_color(tone)
				# A swallowtail hem
				tool.add_vertex(Vector3(x*.62,-v*2.75-(absf(x)-.5)*.5*v,.05+sin(x*5.0+v*3.0)*.05*v))
	tool.generate_normals()
	var cloth := tool.commit()
	var rod := BoxMesh.new()
	rod.size = Vector3(1.55,.09,.09)
	var places := []
	for side in [-1.0,1.0]:
		for x in [-15.0,15.0]:
			places.append(Transform3D(Basis(Vector3.UP,0.0 if side<0 else PI),Vector3(x,3.45,side*25.0)))
		for z in [-13.2,-3.2,3.2,13.2]:
			places.append(Transform3D(Basis(Vector3.UP,PI*.5 if side<0 else -PI*.5),Vector3(side*25.0,3.45,z)))
	var white := []
	for place in places:
		white.append(Color.WHITE)
		var bar := MeshInstance3D.new()
		bar.mesh = rod
		bar.material_override = _stone_like(Color("6b4a2c"))
		bar.layers = COURT_LAYER
		bar.transform = place.translated_local(Vector3(0,.02,.05))
		court.add_child(bar)
	_scatter(cloth,places,white,.09)

func _motes() -> void:
	var dust := CPUParticles3D.new()
	dust.amount = 90
	dust.lifetime = 9.0
	dust.preprocess = 9.0
	dust.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	dust.emission_box_extents = Vector3(24,1.6,24)
	dust.position.y = 1.8
	dust.gravity = Vector3.ZERO
	dust.direction = Vector3(1,.25,.3)
	dust.spread = 40.0
	dust.initial_velocity_min = .08
	dust.initial_velocity_max = .4
	dust.scale_amount_min = .5
	var fade := Curve.new()
	fade.add_point(Vector2(0,0))
	fade.add_point(Vector2(.3,1))
	fade.add_point(Vector2(1,0))
	dust.scale_amount_curve = fade
	var bit := QuadMesh.new()
	bit.size = Vector2(.055,.055)
	var skin := StandardMaterial3D.new()
	skin.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	skin.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	skin.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	skin.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	skin.albedo_color = look.mote
	bit.material = skin
	dust.mesh = bit
	dust.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	court.add_child(dust)
