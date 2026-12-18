extends Node3D
const JADE := Color("22ffbe")
const BONE := Color("ffe4ac")
var strike: Node3D
var rig: Skeleton3D
var hands: Array[int]
var field := ShaderMaterial.new()
var light := OmniLight3D.new()
var ribs := MultiMesh.new()

func _ready() -> void:
	strike = get_parent()
	rig = strike.actor._model.find_children("*","Skeleton3D",true,false)[0]
	hands = [rig.find_bone("Hand-1"),rig.find_bone("Hand1")]
	field.shader = preload("res://shaders/ossivar_grave.gdshader")
	strike.seal.material_override = field
	light.light_color = JADE
	add_child(light)
	var art := preload("res://scripts/island_sanctums.gd").new()
	art.st = SurfaceTool.new()
	art.st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var prev := Vector3.ZERO
	for j in range(1,13):
		var u := j/12.
		var tip := Vector3(.12*sin(u*PI),sin(u*1.83),.09*sin(u*TAU)-.74*u*u)
		art.shaft(prev,tip,.063*(13-j)/12.,.063*(12-j)/12.,Color("a2785b").lerp(BONE,u))
		if j in [2,5,8]:
			art.shaft(tip,tip+Vector3(0,.15,.11),.038,.001,JADE,2)
		prev = tip
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/sanctum.gdshader")
	art.st.set_material(mat)
	ribs.mesh = art.st.commit()
	ribs.transform_format = MultiMesh.TRANSFORM_3D
	ribs.instance_count = 18
	var batch := MultiMeshInstance3D.new()
	batch.multimesh = ribs
	batch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(batch)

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
	tween.tween_method(func(t:float): mat.set_shader_parameter("age",t),0.,1.6,1.6)
	tween.tween_callback(scar.queue_free)
	var game := get_tree().current_scene
	if game and game.has_method("impact_tremor"):
		game.impact_tremor(point,1. if big else .4)

func sample(p:float,r:float,big:bool,ground:Vector3) -> void:
	var center := Vector3.UP*.11 if big else ground
	var radius:float = strike.nova_range if big else 1.17
	strike.seal.visible = not strike.landed
	strike.seal.scale = Vector3.ONE*radius
	field.set_shader_parameter("charge",p)
	var flight := pow(smoothstep(.57,1.,p),2)
	var heart := Vector3(0,3.8,1.6)
	var focus := heart.lerp(strike.dest,flight)
	if big:
		focus = heart.lerp(Vector3.UP*7.,smoothstep(0,.74,p)).lerp(center,smoothstep(.83,1.,p))
	light.position = center+Vector3.UP if strike.landed else focus
	light.omni_range = 7. if big else 4.
	light.light_energy = 5.*exp(-5.*r) if strike.landed else p*2.
	if not strike.landed:
		for hand in hands:
			var palm := to_local(rig.to_global(rig.get_bone_global_pose(hand).origin))
			for j in 24:
				var u := fposmod(j/24.+p*2.,1.)
				var drift:Vector3 = strike._rad(u*TAU+p*8.)*sin(u*PI)*.56
				var pos := palm.lerp(focus,u)+drift
				strike._line(pos,pos.lerp(focus,.095),.072*p,JADE)
		for j in 32:
			var axis := Vector3(cos(j*2.4),sin(j*2.4),cos(j*5.)).rotated(Vector3.UP,p*7.)
			var tip := focus+axis*(.24+.38*(1.-flight))
			strike._line(focus,tip,.11*p,JADE if j%3 else BONE)
	ribs.visible_instance_count = 18 if big else 8
	for i in ribs.visible_instance_count:
		var a := i*TAU/ribs.visible_instance_count
		var basis := Basis(Vector3.UP,a)
		var rise := .12*smoothstep(.45,.98,p)+.88*smoothstep(0,.24,r)
		var size := (3.9+.78*cos(i*3.)) if big else 1.2
		var foot := center+basis.z*radius*.88
		var fade := 1.-smoothstep(.48,1.,r)
		var scale_x := size*fade*smoothstep(.35,.8,p)
		var tilt := -.37*smoothstep(.15,.55,r)
		var b := basis*Basis(Vector3.RIGHT,tilt)
		ribs.set_instance_transform(i,Transform3D(b.scaled_local(Vector3(scale_x,size*rise*fade,scale_x)),foot))
		for j in 5:
			var u := fposmod(i*.618+j*.2+p,1.)
			var pos := foot+basis.x*(u-.5)*1.3
			pos.y += u*p*(1.9 if big else .85)
			if strike.landed:
				pos += basis.z*(u-.72)*r*4.+Vector3.UP*r*(1.-r)*7.
			strike._line(pos,pos+Vector3.UP*(.16+u*.36),.043*fade*p,JADE if j%2 else BONE)
