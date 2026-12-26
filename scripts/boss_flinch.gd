extends SkeletonModifier3D
## Short additive reaction over the live gait or sampled attack. Skeleton3D
## restores the underlying pose after the skin and attachments have updated.
var eyes: Array[ShaderMaterial] = []
var wyrm := false
var collector := false
var king := false
var beetle := false
var heavy := false
var anchors: Array[int] = []
var chest := -1
var retreat := 0.
var axes := Basis.IDENTITY
var elapsed := 0.
var side := 1.

func setup(species: String) -> void:
	wyrm = species == "vorrakh"
	collector = species == "veyl"
	king = species == "kharoz"
	beetle = species == "orivane"
	heavy = species == "rimefang"
	active = false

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

func reset() -> void:
	active = false
	for mat in eyes:
		mat.set_shader_parameter("blink",0.)

func strike() -> void:
	# Several damage records in one frame should read as one clean impulse.
	if active and elapsed < .14:
		return
	side = -side
	elapsed = 0.
	for mat in eyes:
		mat.set_shader_parameter("blink",-1.)
	active = true

func _process_modification_with_delta(delta: float) -> void:
	elapsed += delta
	var t := elapsed / (.32 if heavy else .26)
	if t >= 1.:
		reset()
		return
	var recoil := smoothstep(0.,.24,t)*(1.-smoothstep(.24,.79,t))
	var follow := smoothstep(.10,.36,t)*(1.-smoothstep(.36,1.,t))
	var kick := recoil-.33*follow
	# All rigs face +Z. Leave the root and all planted feet untouched.
	if not anchors.is_empty():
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

func _bend(bone: String, angles: Vector3, back := 0.) -> void:
	var rig := get_skeleton()
	var index := rig.find_bone(bone)
	var pose := rig.get_bone_global_pose(index)
	pose.basis = Basis.from_euler(angles)*pose.basis
	pose.origin.z -= back
	rig.set_bone_global_pose(index,pose)

func _impulse(index: int, kick: float, twist: float, weight: float) -> void:
	var rig := get_skeleton()
	var pose := rig.get_bone_global_pose(index)
	var turn := Vector3(-.21*kick,.128*twist,.087*twist)*weight
	pose.basis = axes*Basis.from_euler(turn)*axes.transposed()*pose.basis
	pose.origin -= axes.z*retreat*kick*weight
	rig.set_bone_global_pose(index,pose)
