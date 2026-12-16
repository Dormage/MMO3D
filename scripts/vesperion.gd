extends Node3D
## A single batch of wandering votive lights around the Keeper.
var motes := MultiMesh.new()
var clock := 0.0
var actor
var lantern := OmniLight3D.new()
var gold := Color(2.4,1.35,.32)

func _ready() -> void:
	actor = get_parent()
	var batch := MultiMeshInstance3D.new()
	var prism := SphereMesh.new()
	prism.radial_segments = 5
	prism.rings = 2
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.vertex_color_use_as_albedo = true
	prism.material = mat
	motes.mesh = prism
	motes.transform_format = MultiMesh.TRANSFORM_3D
	motes.use_colors = true
	motes.instance_count = 132
	batch.multimesh = motes
	batch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(batch)
	lantern.position = Vector3(0,3,1.2)
	lantern.omni_range = 6.0
	lantern.shadow_enabled = false
	add_child(lantern)

func _process(delta: float) -> void:
	visible = not actor._dead and not actor._model_sleeping
	if not visible:
		return
	clock += delta
	var furious: bool = actor.health*2 <= actor.base_health
	var tint := Color(2.6,.035,.16) if furious else Color(.11,1.95,1.68)
	lantern.light_color = tint
	lantern.light_energy = .58+.24*sin(clock*3)
	for i in motes.instance_count:
		var t := fposmod(clock*.17+i*.618034,1.0)
		var a := i*2.4+clock*(.74 if furious else .41)
		var radius := 2.45+.65*sin(i*7.1+t*TAU)
		var point := Vector3(cos(a)*radius,.14+t*7.8,sin(a)*radius)
		var size := Vector3(.057,.24,.057)*sin(t*PI)
		if i<36:
			a = TAU*i/36-clock*.46
			point = Vector3(cos(a)*2.3,.33+.17*sin(a*6+clock*2),sin(a)*2.3)
			size = Vector3(.095,.46 if i%3==0 else .19,.095)
		motes.set_instance_transform(i,Transform3D(Basis.from_scale(size),point))
		motes.set_instance_color(i,gold if i%4==0 else tint)
