extends Node3D
const Chain := preload("res://scripts/veyl_chain.gd")
const GOLD := Color("ffac2a")
const SOUL := Color("21ffbe")
var strike: Node3D
var rig: Skeleton3D
var hands: Array[int]
var claws: Array[int]
var field := ShaderMaterial.new()
var light := OmniLight3D.new()
var coins := MultiMesh.new()
var links := Chain.links(48,GOLD)

func _ready() -> void:
	strike = get_parent()
	rig = strike.actor._model.find_children("*","Skeleton3D",true,false)[0]
	hands = [rig.find_bone("Scale-1"),rig.find_bone("Scale1")]
	claws = [rig.find_bone("Claw-1"),rig.find_bone("Claw1")]
	field.shader = preload("res://shaders/veyl_tithe.gdshader")
	strike.seal.material_override = field
	light.light_color = SOUL
	add_child(light)
	var art := preload("res://scripts/island_sanctums.gd").new()
	art.st = SurfaceTool.new()
	art.st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var y := Vector3.UP
	art.shaft(-y*.035,y*.035,.23,.23,GOLD,1.,10)
	for side in [-1,1]:
		var up:Vector3 = y*side
		art.shaft(up*.035,up*.036,.18,0.,Color("88341c"),.5,10)
		art.shaft(up*.037,up*.038,.13,0.,GOLD,1.4,4)
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/sanctum.gdshader")
	art.st.set_material(mat)
	coins.mesh = art.st.commit()
	coins.transform_format = MultiMesh.TRANSFORM_3D
	coins.instance_count = 64
	for mesh in [coins,links]:
		var batch := MultiMeshInstance3D.new()
		batch.multimesh = mesh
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
	tween.tween_method(func(t:float): mat.set_shader_parameter("age",t),0.,1.45,1.45)
	tween.tween_callback(scar.queue_free)
	var game := get_tree().current_scene
	if game and game.has_method("impact_tremor"):
		game.impact_tremor(point,1. if big else .4)

func sample(p:float,r:float,big:bool,ground:Vector3) -> void:
	var center := Vector3.UP*.11 if big else ground
	var radius:float = strike.nova_range if big else 1.24
	strike.seal.visible = not strike.landed
	strike.seal.scale = Vector3.ONE*radius
	field.set_shader_parameter("charge",p)
	var fade := 1.-smoothstep(.38,1.,r)
	light.position = center+Vector3.UP*1.3
	light.omni_range = radius+2.
	light.light_energy = 4.*exp(-5.*r) if strike.landed else p*p*1.6
	var flight := pow(smoothstep(.48,1.,p),2)
	var coin_count := 32 if big else 9
	coins.visible_instance_count = coin_count*2
	var count := 0
	for side in 2:
		var pan := joint(hands[side])
		var claw := rig.get_bone_global_pose(claws[side])
		var palm := to_local(rig.to_global(claw*Vector3(0,-1.,1.72)))
		var end := palm.lerp(strike.dest,flight*(1.-smoothstep(.17,.95,r)))
		if not big and palm.distance_to(end)>.1:
			var n := clampi(ceili(palm.distance_to(end)*2.5),1,24)
			Chain.strand(links,count,n,palm,end,.32*minf(1.,palm.distance_to(end)),.14*fade)
			count += n
		for i in coin_count:
			var u := i/float(coin_count)
			var radial:Vector3 = strike._rad((u+side)*PI+(.5-p)*1.4)
			var base := center+radial*radius*(.68+.21*cos(i*4.))
			var lift := smoothstep(0,.63,p-.16*u)
			var pos := pan.lerp(base,lift)
			pos.y += lift*(1.-flight)*(3.6+1.6*sin(i*7.))
			if not big:
				pos = end+radial*.28
			if strike.landed:
				pos = (base if big else strike.dest)+radial*r*1.8
				pos.y += r*(1.-r)*(6.+4.*cos(i*7.))
			var size := fade*smoothstep(0,.24,p)*(1. if big else .54)
			var rot := Basis(radial,i+p*9.+r*13.)
			coins.set_instance_transform(side*coin_count+i,Transform3D(rot.scaled(Vector3.ONE*size),pos))
			strike._line(pos,pos+Vector3.UP*(.33+flight)*fade,.039*size,SOUL)
		for j in 28:
			var u := fposmod(j/28.+p*1.7+r,1.)
			var offset:Vector3 = strike._rad(u*TAU+p*6.)*sin(u*PI)*.65
			var soul := (center if big else end).lerp(pan,u)+offset
			strike._line(soul,soul.lerp(pan,.09),.056*fade*p,SOUL if j%3 else GOLD)
	links.visible_instance_count = count
