extends Node3D
## Presentation only. p follows the advertised windup, r the confirmed recovery.
const Crystal := preload("res://scripts/prismarch_crystals.gd")
const Motion := preload("res://scripts/prismarch_motion.gd")
const CYAN := Color("40edff")
const LILAC := Color("ae70ff")
const GOLD := Color("ffcc55")
var strike: Node3D
var rig: Skeleton3D
var torso: int
var hands: Array[int]
var field := ShaderMaterial.new()
var light := OmniLight3D.new()
var gems := MultiMesh.new()
var stars := MultiMesh.new()
var crystal := ShaderMaterial.new()
var sweep := MeshInstance3D.new()
var silk := ShaderMaterial.new()
var paths: Array[Mesh] = []
var echo := preload("res://scripts/prismarch_echo.gd").new()
var next_star := 0

func _ready() -> void:
	strike = get_parent()
	strike.actor.add_child(echo)
	rig = strike.actor._model.find_children("*","Skeleton3D",true,false)[0]
	hands = [rig.find_bone("Fist.R"),rig.find_bone("Fist.L")]
	torso = rig.find_bone("Mantle")
	field.shader = preload("res://shaders/prismarch_fault.gdshader")
	strike.seal.material_override = field
	add_child(light)
	silk.shader = preload("res://shaders/prismarch_sweep.gdshader")
	sweep.material_override = silk
	sweep.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(sweep)
	for big in [false,true]:
		paths.append(Motion.sweep(rig,big))
	crystal.shader = preload("res://shaders/prismarch_spire.gdshader")
	_batch(gems,Crystal.mesh(crystal),28)
	var flare := QuadMesh.new()
	flare.size = Vector2.ONE
	var glass := ShaderMaterial.new()
	glass.shader = preload("res://shaders/prismarch_glare.gdshader")
	flare.material = glass
	_batch(stars,flare,14) # Heart, three per fist and seven keystones.


func _batch(batch: MultiMesh, mesh: Mesh, count: int) -> void:
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.mesh = mesh
	batch.use_colors = true
	batch.instance_count = count
	var node := MultiMeshInstance3D.new()
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.multimesh = batch
	node.extra_cull_margin = 2.
	add_child(node)


func joint(index:int) -> Vector3:
	return to_local(rig.to_global(rig.get_bone_global_pose(index).origin))


func impact(big:bool) -> void:
	var game := get_tree().current_scene
	if game and game.has_method("landing_tremor"):
		game.landing_tremor(to_global(_center(big)),1.42 if big else .86)
	if big:
		get_tree().call_group("prism_surfaces","energize",strike.global_position,strike.nova_range*1.94)
	# A release can arrive between two sampled poses. Launch from the
	# contact pose even if the previous frame was still winding up.
	strike.actor._player.seek(strike.contact,true)
	var back := global_transform.affine_inverse()*rig.global_transform*rig.get_bone_global_pose(torso)
	echo.fire(global_transform,strike.nova_range if big else 0.,back)


func _center(big: bool) -> Vector3:
	return Vector3.UP*.11 if big else Vector3(0,strike.height+.085,strike.length_m)


func _star(point: Vector3, size: float, color: Color, power: float) -> void:
	if power<.001 or size<.001:
		return
	stars.set_instance_transform(next_star,Transform3D(Basis.IDENTITY.scaled(Vector3.ONE*size),point))
	stars.set_instance_color(next_star,Color(color,power))
	next_star+=1


func sample(p:float,r:float,big:bool,ground:Vector3) -> void:
	var center := _center(true) if big else ground
	var radius: float = strike.nova_range if big else 1.08
	var flash := exp(-5.4*r) if strike.landed else 0.
	var fade := 1.-smoothstep(.59,1.,r)
	strike.seal.position = center
	strike.seal.scale = Vector3.ONE*radius
	field.set_shader_parameter("crown",big)
	field.set_shader_parameter("charge",p)
	field.set_shader_parameter("age",r*strike.recovery if strike.landed else -1.)
	var fist := joint(hands[0])
	var other := joint(hands[1])
	light.position = center+Vector3.UP if strike.landed else fist.lerp(other,.5)
	light.light_color = LILAC if big else CYAN
	light.omni_range = radius+1.6
	light.light_energy = 4.*flash if strike.landed else p*p*1.35
	sweep.visible = p>.70 and r<.45
	if sweep.visible:
		sweep.mesh = paths[int(big)]
		silk.set_shader_parameter("cursor",p+.5*r)
	crystal.set_shader_parameter("flash",flash)
	crystal.set_shader_parameter("suspended",big and not strike.landed)
	next_star = 0
	if not strike.landed:
		var core := to_local(rig.to_global(rig.get_bone_global_pose(torso)*Vector3(0,.77,1.48)))
		_star(core,1.45,CYAN,p)
		_charge(core,fist,p,CYAN,1.)
		_charge(core,other,p,Crystal.ICE,-1.)
	else:
		_burst(center,r,radius,big)
		_star(center+Vector3.UP*.87,5.8 if big else 3.7,CYAN,flash)
	_grow(center,p,r,radius,big,fade)
	stars.visible_instance_count = next_star


func _charge(core: Vector3,hand: Vector3, p: float, tint: Color, side: float) -> void:
	var force := smoothstep(.08,.72,p)
	var radius := 1.31-.53*force
	var focus := hand+Vector3.BACK*.32
	_star(focus,2.4,tint,force)
	var prev := core
	for i in range(1,16):
		var f := i/15.
		var arc := Vector3(-side*.65,.22*sin(f*PI*3.+9.*p),.9)
		var q := core.lerp(focus,f)+arc*sin(f*PI)
		var spark := exp(-18.*abs(f-fposmod(2.4*p,1.)))
		strike._line(prev,q,(.027+.067*spark)*force,tint.lerp(Color.WHITE,spark))
		prev=q
	# Opposing arcs accelerate around the knuckles as the gauntlet closes.
	for j in 2:
		var last := Vector3.ZERO
		for i in 21:
			var u := float(i)/20.
			var a := PI*j+side*(p*p*8.4-u*4.6)
			var v := Vector3(cos(a),sin(a),.3*cos(2.*a)+.41-.34*u)
			var point := focus+v*radius*(1.+.21*u)
			if i:
				strike._line(last,point,(1.-u*.91)*.064*force,tint.lerp(Color.WHITE,.74*(1.-u)))
			else:
				_star(point,.87,tint,force)
			last = point
	for i in 14:
		var u := fposmod(i*.618+p*1.67,1.)
		var dir := Vector3(cos(i*2.4),sin(i*2.4),.62*sin(i*7.))
		var point := focus+dir*(1.-u)*1.95
		strike._line(point,point+dir*.265,.034*force*sin(PI*u),tint if i%3 else GOLD)


func _grow(center: Vector3,p: float,r: float,radius: float,big: bool,fade: float) -> void:
	var count := 7 if big else 4
	var index := 0
	var last := Vector3.ZERO
	for i in count:
		var a := TAU*i/count
		var dir: Vector3 = strike._rad(a)
		var tint: Color = (Crystal.ICE if i%2 else Crystal.BLUE) if big else (CYAN if i%2 else LILAC)
		var tilt := Basis(Vector3.UP,PI/2.-a)
		var point := center+dir*radius*.82
		# Seven keystones hang in an arch, then spear down into their marks.
		if big and not strike.landed:
			var lift := smoothstep(.055*i,.46+.044*i,p)
			var drop := pow(smoothstep(.79,1.,p),2.)
			var halo := Vector3((i-3)*1.3,6.27-.267*pow(i-3,2),-.46)
			var fly := (dir*1.8+Vector3.UP*2.).lerp(halo,lift).lerp(point,drop)
			var h := 1.07*lift*(1.-drop)
			var axis := Basis(Vector3.BACK,(3-i)*.30)*Basis(Vector3.RIGHT,PI)
			gems.set_instance_transform(index,Transform3D(axis.scaled_local(Vector3.ONE*maxf(.001,h)),fly))
			gems.set_instance_color(index,tint)
			_star(fly,h*1.33,tint,lift)
			var prev := fly+axis.y*h
			for j in range(1,5):
				var k := j*PI/2.
				var edge := fly+axis*Vector3(.51*sin(k),.82*cos(k)+.18,0)*h
				strike._line(prev,edge,.035*h,GOLD)
				prev=edge
			if i>0:
				strike._line(last,fly,.028*h*(1.-drop),LILAC)
			last=fly
			if drop>.01:
				strike._line(fly,fly.lerp(halo,.31),.127*h,tint)
			index+=1
			continue
		for j in (4 if big else 3):
			var delay := .035*j+.025*(i%2)+(.35 if big else 0.)
			var grow := 1.-pow(1.-smoothstep(delay,.32+delay,r),2.)
			var scale := fade*(.07*p+grow*.93)*(.54 if big else 1.)
			var offset: float = [0.,-.39,.33,.13][j]
			var h: float = [3.18,1.77,1.33,1.16][j] if big else [1.73,.91,.72][j]
			var width: float = [1.36,.84,.68,.59][j] if big else [.69,.44,.42][j]
			var foot := point+tilt*Vector3(offset,0,-.18*j)*(1. if big else .61)
			var basis := tilt*Basis(Vector3.RIGHT,.15+.09*j)*Basis(Vector3.BACK,-offset*1.49)
			var size := Vector3(width,h,width)*maxf(.002,scale)
			gems.set_instance_transform(index,Transform3D(basis.scaled_local(size),foot))
			gems.set_instance_color(index,tint.lerp(LILAC,.16*j) if j%2 else tint)
			if j==0:
				_star(foot+basis.y*size.y,1.48 if big else .86,tint,scale)
			index+=1
	gems.visible_instance_count = index


func _burst(center: Vector3,r: float,radius: float,big: bool) -> void:
	var fade := 1.-smoothstep(.49,1.,r)
	var span := 1.-pow(1.-r,3.)
	for i in (36 if big else 40):
		var dir: Vector3 = strike._rad(i*2.4)
		var tint: Color = (Crystal.BLUE if i%2 else Crystal.ICE) if big else (LILAC if i%2 else CYAN)
		var speed := fposmod(i*.615,.99)
		var v := dir*(.31+.64*speed)*radius
		var loft := 5.+(i%5)*1.9
		var pt := center+v*span+Vector3.UP*(.27+r*(1.-r)*loft)
		var tail := v*(1.-r)*.14+Vector3.UP*(.5-r)*loft*.15
		strike._line(pt,pt+tail,(.029+.056*speed)*fade,tint if i%5 else Crystal.ICE)
	# Flash of light escaping through the seven planes of the breaking stone.
	var count := 7 if big else 4
	for i in count:
		var v: Vector3 = strike._rad(TAU*i/count)
		var pt := center+v*span*radius*.85
		var top := pt+Vector3.UP*(1.-r)*(3.1 if big else 1.86)
		strike._line(pt,top,.16*fade,CYAN if i%2 else LILAC)
		strike._line(pt,top,.08*fade,Color.WHITE)
		strike._line(center+Vector3.UP*.24,pt+Vector3.UP*.18,.12*fade,LILAC)
