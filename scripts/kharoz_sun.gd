extends Node3D
const GOLD := Color("ffaf2b")
const FIRE := Color("ff4812")
var strike: Node3D
var rig: Skeleton3D
var jaw: int
var dial: int
var pillars := MultiMesh.new()
var light := OmniLight3D.new()
var field := ShaderMaterial.new()

func _ready() -> void:
	strike = get_parent()
	rig = strike.actor._model.find_children("*","Skeleton3D",true,false)[0]
	jaw = rig.find_bone("Jaw")
	dial = rig.find_bone("Dial")
	field.shader = preload("res://shaders/kharoz_sand.gdshader")
	strike.seal.material_override = field
	light.light_color = GOLD
	add_child(light)
	var art := preload("res://scripts/island_sanctums.gd").new()
	art.st = SurfaceTool.new()
	art.st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var up := Vector3.UP
	art.shaft(Vector3.ZERO,up*.75,.58,.36,Color("713429"),.14,4)
	for h in [.08,.18,.72]:
		var radius: float = .65-.3*h
		art.shaft(up*h,up*(h+.04),radius,radius-.02,GOLD,1.,4)
	art.shaft(up*.78,up,.42,.001,GOLD,1.4,4)
	for side in 4:
		var v := art.ray((side+.5)*PI*.5)
		art.shaft(v*.39+up*.22,v*.29+up*.69,.046,.026,GOLD,2.,4)
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/sanctum.gdshader")
	art.st.set_material(mat)
	pillars.mesh = art.st.commit()
	pillars.transform_format = MultiMesh.TRANSFORM_3D
	pillars.instance_count = 12
	var batch := MultiMeshInstance3D.new()
	batch.multimesh = pillars
	batch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(batch)

func joint(index:int) -> Vector3:
	return to_local(rig.to_global(rig.get_bone_global_pose(index).origin))

func impact(big:bool) -> void:
	var point := strike.global_position+Vector3.UP*.11 if big else strike.to_global(Vector3(0,strike.height+.085,strike.length_m))
	var scar := MeshInstance3D.new()
	scar.mesh = strike.seal.mesh
	scar.top_level = true
	scar.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat := field.duplicate() as ShaderMaterial
	scar.material_override = mat
	strike.actor.add_child(scar)
	scar.global_position = point
	scar.scale = Vector3.ONE*(strike.nova_range if big else 2.)
	mat.set_shader_parameter("charge",1.)
	var tween := scar.create_tween()
	tween.tween_method(func(t:float): mat.set_shader_parameter("age",t),0.,1.7,1.7)
	tween.tween_callback(scar.queue_free)
	var game := get_tree().current_scene
	if game and game.has_method("impact_tremor"):
		game.impact_tremor(point,1. if big else .4)

func sample(p:float,r:float,big:bool,ground:Vector3) -> void:
	var center := Vector3.UP*.12 if big else ground
	var radius:float = strike.nova_range if big else 1.15
	strike.seal.visible = not strike.landed
	strike.seal.scale = Vector3.ONE*radius
	field.set_shader_parameter("charge",p)
	var fade := 1.-smoothstep(.24,1.,r)
	var mouth := joint(jaw)+Vector3.BACK*.55
	var flight := pow(smoothstep(.57,1.,p),2)
	var tip := mouth.lerp(strike.dest,flight)
	light.position = center+Vector3.UP if strike.landed else (joint(dial) if big else tip)
	light.omni_range = 7. if big else 4.
	light.light_energy = 5.*exp(-5.*r) if strike.landed else p*p*2.7
	pillars.visible_instance_count = 12 if big else 0
	if big:
		var crown := joint(dial)
		for i in 12:
			var a := i*TAU/12
			var axis:Vector3 = strike._rad(a)
			var foot := center+axis*radius*.86
			var height := (.54*smoothstep(.46,.93,p)+3.6*smoothstep(0,.21,r))*fade
			height *= 1.-.33*(i%2)
			var base := Basis(Vector3.UP,-a)*Basis(Vector3.BACK,-.24*r)
			pillars.set_instance_transform(i,Transform3D(base.scaled_local(Vector3(fade,height,fade)),foot))
			if not strike.landed:
				var spoke := Vector3(cos(a+p*2.),sin(a+p*2.),0)
				var source := crown+spoke*2.3
				for j in 6:
					var f := fposmod(j/6.+p*1.6,1.)
					var spark := source.lerp(foot,f)+axis*sin(f*PI)*1.3
					strike._line(spark,spark.lerp(foot,.087),.065*p,GOLD)
			else:
				var ray := foot+Vector3.UP*height
				strike._line(ray,ray+Vector3.UP*fade*2.,.13*fade,GOLD)
	else:
		var axis: Vector3 = (strike.dest-mouth).normalized()
		var side := axis.cross(Vector3.UP).normalized()
		var up := axis.cross(side)
		for i in 32:
			var a := i*TAU/32+p*4.
			var spoke := side*cos(a)+up*sin(a)
			var source := mouth+spoke*(1.32-.98*flight)
			strike._line(source,source+spoke*.38,.09*p*fade,GOLD)
			strike._line(source,tip+spoke*.16,.038*p*fade,FIRE if i%3 else GOLD)
		strike._line(mouth,tip,.21*fade,Color("fffad7"))
	for i in 90:
		var f := fposmod(i*.618+p,1.)
		var axis:Vector3 = strike._rad(i*2.4+p*p*4.+r)
		var pos := center+axis*radius*(.54+.4*f)
		pos.y += f*f*p*1.4
		if strike.landed:
			pos = center+axis*radius*(.53+f*.42)*sqrt(r)
			pos.y += r*(1.-r)*(4.+7.*f)
		var drift := axis.cross(Vector3.UP)*.24 if not strike.landed else axis*.21+Vector3.UP*(.33-r)
		strike._line(pos,pos+drift,.045*fade*p,GOLD if i%3 else FIRE)
