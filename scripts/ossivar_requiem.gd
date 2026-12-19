extends Node3D
## Marrow Requiem draws a skull into the outstretched hand. Bone Cathedral
## raises it between both hands and drives twelve vaults out of the court.
const JADE := Color(.028,.84,.61)
const BONE := Color(1.,.59,.23)
var strike: Node3D
var rig: Skeleton3D
var hands: Array[int]
var field := ShaderMaterial.new()
var light := OmniLight3D.new()
var ribs := MultiMesh.new()
var batch := MultiMeshInstance3D.new()
var skull := MeshInstance3D.new()
var flame := MeshInstance3D.new()
var wisp := ShaderMaterial.new()

func _ready() -> void:
	strike = get_parent()
	rig = strike.actor._model.find_children("*","Skeleton3D",true,false)[0]
	hands = [rig.find_bone("Hand-1"),rig.find_bone("Hand1")]
	field.shader = preload("res://shaders/ossivar_grave.gdshader")
	strike.seal.material_override = field
	light.light_color = Color("38ffcc")
	add_child(light)
	var art := preload("res://scripts/bone_prison.gd").new()
	ribs.mesh = art.build_vault()
	ribs.transform_format = MultiMesh.TRANSFORM_3D
	ribs.instance_count = 12
	batch.multimesh = ribs
	skull.mesh = art.build_skull()
	flame.mesh = QuadMesh.new()
	wisp.shader = preload("res://shaders/ossivar_wisp.gdshader")
	flame.material_override = wisp
	for part:GeometryInstance3D in [batch,skull,flame]:
		part.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(part)

func impact(big:bool) -> void:
	var game := get_tree().current_scene
	if game and game.has_method("impact_tremor"):
		game.impact_tremor(strike.global_position if big else strike.to_global(strike.dest),1. if big else .4)

func sample(p:float,r:float,big:bool,ground:Vector3) -> void:
	var center := Vector3.UP*.13 if big else ground
	var radius:float = strike.nova_range if big else 1.17
	strike.seal.scale = Vector3.ONE*radius
	field.set_shader_parameter("charge",p)
	field.set_shader_parameter("age",r*strike.recovery if strike.landed else -1.)
	field.set_shader_parameter("cathedral",big)
	var fade := 1.-smoothstep(.48,1.,r)
	var power := smoothstep(.02,.58,p)
	var travel := smoothstep(.72 if big else .78,1.,p)
	var focus:Vector3 = center if big else strike.dest
	if not strike.landed:
		var left := to_local(rig.to_global(rig.get_bone_global_pose(hands[0]).origin))
		var right := to_local(rig.to_global(rig.get_bone_global_pose(hands[1]).origin))
		var source := right+Vector3(.1,.53,.76)
		if big:
			source = (left+right)*.5+Vector3(0,.35+1.57*power,1.39)
		focus = source.lerp(focus,travel*travel)
		_tendrils(right,focus,p,power,1.)
		_tendrils(left if big else Vector3(0,3.54,1.),focus,p,power,-1.)
	skull.visible = not strike.landed and power>.001
	skull.position = focus
	skull.scale = Vector3.ONE*maxf(.001,(1.52 if big else .92)*power*(1.-.41*travel))
	skull.rotation = Vector3(-.44+.38*travel,0.,.11*sin(p*9.))
	flame.position = focus
	flame.scale = Vector3.ONE*(5.3 if big else 3.2)*maxf(.001,power*(1.-smoothstep(.08,.61,r)))
	flame.visible = power>.001 and r<.61
	wisp.set_shader_parameter("phase",p+r)
	# The skull and its nimbus are self-lit. Limit the extra local lighting
	# pass on the densely planted court to launch and the initial shock.
	light.visible = p>.78 and r<.42
	if light.visible:
		light.position = center+Vector3.UP if strike.landed else focus
		light.omni_range = (5. if big else 3.) if strike.landed else 2.7
		light.light_energy = 4.*exp(-5.*r)*(1.-smoothstep(.26,.42,r)) if strike.landed else smoothstep(.78,.97,p)
	_vaults(big,center,radius,p,r,fade)

func _tendrils(palm:Vector3,focus:Vector3,p:float,power:float,dir:float) -> void:
	var prev := palm
	for i in 20:
		var u := (i+1)/20.
		var a := u*8.+p*11.*dir
		var point := palm.lerp(focus,u)+Vector3(cos(a),sin(a),.38*cos(a*2.))*.36*sin(PI*u)
		strike._line(prev,point,(.018+.046*u)*power,JADE)
		prev = point
		var pos := focus+Vector3(sin(a),cos(a),sin(i*2.4))*(.6+.32*u)
		strike._line(pos,pos+Vector3(cos(a),-sin(a),-.46)*.23,.038*power,BONE if i%4==0 else JADE)

func _vaults(big:bool,center:Vector3,radius:float,p:float,r:float,fade:float) -> void:
	var count := 12 if big else 6
	ribs.visible_instance_count = count
	var foot := radius*cos(PI/count)*.97
	var width := radius*sin(PI/count)*1.94
	var grow := smoothstep(.33,.9,p)
	batch.visible = grow>0. and fade>0.
	for i in count:
		var axis := Basis(Vector3.UP,i*TAU/count)
		var spike := smoothstep(.0,.21,r)*(1.-.24*smoothstep(.22,.6,r))
		var rise := (.22*grow+.78*spike)*fade
		var h := (3.4+.84*(i%2)) if big else 1.42
		var base := center+axis.z*foot
		var shape := Vector3(width,(h*rise),width*rise)
		ribs.set_instance_transform(i,Transform3D(axis.scaled_local(shape),base))
		for j in 6:
			var u := fposmod(i*.618+j/6.+p,1.)
			var pos := base+axis.x*(u-.5)*width
			pos.y += u*p*(1.9 if big else .85)
			if strike.landed:
				pos += axis.z*(u-.72)*r*4.+Vector3.UP*r*(1.-r)*7.
			strike._line(pos,pos+Vector3.UP*(.16+u*.36),.047*fade*p,JADE if j%2 else BONE)
