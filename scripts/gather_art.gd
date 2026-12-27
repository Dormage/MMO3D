extends "res://scripts/island_sanctums.gd"
## Build a single reusable vertex-coloured mesh per resource type.
func model(ore: bool, biome: String) -> ArrayMesh:
	st = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	rng.seed = 117
	if ore:
		_vein()
	else:
		_tree(biome)
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/gather_prop.gdshader")
	st.set_material(mat)
	st.index()
	return st.commit()

func _vein() -> void:
	for i in 9:
		var dir := ray(i*2.4)
		var height := 1.32 if i==0 else rng.randf_range(.45,.94)
		var foot := dir*(.0 if i==0 else .44)-UP*.16
		var axis := (UP+dir*.32).normalized()
		var base := foot+axis*(height*.64)
		var end := foot+axis*height
		var width := .46 if i==0 else .32
		shaft(foot,base,width,width*.88,Color("3b3b50"),0,6)
		shaft(base,end,width*.89,width*.42,Color("65637a"),0,6)
		shaft(end,end+axis*.14,width*.42,.015,Color("868ba3"),0,6)
		for j in 3:
			var edge := ray(j*TAU/3+i)
			var seam := base+edge*width*.84
			shaft(foot+edge*width*.9,seam,.012,.038,Color("ff682e"),1.4,4)
			shaft(seam,end+edge*width*.38,.038,.014,Color("ffb446"),1.6,4)
	for i in 5:
		var dir := ray(i*TAU/5)
		var foot := dir*.49+UP*.37
		var tip := foot+dir*.22+UP*rng.randf_range(.3,.72)
		shaft(foot,tip,.11,.082,Color("e35423"),.85,5)
		shaft(tip,tip+UP*.17+dir*.06,.082,.002,Color("ffe17a"),1.3,5)

func _tree(biome: String) -> void:
	if biome == "sobioor":
		_ash_acacia()
		return
	var bark := Color("75412e")
	var crown := Color("e58b32")
	if biome=="wetlands":
		crown = Color("98bd37")
	elif biome=="graveyard":
		_blood_willow()
		return
	shaft(-UP*.22,UP*1.65,.28,.16,bark,0,9)
	shaft(UP*1.65,UP*2.79+X*.12,.17,.08,bark)
	for i in 7:
		var dir := ray(i*TAU/7)
		shaft(UP*.43,dir*.66-UP*.04,.15,.035,bark.darkened(.2))
		var limb := UP*(1.8+i*.12)+dir*.77
		shaft(UP*(1.12+i*.14),limb,.12,.065,bark)
		shaft(limb,limb+dir*.19+UP*.55,.07,.025,bark)
		_tuft(limb+UP*.55,crown.darkened(.27-i*.04),.76)
	_tuft(UP*3.24,crown.lightened(.11),1.04)
	# Brass forester's bands, above the axe notch.
	for y in [1.01,1.13]:
		shaft(UP*y,UP*(y+.047),.222,.222,Color("ffba60"),.45,9)


# Keep the forester's bands and the open trunk at axe height. Pendulous
# sprays and luminous seed pods distinguish harvest trees from dead thorns.
func _blood_willow() -> void:
	var wood := Color("655265")
	var fork := UP*1.52-X*.094
	shaft(-UP*.21,fork,.312,.17,wood,0,9)
	shaft(fork,UP*2.52+X*.21,.19,.099,wood)
	for y in [1.01,1.13]:
		var band: Vector3 = UP*y-X*.068
		shaft(band,band+UP*.052,.245,.242,Color("ffba60"),.45,9)
	for i in 8:
		var dir := ray(i*2.4)
		shaft(UP*.48,dir*.68-UP*.066,.147,.027,wood.darkened(.22))
		var mid := fork+dir*.54+UP*(.24+i*.126)
		var tip := mid+dir*rng.randf_range(.37,.84)+UP*rng.randf_range(.41,.72)
		shaft(fork+UP*i*.086,mid,.142,.082,wood)
		shaft(mid,tip,.091,.029,wood.lightened(.09))
		var tint := Color("762441").lerp(Color("b83c45"),i*.121)
		_tuft(tip,tint,.528)
		for j in 6:
			var out := ray(j*TAU/6.)
			var a := tip+out*.27
			var b := a+out*.295-UP*.31
			var side := out.cross(UP)
			var end := b+out*.09-UP*rng.randf_range(.22,.83)
			tri(a,b+side*.143,b-side*.143,tint)
			tri(b+side*.143,end,b-side*.143,tint.lightened(.14))
		if i%2==0:
			var pod := tip-dir*.195-UP*.64
			shaft(tip,pod,.021,.014,wood)
			shaft(pod,pod-UP*.146,.018,.112,Color("f99941"),.8,5)
			shaft(pod-UP*.146,pod-UP*.33,.112,.009,Color("ffa857"),1.18,5)
	_tuft(UP*3.085+X*.21,Color("b8424c"),.674)


func _tuft(center: Vector3, color: Color, size: float) -> void:
	var rim := center+UP*.07
	shaft(center-UP*.46*size,rim,.29*size,size,color.darkened(.37),0,8)
	shaft(rim,rim+UP*.44*size,size,.72*size,color,0,8)
	shaft(rim+UP*.44*size,rim+UP*.78*size,.72*size,.16,color.lightened(.12),0,8)
	for i in 7:
		var a := rim+ray(i*.897)*size*.9
		shaft(a,a+UP*.23+ray(i*.897)*.14,.13,.01,color.lightened(.22),0,4)

const LEAVES := {"wetlands":"98bd37","graveyard":"a83a46","sobioor":"d8742a"}

## Solid bits thrown off by a blow: rock, wood or leaves.
static func chips(parent: Node3D, at: Vector3, toward: Vector3, kind: String, count: int, color: Color, force := 1.) -> void:
	if not Controls.options.particles or count <= 0:
		return
	var fx := CPUParticles3D.new()
	fx.one_shot = true
	fx.explosiveness = 1.
	fx.amount = count
	fx.randomness = 1.
	fx.particle_flag_align_y = kind in ["rock","wood"]
	fx.angle_min = -180
	fx.angle_max = 180
	fx.scale_amount_min = .45
	fx.scale_amount_max = 1.25
	fx.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	fx.direction = (toward+Vector3.UP*.75).normalized()
	fx.gravity = Vector3.DOWN*11.
	var shape: PrimitiveMesh
	match kind:
		"rock":
			shape = PrismMesh.new()
			shape.size = Vector3(.075,.06,.05)
			fx.lifetime = .6
			fx.spread = 42
			fx.initial_velocity_min = 1.4*force
			fx.initial_velocity_max = 3.8*force
			fx.angular_velocity_min = -620
			fx.angular_velocity_max = 620
		"wood":
			shape = BoxMesh.new()
			shape.size = Vector3(.055,.125,.024)
			fx.lifetime = .72
			fx.spread = 36
			fx.initial_velocity_min = 1.5*force
			fx.initial_velocity_max = 3.6*force
			fx.damping_min = .4
			fx.damping_max = 1.6
			fx.angular_velocity_min = -760
			fx.angular_velocity_max = 760
		"leaf":
			shape = QuadMesh.new()
			shape.size = Vector2(.11,.075)
			fx.lifetime = 1.7
			fx.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
			fx.emission_sphere_radius = 1.*force
			fx.explosiveness = .72
			fx.direction = Vector3.DOWN
			fx.spread = 80
			fx.gravity = Vector3.DOWN*1.5
			fx.initial_velocity_min = .2
			fx.initial_velocity_max = .9*force
			fx.angular_velocity_min = -230
			fx.angular_velocity_max = 230
		"dust":
			shape = QuadMesh.new()
			shape.size = Vector2(.8,.8)
			fx.lifetime = .85
			fx.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
			fx.emission_sphere_radius = .55*force
			fx.direction = Vector3.UP
			fx.spread = 88
			fx.gravity = Vector3.UP*.3
			fx.initial_velocity_min = .5
			fx.initial_velocity_max = 1.7
			fx.damping_min = 1.6
			fx.damping_max = 2.6
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mat.vertex_color_use_as_albedo = true
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	if kind == "dust":
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
		mat.particles_anim_h_frames = 1
		mat.particles_anim_v_frames = 1
		mat.albedo_texture = _soft()
	shape.material = mat
	fx.mesh = shape
	var shades := Gradient.new()
	shades.set_color(0,Color.WHITE)
	shades.set_color(1,Color(.62,.6,.66))
	fx.color_initial_ramp = shades
	if kind == "dust":
		var fading := Gradient.new()
		fading.set_color(0,Color(1,1,1,.5))
		fading.set_color(1,Color(1,1,1,0))
		fx.color_ramp = fading
	else:
		var size := Curve.new()
		size.add_point(Vector2(0,1))
		size.add_point(Vector2(.75,1))
		size.add_point(Vector2(1,0))
		fx.scale_amount_curve = size
	parent.add_child(fx)
	fx.global_position = at
	fx.finished.connect(fx.queue_free)
	fx.restart()

static var _puff: GradientTexture2D
static func _soft() -> GradientTexture2D:
	if not _puff:
		_puff = GradientTexture2D.new()
		_puff.fill = GradientTexture2D.FILL_RADIAL
		_puff.fill_from = Vector2(.5,.5)
		_puff.fill_to = Vector2(1,.5)
		_puff.gradient = Gradient.new()
		_puff.gradient.set_color(0,Color.WHITE)
		_puff.gradient.set_color(1,Color(1,1,1,0))
	return _puff

# Wind-bent ash acacia, with a flat crown and luminous resin pods.
func _ash_acacia() -> void:
	var bark := Color("502e31")
	var fork := UP*1.56-X*.16
	shaft(-UP*.24,fork,.32,.19,bark,0,9)
	shaft(fork,UP*2.35+X*.45,.2,.11,bark)
	for i in 7:
		var dir := ray(i*TAU/7)
		shaft(UP*.46,dir*.73-UP*.06,.135,.027,bark)
		var elbow := fork+dir*.59+UP*(.22+.12*i)
		var tip := elbow+dir*.62+UP*.51+X*.4
		shaft(fork,elbow,.125,.082,bark)
		shaft(elbow,tip,.095,.037,bark)
		shaft(elbow,elbow+dir*.4-UP*.09,.065,.002,Color("be7844"))
		var leaf := Color("b84923").lerp(Color("f3a332"),i/7.)
		shaft(tip-UP*.12,tip+UP*.09,.24,.89,leaf.darkened(.32),0,8)
		shaft(tip+UP*.09,tip+UP*.31,.89,.56,leaf,0,8)
		shaft(tip+UP*.31,tip+UP*.37,.56,.16,leaf.lightened(.12),0,8)
		var resin := tip+dir*.42
		shaft(resin+UP*.07,resin-UP*.26,.088,.012,Color("ff922f"),.85,5)
	for h: float in [1.01,1.14]:
		var band := fork*h/1.56
		shaft(band,band+UP*.052,.253,.251,Color("ffba60"),.45,9)
