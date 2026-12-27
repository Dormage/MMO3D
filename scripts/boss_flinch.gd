extends SkeletonModifier3D
## Short additive reaction over the live gait or sampled attack. Skeleton3D
## restores the underlying pose after the skin and attachments have updated.
var eyes: Array[ShaderMaterial] = []
var wyrm := false
var collector := false
var king := false
var beetle := false
var heavy := false
var conductor := false
var prism := false
var black_dragon := false
var anchors: Array[int] = []
var chest := -1
var retreat := 0.
var axes := Basis.IDENTITY
var elapsed := 0.
var side := 1.
# Where the blow pushes, in the world, and how far the body still is from rest.
# The shove lives in the skeleton only, so the actor, its collider and every
# authored attack stay where they are and the engine restores the pose itself.
const Tuning := preload("res://scripts/combat_tuning.gd")
const STEERED := ["Chest","Mask","Head","Neck","Cranium","Coil4","Mantle","Crown"]
var shove := Vector3.ZERO
var heading := Vector3.ZERO
var force := 1.
var hold := 0.
var tall := 1.8
var roots: Array[int] = []
var held: Array[Transform3D] = []
var steer := Basis.IDENTITY
var bending := false
var simple := false

func setup(species: String) -> void:
	wyrm = species == "vorrakh"
	collector = species == "veyl"
	king = species == "kharoz"
	beetle = species == "orivane"
	conductor = species == "vesperion"
	prism = species == "prismarch"
	black_dragon = species == "black_dragon" or species.begins_with("black_dragon_brood_")
	heavy = species in ["rimefang","black_dragon"]
	active = false
	var rig := get_skeleton()
	if rig:
		for bone in rig.get_parentless_bones():
			roots.append(bone)

# Cache the movable upper body once. Select a whole-body impulse only
# for creatures without a separate face or torso (rays, crabs, etc.).
func fit_rig(rig: Skeleton3D, height: float, facing: Basis) -> void:
	for bone in ["Head","Skull","CrownHead","LeftHead","RightHead","Mask","Bell","Iris","Bud","Crown"]:
		var index := rig.find_bone(bone)
		if index>=0:
			anchors.append(index)
	for bone in ["Neck3","Neck","Chest","Torso","Mantle","Spine","Body","Hover"]:
		chest = rig.find_bone(bone)
		if chest>=0:
			break
	if anchors.is_empty():
		anchors.append(chest if chest>=0 else rig.get_parentless_bones()[0])
		chest = -1
	elif chest<0 and rig.get_bone_name(anchors[0]) in ["Iris","Mask","Bell"]:
		chest = rig.find_bone("Root")
	# Account for imported armature scale and the model's facing offset.
	var basis := rig.global_basis
	axes = basis.orthonormalized().inverse()*facing
	retreat = clampf(height*.076,.105,.48)/maxf(.001,(basis*axes.z).length())
	heavy = height>4.

func fit_shove() -> void:
	anchors.clear()
	simple = true

func reset() -> void:
	active = false
	bending = false
	shove = Vector3.ZERO
	hold = 0.
	held.clear()
	for mat in eyes:
		mat.set_shader_parameter("blink",0.)

## `direction` points away from the attacker. Rapid hits add up to a limit, and
## a heavier blow takes over from a lighter one that is still playing.
func strike(direction := Vector3.ZERO, strength := 1., distance := 0., stop := 0.) -> void:
	direction = direction.slide(Vector3.UP).normalized()
	if distance > 0. and not direction.is_zero_approx():
		shove = (shove+direction*distance).limit_length(Tuning.push_limit)
	freeze(stop)
	# Several damage records in one frame should read as one clean impulse.
	if simple:
		active = active or not shove.is_zero_approx()
		return
	if bending and elapsed < .14 and strength <= force:
		active = true
		return
	heading = direction
	force = strength
	bending = true
	side = -side
	elapsed = 0.
	for mat in eyes:
		mat.set_shader_parameter("blink",-1.)
	active = true

## Hold the current pose for a few frames. The clip underneath keeps its own
## time, so a cast sampled from the server clock is never late.
func freeze(seconds: float) -> void:
	if seconds > 0.:
		hold = maxf(hold,seconds)
		active = true

func _process_modification_with_delta(delta: float) -> void:
	var rig := get_skeleton()
	if hold > 0.:
		if held.is_empty():
			for i in rig.get_bone_count():
				held.append(rig.get_bone_pose(i))
		else:
			for i in held.size():
				rig.set_bone_pose(i,held[i])
		hold -= delta
	else:
		held.clear()
	if not shove.is_zero_approx():
		_shift(rig)
		if hold <= 0.:
			shove *= exp(-delta/Tuning.push_return)
			if shove.length_squared() < .000009:
				shove = Vector3.ZERO
	if not bending:
		active = hold > 0. or not held.is_empty() or not shove.is_zero_approx()
		return
	elapsed += delta
	var t := elapsed / (.32 if heavy else .26)
	if t >= 1.:
		bending = false
		for mat in eyes:
			mat.set_shader_parameter("blink",0.)
		active = hold > 0. or not held.is_empty() or not shove.is_zero_approx()
		return
	steer = Basis.IDENTITY
	if not heading.is_zero_approx():
		var local := axes.transposed()*rig.global_basis.orthonormalized().inverse()*heading
		steer = Basis(Vector3.UP,atan2(-local.x,-local.z))
	var recoil := smoothstep(0.,.24,t)*(1.-smoothstep(.24,.79,t))
	var follow := smoothstep(.10,.36,t)*(1.-smoothstep(.36,1.,t))
	var kick := recoil-.33*follow
	recoil *= force
	follow *= force
	kick *= force
	# All rigs face +Z. Leave the root and all planted feet untouched.
	if prism:
		# A sharp crown snap, followed by the heavy mantle and loose gauntlets.
		_bend("Mantle",Vector3(-.12*kick,.105*side*recoil,.054*side*kick),.084*recoil)
		_bend("Crown",Vector3(-.25*kick,.24*side*recoil,-.14*side*follow),.05*kick)
		for s in [-1,1]:
			var suffix := ".R" if s<0 else ".L"
			_bend("Shoulder"+suffix,Vector3(.09*follow,0.,s*.11*follow))
			_bend("Fist"+suffix,Vector3(-.19*kick,.09*s*follow,0.))
	elif conductor:
		# The mask recoils first, then the counter-rotating glass wheels
		# and three pairs of elbows catch up. Keep the attack clock running.
		_bend("Root",Vector3(-.105*kick,.12*side*recoil,.045*side*kick),.12*recoil)
		_bend("Mask",Vector3(-.33*kick,.31*side*recoil,-.23*side*follow),.09*kick)
		_bend("Wheel0",Vector3(.1*follow,0.,.32*side*follow))
		_bend("Wheel1",Vector3(-.07*follow,0.,-.18*side*follow))
		for tier in 3:
			var lag := lerpf(kick,follow,tier*.5)
			_bend("Elbow1_"+str(tier),Vector3(-.17*lag,.14*recoil,.18*lag))
			_bend("Elbow-1_"+str(tier),Vector3(-.17*lag,-.14*recoil,-.18*lag))
	elif black_dragon:
		# Ripple up the long neck and snap the jaw back on the return.
		_bend("Chest",Vector3(-.052*kick,.056*side*recoil,0.),.052*recoil)
		_bend("Neck1",Vector3(-.095*kick,side*.116*recoil,-.06*side*kick))
		_bend("Neck3",Vector3(-.14*kick,side*.11*follow,0.))
		_bend("Head",Vector3(-.21*kick,.12*side*follow,.13*side*recoil),.066*kick)
		_bend("Jaw",Vector3(.28*follow,0.,0.))
		_bend("Wing_Arm_L",Vector3(0.,0.,-.11*follow))
		_bend("Wing_Arm_R",Vector3(0.,0.,.11*follow))
	elif not anchors.is_empty():
		if chest>=0:
			_impulse(chest,kick,side*recoil,.48)
		for index in anchors:
			_impulse(index,kick,side*follow,.79 if chest>=0 else 1.)
	elif eyes:
		var blink := -1.+2.*smoothstep(.15,.31,t)-smoothstep(.32,.93,t)
		for mat in eyes:
			mat.set_shader_parameter("blink",blink)
		_bend("Chest",Vector3(-.083*kick,side*.092*recoil,0.),.13*recoil)
		_bend("Mask",Vector3(-.23*kick,side*.17*follow,.084*side*recoil),.082*kick)
		_bend("Jaw",Vector3(-.27*follow,0.,0.))
	elif wyrm:
		# The buried base holds fast as the neck recoils. The two blades
		# and the mandible react a few frames behind the cranium.
		_bend("Coil4",Vector3(-.085*kick,0.,.069*side*recoil),.088*recoil)
		_bend("Cranium",Vector3(-.18*kick,side*.17*recoil,-.08*side*follow),.14*recoil)
		_bend("Mandible",Vector3(.28*follow,0.,0.))
		_bend("Sickle.L",Vector3(.14*follow,-.19*follow,0.))
		_bend("Sickle.R",Vector3(.14*follow,.19*follow,0.))
	elif collector:
		_bend("Chest",Vector3(-.092*kick,side*.091*recoil,0.),.13*recoil)
		_bend("Head",Vector3(-.22*kick,side*.16*follow,.07*side*recoil),.105*kick)
		_bend("Plume",Vector3(-.34*follow,0.,-.18*side*follow))
		_bend("Cravat",Vector3(.32*follow,0.,side*.1*recoil))
	elif king:
		_bend("Chest",Vector3(-.084*kick,side*.091*recoil,0.),.08*recoil)
		_bend("Head",Vector3(-.16*kick,.12*side*follow,.07*side*recoil))
		for s in [-1,1]:
			_bend("Ear"+str(s),Vector3(-.23*follow,0.,s*.14*follow))
	elif beetle:
		_bend("Mask",Vector3(-.32*kick,.25*side*recoil,.12*side*follow),.26*recoil)
		for s in [-1,1]:
			_bend("Sickle"+str(s),Vector3(-.13*follow,s*.27*follow,0.))
			_bend("Wing"+str(s),Vector3(-.17*follow,0.,s*.13*follow))
	else:
		_bend("Neck",Vector3(-.18*kick,side*.12*recoil,0.),.095*recoil)
		_bend("Head",Vector3(-.15*kick,side*.16*follow,side*.14*follow))
		_bend("Jaw",Vector3(.17*follow,0.,0.))

## Move and lean the whole body about its feet, away from the blow.
func _shift(rig: Skeleton3D) -> void:
	var inverse := rig.global_basis.inverse()
	var offset := inverse*shove
	var axis := (inverse*Vector3.UP.cross(shove)).normalized()
	var lean := Transform3D(Basis(axis,minf(.17,shove.length()/tall*1.1)),offset)
	for root in roots:
		rig.set_bone_global_pose(root,lean*rig.get_bone_global_pose(root))

func _bend(bone: String, angles: Vector3, back := 0.) -> void:
	var rig := get_skeleton()
	var index := rig.find_bone(bone)
	var pose := rig.get_bone_global_pose(index)
	var turn := steer if bone in STEERED else Basis.IDENTITY
	pose.basis = turn*Basis.from_euler(angles)*turn.transposed()*pose.basis
	pose.origin -= turn.z*back
	rig.set_bone_global_pose(index,pose)

func _impulse(index: int, kick: float, twist: float, weight: float) -> void:
	var rig := get_skeleton()
	var pose := rig.get_bone_global_pose(index)
	var turn := Vector3(-.21*kick,.128*twist,.087*twist)*weight
	var frame := axes*steer
	pose.basis = frame*Basis.from_euler(turn)*frame.transposed()*pose.basis
	pose.origin -= frame.z*retreat*kick*weight
	rig.set_bone_global_pose(index,pose)
