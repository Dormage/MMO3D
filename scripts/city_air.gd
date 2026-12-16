extends Node3D
const VAPOR := preload("res://assets/worlds/island/vapor.png")


func _ready() -> void:
	preload("res://scripts/black_market.gd").new().build(self)
	var sound := AudioStreamPlayer.new()
	sound.stream = preload("res://assets/worlds/ruins2/echoes.ogg")
	sound.volume_db = -16
	add_child(sound)
	sound.play()
	var rng := RandomNumberGenerator.new()
	rng.seed = 1524
	for bed in [Vector2(-111,-129),Vector2(-24,88),Vector2(-11,-13.6),Vector2(156,-88)]:
		_plant(bed,rng)
	var sites := [Vector2(0,0),Vector2(-11,-13),Vector2(4,26),Vector2(4,-82),
		Vector2(-111,-129),Vector2(-24,88),Vector2(156,-88),Vector2(169,-43),
		Vector2(-160,18),Vector2(42,-167),Vector2(156,93),Vector2(-94,107),
		Vector2(111,-133),Vector2(146,-161),Vector2(132,-140),Vector2(180,-157)]
	for site in sites:
		var y: float = get_parent()._ground_height(site.x,site.y)
		if not is_finite(y):
			continue
		var hot: bool = site.x>80 and site.y< -120
		var center := Vector3(site.x,y+0.38,site.y)
		var fog := MeshInstance3D.new()
		var plane := PlaneMesh.new()
		plane.size = Vector2(30,26)
		plane.subdivide_width = 10
		plane.subdivide_depth = 10
		var mist := ShaderMaterial.new()
		mist.shader = preload("res://shaders/island_vapor.gdshader")
		mist.set_shader_parameter("tint",Color("e96128" if hot else "abc7bc"))
		mist.set_shader_parameter("vapor",VAPOR)
		plane.material = mist
		fog.mesh = plane
		fog.position = center
		fog.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		fog.visibility_range_end = 48
		add_child(fog)
		var motes := MultiMeshInstance3D.new()
		var batch := MultiMesh.new()
		batch.transform_format = MultiMesh.TRANSFORM_3D
		batch.use_custom_data = true
		var quad := QuadMesh.new()
		var glow := ShaderMaterial.new()
		glow.shader = preload("res://shaders/sanctum_motes.gdshader")
		glow.set_shader_parameter("tint",Color("ff5314" if hot else "ffda84" if site.length()<60 else "79ffdc"))
		glow.set_shader_parameter("style",0.0 if hot else 1.0)
		quad.material = glow
		batch.mesh = quad
		batch.instance_count = 65 if hot else 24
		for i in batch.instance_count:
			batch.set_instance_transform(i,Transform3D(Basis.IDENTITY,Vector3(rng.randf_range(-10,10),0,rng.randf_range(-10,10))))
			batch.set_instance_custom_data(i,Color(rng.randf(),rng.randf(),rng.randf(),1))
		batch.custom_aabb = AABB(Vector3(-13,-1,-13),Vector3(26,6,26))
		motes.multimesh = batch
		motes.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		motes.visibility_range_end = 36
		motes.position = center
		add_child(motes)

# One small mesh per garden. Leave the approach clear on both sides.
func _plant(site: Vector2,rng: RandomNumberGenerator) -> void:
	var art := preload("res://scripts/island_sanctums.gd").new()
	art.st = SurfaceTool.new()
	art.st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var up := Vector3.UP
	var tint := Color("71e8ea") if site.y< -50 else Color("ffc967")
	var count := 0
	for i in 82:
		var angle := rng.randf_range(-1.04,1.04)+PI*(i%2)
		var offset := art.ray(angle)*rng.randf_range(4.35,6.2)
		var p := Vector3(site.x,0,site.y)+offset
		p.y = get_parent()._ground_height(p.x,p.z)-0.055
		if not p.is_finite():
			continue
		count+=1
		var size := rng.randf_range(0.33,0.84)
		for j in 9:
			var dir := art.ray(2.4*j+i)
			var tip := p+(dir*(0.39+j*0.06)+up*(1.15-j*0.1))*size
			var edge := dir.cross(up)*size*0.14
			var rib := p.lerp(tip,0.56)+up*size*0.18
			art.quad(p,rib+edge,tip,rib-edge,Color("346941").lerp(Color("92ad48"),j/10.0))
		if i%3==0:
			var bud := p+up*size*1.25
			art.shaft(p,bud,0.024,0.014,Color("48864a"),0,4)
			for j in 5:
				var petal := art.ray(j*TAU/5)
				var edge := petal.cross(up)*0.084
				art.tri(bud-edge,bud+petal*0.21+up*0.13,bud+edge,tint,0.56)
	if count==0:
		return
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/sanctum.gdshader")
	art.st.set_material(mat)
	art.st.index()
	var bed := MeshInstance3D.new()
	bed.mesh = art.st.commit()
	bed.visibility_range_end = 48
	bed.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(bed)
