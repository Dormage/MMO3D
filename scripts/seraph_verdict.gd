extends Node3D
const TOTALITY := preload("res://shaders/seraph_totality.gdshader")
const GOLD := Color("ffbf52")
const NIGHT := Color("af5dff")
var strike: Node3D
var rig: Skeleton3D
var halo: int
var hands: Array[int]
var field := ShaderMaterial.new()
var sun := MeshInstance3D.new()
var corona := ShaderMaterial.new()
var light := OmniLight3D.new()

func _ready() -> void:
	strike = get_parent()
	rig = strike.actor._model.find_children("*","Skeleton3D",true,false)[0]
	halo = rig.find_bone("Orrery")
	hands = [rig.find_bone("Palm.R"),rig.find_bone("Palm.L")]
	field.shader = TOTALITY
	strike.seal.material_override = field
	corona.shader = TOTALITY
	corona.set_shader_parameter("sun",true)
	sun.mesh = QuadMesh.new()
	sun.material_override = corona
	sun.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(sun)
	light.light_color = Color("ffb763")
	add_child(light)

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
	var radius:float = strike.nova_range if big else 1.28
	strike.seal.visible = not strike.landed
	strike.seal.scale = Vector3.ONE*radius
	field.set_shader_parameter("charge",p)
	var fall := pow(smoothstep(.78 if big else .66,1.,p),2.)
	var focus := joint(halo)+Vector3.UP*1.65 if big else center+Vector3.UP*4.4
	sun.visible = big and not strike.landed
	sun.position = focus.lerp(center,fall)
	sun.scale = Vector3.ONE*maxf(.001,5.3*smoothstep(0,.63,p)*(1.-fall))
	corona.set_shader_parameter("charge",p)
	light.position = center+Vector3.UP*1.3 if strike.landed else sun.position
	light.omni_range = radius+2.
	light.light_energy = 5.*exp(-6.*r) if strike.landed else p*1.6
	var fade := 1.-smoothstep(.22,1.,r)
	if not strike.landed:
		for side in 2:
			var hand := joint(hands[side])
			for j in 22:
				var u := fposmod(j/22.+p*1.6,1.)
				var drift:Vector3 = strike._rad(u*8.+side*PI)*sin(u*PI)*.72
				var pos := hand.lerp(sun.position,u)+drift
				strike._line(pos,pos.lerp(sun.position,.059),.044*p,NIGHT if side==0 else GOLD)
	var count := 16 if big else 5
	for i in count:
		var a := i*TAU/count+(1.-fall)*(1.-p)*1.8
		var spoke:Vector3 = strike._rad(a)
		var tangent := spoke.cross(Vector3.UP)
		var tint := GOLD if i%2==0 else NIGHT
		var wide := smoothstep(.08,.58,p)*fade
		var base := center+spoke*radius*(.79 if big else .45)
		var tip := base+Vector3.UP*(1.-fall)*(3.1+.65*cos(i*2.4))
		var top := tip+(Vector3.UP+spoke*.23)*(2.9 if big else 1.65)*wide
		var guard := tip.lerp(top,.76)
		strike._line(tip,guard,.16*wide,tint)
		strike._line(tip,guard,.073*wide,Color.WHITE)
		strike._line(guard,top,.072*wide,tint)
		strike._line(guard-tangent*.48*wide,guard+tangent*.48*wide,.08*wide,tint)
		if strike.landed:
			for j in 5:
				var dir:Vector3 = strike._rad(a+j*2.4)
				var spark := base+dir*r*1.7+Vector3.UP*r*(1.-r)*(4.+j)
				strike._line(spark,spark+Vector3.UP*(.45-r)+dir*.18,.049*fade,tint)
