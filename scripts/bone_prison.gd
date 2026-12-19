extends "res://scripts/island_sanctums.gd"
## Ossivar's conjurations share the same gold settings and jade death mask.
const IVORY := Color("ffe6af")
const GILT := Color("eea04b")
const INK := Color("19122e")
const SOUL := Color("19ffd5")

func _begin() -> void:
	st = SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/ossivar_relic.gdshader")
	st.set_material(mat)

func _finish() -> ArrayMesh:
	st.index()
	return st.commit()

func _mask(p:Vector3, front:Vector3, k:float) -> void:
	var side := UP.cross(front)*k
	var up := UP*k
	var face := front*k
	shaft(p-up*.38,p+up*.28,.39*k,.57*k,Color("53ded6"),.44,10)
	shaft(p+up*.28,p+up*.55,.57*k,.28*k,Color("a7ffed"),.46,10)
	shaft(p-up*.38,p-up*.55,.38*k,.22*k,INK)
	for sign_ in [-1.,1.]:
		var x:Vector3 = side*sign_
		var eye := p+x*.222+face*.364
		shaft(eye-face*.19,eye+face*.103,k*.196,k*.176,INK,0,8)
		shaft(eye+face*.103,eye+face*.135,k*.072,k*.05,SOUL,3)
		shaft(p+up*.084+face*.52,p+x*.55+up*.34+face*.28,k*.062,k*.095,IVORY,.21)
		shaft(p+x*.38,p+x*.76+up*.43,k*.178,k*.11,GILT)
		shaft(p+x*.76+up*.43,p+x*.67+up*.88-face*.15,k*.11,0,IVORY,.36)
		for j in 3:
			var tooth := p+x*(.06+j*.126)+face*(.39-.03*j)-up*.24
			shaft(tooth,tooth-up*(.37+.082*j),.078*k,0,IVORY,.32,4)
	shaft(p+face*.49,p+face*.46-up*.267,.01*k,.09*k,INK,0,4)
	var crest := p+up*.38+face*.44
	shaft(crest-up*.19,crest,.002*k,.122*k,GILT,0,4)
	shaft(crest,crest+up*.45,.122*k,0,SOUL,1.,4)

func build_skull() -> ArrayMesh:
	_begin()
	_mask(Vector3.ZERO,Z,1.)
	return _finish()

# A vaulted pair of ribs per instance. The two feet sit on the rim and
# meet at a suspended keystone, leaving the space underneath readable.
func build_vault() -> ArrayMesh:
	_begin()
	for s in [-1.,1.]:
		var prev := Vector3(s*.5,0,0)
		for j in 7:
			var u := (j+1)/7.
			var tip := Vector3(s*.5*(1.-u*u),u,-.28*u*u)
			var width := .052-.023*u
			shaft(prev,tip,width+.004,width,IVORY,0,5)
			if j in [1,4]:
				shaft(prev,prev.lerp(tip,.27),width*1.41,width*1.32,GILT)
				shaft(prev,prev+Vector3(s*.08,.22,.11),.038,0,SOUL,1.,4)
			prev = tip
		shaft(prev,prev+Vector3(.18*s,.16,-.037),.05,0,IVORY)
		shaft(prev,prev+Vector3(s*.16,-.029,.013),.032,0,GILT)
	var key := Vector3(0,1,-.28)
	shaft(key-UP*.22,key,0,.088,SOUL,1.3,4)
	shaft(key,key+UP*.35,.088,0,SOUL,1.3,4)
	shaft(key-UP*.06,key,.063,.093,GILT,0,4)
	return _finish()

func build_cage() -> ArrayMesh:
	_begin()
	rng.seed = 832
	for i in 12:
		var arm := ray(i*TAU/12)
		var prev := arm*.54
		for j in 8:
			var t := (j+1)/8.0
			var tip := arm*(.54+.32*sin(t*PI)-.44*t*t)+UP*(2.06+.09*(i%2))*t
			var w := .095-.009*j
			shaft(prev,tip,w+.008,w,IVORY)
			if j==1 or j==5:
				shaft(prev,prev.lerp(tip,.31),w*1.34,w*1.4,GILT)
			prev = tip
		shaft(prev,prev+arm*.22+UP*.42,.067,0,SOUL,1.)
		var next := ray((i+1)*TAU/12)
		for h:float in [.22,1.87]:
			var a := arm*(.61 if h<1. else .4)+UP*h
			var b := next*(.61 if h<1. else .4)+UP*h
			shaft(a,b,.055,.055,INK)
			shaft(a+UP*.044,b+UP*.044,.021,.021,SOUL,1.4,4)
		if i%3==0:
			_mask(arm*.46+UP*1.93,arm,.265)
		for j in 2:
			var p := arm*rng.randf_range(.41,.78)+UP*(.08+j*.13)
			var span := ray(rng.randf_range(0,TAU))*.34+UP*rng.randf_range(-.12,.12)
			shaft(p-span,p+span,.061,.061,Color("d4b68f"))
			for side in [-1,1]:
				var end: Vector3 = p+span*side
				shaft(end-UP*.09,end+UP*.09,.093,.083,IVORY)
	return _finish()


static func show_on(actor: Node3D, trapped: bool, elapsed := -1.) -> void:
	var cage := actor.get_node_or_null("BonePrison") as MeshInstance3D
	if trapped and not cage:
		cage = MeshInstance3D.new()
		cage.name = "BonePrison"
		cage.mesh = new().build_cage()
		cage.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		actor.add_child(cage)
		cage.scale.y = .015
		if elapsed<0.:
			cage.create_tween().tween_method(_close.bind(cage),0.,.5,.5)
	if trapped and elapsed>=0.:
		_close(elapsed,cage)
	elif not trapped and cage:
		cage.name = "BreakingBones"
		_shatter(cage)
		var tween := cage.create_tween()
		tween.tween_property(cage,"scale",Vector3(1.47,.01,1.47),.24)
		tween.tween_callback(cage.queue_free)

# The rescue window opens half a second after the prisoner is selected.
static func _close(elapsed:float,cage:MeshInstance3D) -> void:
	var rise := smoothstep(0.,.38,elapsed)
	var lock := smoothstep(.29,.50,elapsed)
	cage.scale = Vector3(1.,.015+rise*1.07-.085*lock,1.)
	cage.rotation.y = (1.-lock)*.46

static func _shatter(cage: MeshInstance3D) -> void:
	var burst := MultiMeshInstance3D.new()
	var parts := MultiMesh.new()
	var shard := PrismMesh.new()
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.vertex_color_use_as_albedo = true
	shard.material = mat
	parts.mesh = shard
	parts.transform_format = MultiMesh.TRANSFORM_3D
	parts.use_colors = true
	parts.instance_count = 36
	for i in parts.instance_count:
		parts.set_instance_color(i,Color("fce5b5") if i%3 else Color("21ffd2"))
	burst.multimesh = parts
	burst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	burst.top_level = true
	cage.get_parent().add_child(burst)
	burst.global_position = cage.global_position
	var tween := burst.create_tween()
	tween.tween_method(func(t:float):
		for i in parts.instance_count:
			var dir := Vector3.RIGHT.rotated(Vector3.UP,i*2.4)
			var pos := dir*(.56+t*(1.3+.6*cos(i)))
			pos.y = maxf(.04,.3+(i%7)*.23+t*(3.+sin(i))-11.*t*t)
			var scale := .085*(1.-smoothstep(.26,.64,t))
			var basis := Basis(dir,t*13.+i).scaled_local(Vector3(scale,scale*3.,scale))
			parts.set_instance_transform(i,Transform3D(basis,pos))
	,0.,.64,.64)
	tween.tween_callback(burst.queue_free)
