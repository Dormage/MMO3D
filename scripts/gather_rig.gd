extends SkeletonModifier3D
## Puts the gathering stroke on the body: hips, planted feet and torso here, the
## hands and the tool in weapon_holder.gd, which reads `tool` afterwards.
## `weight` fades the whole stroke in and out, so stopping at any moment
## returns to whatever the character does next without a jump.
const Motion := preload("res://scripts/gather_motion.gd")
const TOOLS := {"mine":"pickaxe","chop":"woodcutting_axe"}
var actor: CharacterBody3D
var weight := 0.
var mining := false
var tool := Transform3D.IDENTITY # world space
var slide := 0.
var seed := 0
var aim := Vector2.ZERO # extra reach and height of this resource
var seconds := 1.
var _amount := 0.
var _phase := 1.
var _hold := 0.
var _shown := PackedFloat32Array()
var _from := PackedFloat32Array()
var _mix := 1.
var _gripping := false

func begin(ore: bool, swing_seed: int, offset: Vector2, duration: float) -> void:
	if ore != mining:
		_amount = 0.
	mining = ore
	seed = swing_seed
	aim = offset
	seconds = duration

func working() -> bool:
	return actor._attacking and actor.melee_motion.action in TOOLS

## World position of the working edge, once the hands are placed.
func bite() -> Vector3:
	return actor._holder.global_transform*Motion.BITE["mine" if mining else "chop"]

func _process_modification_with_delta(delta: float) -> void:
	if actor.inspection_freeze:
		delta = 0.
	var active := working()
	if active:
		var t: float = actor.attack_progress()
		# A swing that starts anywhere but the end of the last one blends over.
		if _amount > 0. and not _shown.is_empty() and absf(wrapf(t-_phase,-.5,.5)) > .08:
			_from = _shown.duplicate()
			_mix = 0.
		_phase = t
		_hold = .22
		_amount = minf(1.,_amount+delta/.2)
	else:
		# The next swing arrives a moment after this one ends. Flow on into it.
		var ended: bool = _hold > 0. and (_phase > .95 or _phase < .1 and _hold < .22) and not actor.defeated
		_hold -= delta
		if ended:
			if _phase > .95 or _phase < .08:
				_phase = fposmod(_phase+delta/seconds,1.)
		else:
			_hold = 0.
			_amount = maxf(0.,_amount-delta/.26)
	if _amount > 0. and actor.equipment.main_hand[0] != TOOLS["mine" if mining else "chop"]:
		_amount = 0.
	weight = smoothstep(0.,1.,_amount)
	_fingers()
	if weight <= 0.:
		_shown = PackedFloat32Array()
		return
	var pose := Motion.pose(_phase,mining)
	Motion.vary(pose,_phase,mining,seed)
	var blow := Motion.strike(_phase)
	pose[Motion.Z] += aim.x*blow
	pose[Motion.HIP_Z] += aim.x*.45*blow
	pose[Motion.Y] += aim.y*blow
	pose[Motion.HIP_Y] += minf(aim.y,0.)*.35*blow
	# The shaft rings for a moment after it lands.
	var since := (_phase-Motion.CONTACT)*seconds
	if since > 0.:
		var ring := exp(-since*17.)*sin(since*74.)
		pose[Motion.SWING] += ring*(.10 if mining else .035)
		pose[Motion.LEAN] -= ring*.035
	if _mix < 1.:
		_mix = minf(1.,_mix+delta/.14)
		var blend := smoothstep(0.,1.,_mix)
		for i in pose.size():
			pose[i] = lerpf(_from[i],pose[i],blend)
	_shown = pose
	_apply(pose)

func _fingers() -> void:
	var on := weight > .5
	if on:
		actor._grip_pose.left = true
	elif _gripping:
		actor._grip_pose.left = actor._is_bow or actor._shield != null
	_gripping = on

func _apply(p: PackedFloat32Array) -> void:
	var sk := get_skeleton()
	var facing: Basis = actor._pivot.global_basis.orthonormalized()
	var feet := Transform3D(facing,Vector3(actor._pivot.global_position.x,actor.global_position.y,actor._pivot.global_position.z))
	var soles := {}
	for side: String in ["Left","Right"]:
		soles[side] = sk.global_transform*sk.get_bone_global_pose(sk.find_bone(side+"Foot"))
	# Weight moves over the feet, then the hips lead the shoulders round.
	var hips := sk.find_bone("Hips")
	var shift := facing*Vector3(p[Motion.HIP_X],p[Motion.HIP_Y],p[Motion.HIP_Z])*weight
	sk.set_bone_pose_position(hips,sk.get_bone_pose_position(hips)+sk.global_basis.inverse()*shift)
	_turn(sk,"Hips",facing.y,p[Motion.HIP_YAW])
	_turn(sk,"Hips",facing.x,p[Motion.HIP_PITCH])
	for bone: String in ["Spine","Spine1","Spine2"]:
		_turn(sk,bone,facing.y,(p[Motion.TWIST]-p[Motion.HIP_YAW]*.4)/3.)
		_turn(sk,bone,facing.x,p[Motion.LEAN]/3.)
		_turn(sk,bone,facing.z,p[Motion.ROLL]/3.)
	# Eyes stay on the resource.
	var yaw := p[Motion.TWIST]+p[Motion.HIP_YAW]*.6
	for bone: String in ["Neck","Head"]:
		_turn(sk,bone,facing.y,-yaw*.38)
		_turn(sk,bone,facing.x,-(p[Motion.LEAN]+p[Motion.HIP_PITCH])*.26)
	# A staggered stance: left foot leads, right foot drives and rolls up.
	var step := sin(PI*weight)*.07
	var stance := {"Left":Vector3(.03,0,.17),"Right":Vector3(-.02,p[Motion.HEEL],-.10)}
	for side: String in soles:
		var goal: Transform3D = soles[side]
		goal.origin += facing*(stance[side]*weight)+Vector3.UP*step*(1. if side=="Left" else .5)
		if side == "Right":
			goal.basis = Basis(facing.x,p[Motion.HEEL]*3.2*weight)*goal.basis
		_plant(sk,side,goal,facing)
	tool = feet*Motion.handle(p,mining)
	slide = p[Motion.SLIDE]

func _turn(sk: Skeleton3D, bone: String, axis: Vector3, angle: float) -> void:
	var index := sk.find_bone(bone)
	var world := (sk.global_transform*sk.get_bone_global_pose(index)).basis
	sk.set_bone_pose_rotation(index,sk.get_bone_pose_rotation(index)*Quaternion((world.inverse()*axis).normalized(),angle*weight))

## Two bone leg solve. The knee keeps pointing where the body faces. The leg
## bones are stretched along their length, so the shin's reach depends on the
## knee: a few rounds settle it.
func _plant(sk: Skeleton3D, side: String, goal: Transform3D, facing: Basis) -> void:
	var thigh := sk.find_bone(side+"UpLeg")
	var shin := sk.find_bone(side+"Leg")
	var foot := sk.find_bone(side+"Foot")
	var hip := _at(sk,thigh).origin
	var a := hip.distance_to(_at(sk,shin).origin)
	var reach := goal.origin-hip
	var line := reach.normalized()
	var bend := (_at(sk,shin).origin-hip).slide(line)*.25+facing*Vector3(.12 if side=="Left" else -.12,0,1.)*.1*weight
	bend = bend.slide(line).normalized()
	var b := _at(sk,shin).origin.distance_to(_at(sk,foot).origin)
	for i in 7:
		var knee := _at(sk,shin).origin
		b = lerpf(b,knee.distance_to(_at(sk,foot).origin),.6)
		var span := clampf(reach.length(),absf(a-b)+.001,a+b-.001)
		var along := (a*a-b*b+span*span)/(2.*span)
		var joint := hip+line*along+bend*sqrt(maxf(0.,a*a-along*along))
		_swing(sk,thigh,knee-hip,joint-hip)
		_swing(sk,shin,_at(sk,foot).origin-_at(sk,shin).origin,hip+line*span-_at(sk,shin).origin)
	var now := _at(sk,foot).basis
	sk.set_bone_pose_rotation(foot,sk.get_bone_pose_rotation(foot)*(now.inverse()*goal.basis).orthonormalized().get_rotation_quaternion())

func _at(sk: Skeleton3D, index: int) -> Transform3D:
	return sk.global_transform*sk.get_bone_global_pose(index)

func _swing(sk: Skeleton3D, index: int, from: Vector3, to: Vector3) -> void:
	var inverse := _at(sk,sk.get_bone_parent(index)).basis.inverse()
	sk.set_bone_pose_rotation(index,Quaternion((inverse*from).normalized(),(inverse*to).normalized())*sk.get_bone_pose_rotation(index))
