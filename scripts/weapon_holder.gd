extends SkeletonModifier3D
## Runs in the skeleton modifier stack after the arm and finger poses.
## The GLBs use +Y along the weapon. The hand uses X across the knuckles,
## +Y toward the fingers and +Z into the palm.

@export var bone := "RightHand"
## Euler rotation (Godot's default YXZ order) in bone space. Zero = blade along
## the hand's +Y, i.e. continuing the forearm. Used only when the clip map below
## has neither the current clip nor a "default" entry.
@export var grip_rotation_deg := Vector3.ZERO
## Per-clip bone-space grip overrides, keyed by the AnimationPlayer's current
## clip name. "default" applies to any clip without its own entry.
@export var grip_rotation_by_clip: Dictionary = {
	"Idle": Vector3(-11.247, 4.229, -41.112),
	"default": Vector3.ZERO,
}
## Translation in bone space. The weapon GLBs already put the grip centre at
## (0,0,0), so 0 is correct for them; a model whose grip origin is not the hand
## point can be slid along +Y (wrist -> knuckles) or across the palm here.
@export var grip_offset := Vector3.ZERO
## Optional explicit AnimationPlayer; empty = the first one above the skeleton.
@export var animation_player_path: NodePath

const PALM := Vector3(0, 0.066, 0.035)
var actor: CharacterBody3D
var _spine := -1
var _mount: Transform3D
var pivot: Node3D
var shield_motion: SkeletonModifier3D
var melee_motion: SkeletonModifier3D
var gather_rig: SkeletonModifier3D
var cast_motion: RefCounted
var motion := ""
var design := ""
var _sk: Skeleton3D
var _idx := -1
var _ap: AnimationPlayer


func _ready() -> void:
	var p := get_parent()
	while p != null and _sk == null:
		if p is Skeleton3D:
			_sk = p as Skeleton3D
		p = p.get_parent()
	if _sk == null:
		push_warning("weapon_holder: no Skeleton3D ancestor")
		set_process(false)
		return
	_spine = _sk.find_bone("Spine2")
	actor.equipment_changed.connect(_refresh_mount)
	_idx = _sk.find_bone(bone)
	if _idx < 0:
		push_warning("weapon_holder: bone %s not found" % bone)
		set_process(false)
		return
	_ap = _find_animation_player()
	if _ap == null:
		push_warning("weapon_holder: no AnimationPlayer found; clip overrides disabled")
	_update()


func _find_animation_player() -> AnimationPlayer:
	if not animation_player_path.is_empty():
		return get_node_or_null(animation_player_path) as AnimationPlayer
	var n: Node = _sk
	while n != null:
		var ap := n.get_node_or_null("AnimationPlayer") as AnimationPlayer
		if ap != null:
			return ap
		n = n.get_parent()
	return null


## Clip name currently driving the skeleton, or "" if none.
func current_clip() -> String:
	if _ap == null:
		return ""
	var name := _ap.current_animation
	if name.is_empty():
		name = _ap.assigned_animation
	return name


## Bone-space grip rotation for the clip that is playing now.
func active_grip_rotation_deg() -> Vector3:
	var clip := current_clip()
	if not clip.is_empty() and grip_rotation_by_clip.has(clip):
		return grip_rotation_by_clip[clip]
	if grip_rotation_by_clip.has("default"):
		return grip_rotation_by_clip["default"]
	return grip_rotation_deg


func _process_modification_with_delta(_delta: float) -> void:
	_update()


## World transform the weapon should use. Public so tests can compare against
## the node's actual global_transform.
func bone_world_transform() -> Transform3D:
	if _sk == null or _idx < 0:
		return Transform3D()
	return _sk.global_transform * _sk.get_bone_global_pose(_idx)


func grip_basis() -> Basis:
	var r := active_grip_rotation_deg()
	return Basis.from_euler(Vector3(
			deg_to_rad(r.x),
			deg_to_rad(r.y),
			deg_to_rad(r.z)))


func _update() -> void:
	if _sk == null or _idx < 0:
		return
	if _ap == null:
		_ap = _find_animation_player()
	# get_bone_global_pose() recomputes a dirty chain, so this is never a frame
	# behind the skinned mesh after process_after_animation has ordered us last.
	var hand := bone_world_transform()
	var pose := hand * Transform3D(grip_basis(), grip_offset)
	if pivot != null:
		var frame := pivot.global_basis.orthonormalized()
		var clip := current_clip()
		var progress := 0.0
		if _ap != null and not _ap.current_animation.is_empty():
			progress = _ap.current_animation_position / maxf(_ap.current_animation_length, 0.001)
		if gather_rig and gather_rig.weight > 0. and visible:
			_gather_pose(frame)
			return
		var action_weight := 0.0
		if clip == motion:
			action_weight = smoothstep(0.0, 0.16, progress) * (1.0 - smoothstep(0.84, 1.0, progress))
		match motion:
			"1H_Slash", "SwordShield":
				var carry := frame * Basis(Vector3.RIGHT, 1.95) * Basis(Vector3.BACK, 0.33)
				pose.basis = carry.slerp(pose.basis.orthonormalized(), action_weight)
			"BowShot":
				# Carry the bow alongside the leg. Follow the animated grip in the
				# forward/up plane so the thumb stays on the same limb throughout
				# the stride. Ignore tiny breathing tilts to keep it level at rest.
				var grip := hand.basis.x.normalized()
				var lift := atan2(grip.dot(frame.y), grip.dot(frame.z))
				lift *= smoothstep(0.05, 0.20, absf(lift))
				var pitch := PI * 0.5 - lift
				var draw := smoothstep(0.0, 0.22, progress) * (1.0 - smoothstep(0.76, 1.0, progress)) if clip == motion else 0.0
				var cant := 0.0
				if melee_motion and melee_motion.action == "rbow_silencing_arrow":
					cant = -0.79 * smoothstep(0.0,0.2,progress) * (1.0-smoothstep(0.32,0.76,progress))
				pose.basis = frame * Basis(Vector3.RIGHT, pitch * (1.0 - draw)) * Basis(Vector3.BACK, cant * draw)
			"Shield":
				var weight: float = shield_motion.raised if shield_motion else 0.0
				if weight > 0.0:
					var upper := _sk.find_bone("LeftArm")
					var shoulder := _sk.global_transform * _sk.get_bone_global_pose(upper)
					var offset: Vector3 = shield_motion.palm_offset()
					offset.z -= 0.115 * shield_motion.recoil
					# A zero slide axis constrains the palm in all three dimensions.
					_fit_support_arm(_idx,shoulder.origin + frame * offset,Vector3.ZERO,weight)
					hand = bone_world_transform()
				pose.basis = frame * Basis(Vector3.UP, PI + 0.48*(1.0-weight))
				pose.origin = hand * PALM - pose.basis.z * 0.065
			"Cast":
				var angles: Vector4 = cast_motion.staff if clip == motion and cast_motion else Vector4.ZERO
				pose.basis = frame * Basis(Vector3.BACK, angles.y) * Basis(Vector3.RIGHT, 0.14 + angles.x)
			"Thrust", "2H_Slash":
				var carry := frame * Basis(Vector3.BACK, 0.22) * Basis(Vector3.RIGHT, 0.63)
				if action_weight > 0.0:
					var other_idx := _sk.find_bone("LeftHand")
					var other := _sk.global_transform * _sk.get_bone_global_pose(other_idx)
					var axis := ((other * PALM) - (hand * PALM)).normalized()
					if motion == "2H_Slash":
						axis = -axis
					if not axis.is_zero_approx():
						# Refine the line through both palms after wrist rotation.
						for i in 3:
							var support := _aligned_hand(other, axis)
							var primary := _aligned_hand(hand, axis)
							var direction := (support * PALM - primary * PALM).normalized()
							if not direction.is_zero_approx():
								axis = direction if motion == "Thrust" else -direction
						if motion == "Thrust" and melee_motion and melee_motion.action in ["impale","lunge"]:
							# Keep the point in line through contact, before fitting the support hand.
							var extension := smoothstep(0.26,0.44,progress) * (1.0-smoothstep(0.55,0.73,progress))
							var aim := (frame.z - frame.y * 0.16).normalized()
							axis = axis.slerp(aim,extension).normalized()
						pose.basis = Basis(Quaternion(pose.basis.y.normalized(), axis)) * pose.basis
						if visible:
							_align_wrist(other_idx, other, axis, action_weight)
							var origin := _aligned_hand(hand, axis) * PALM
							_fit_support_arm(other_idx, origin, axis, action_weight)
				pose.basis = carry.slerp(pose.basis.orthonormalized(), action_weight)
		if design == "scythe":
			pose.basis *= Basis(Vector3.UP, PI)
		var stow: float = actor.carry.shield if motion == "Shield" else actor.carry.weapon
		if visible and stow > 0.:
			_back_pose(pose,stow)
			return
		if visible and motion != "Shield":
			_align_wrist(_idx, hand, pose.basis.y.normalized(), 1.0)
			pose.origin = bone_world_transform() * PALM + hand.basis * grip_offset
	global_transform = pose


func _refresh_mount() -> void:
	if pivot:
		_mount = preload("res://scripts/back_carry.gd").mount(actor.equipment,design,motion == "Shield")


# Reach around the outside of the shoulder, release the grip, then let
# the arm relax. Reversing mid-draw follows the exact same path back.
func _back_pose(held: Transform3D, t: float) -> void:
	var chest := _sk.global_transform * _sk.get_bone_global_pose(_spine)
	var guard := motion == "Shield"
	var mount := chest * _mount
	if t >= 1.:
		global_transform = mount
		return
	var side := 1. if guard else -1.
	var reach := smoothstep(.0,.56,t)*(1.-smoothstep(.68,1.,t))
	var sweep := smoothstep(.0,.72,t)
	var around := sin(PI*sweep)
	var socket := chest * Vector3(side*.24,.08 if not guard else -.13,-.235)
	var outward := chest.basis * Vector3(side*.32,.16,.03)*around
	var basis := held.basis.slerp(mount.basis,sweep)
	var pole := chest.basis * Vector3(side,-.28,.32)
	if not guard:
		# Keep the thumb on the same end of the handle as the blade swings
		# past perpendicular. Picking the nearest axis mid-arc flips the wrist.
		var hand := bone_world_transform()
		var grip := _aligned_hand(hand,held.basis.y)
		var target := (basis * held.basis.inverse() * grip.basis).orthonormalized()
		var turn := (hand.basis.inverse()*target).orthonormalized().get_rotation_quaternion()
		var relax := smoothstep(.67,.90,t)
		_sk.set_bone_pose_rotation(_idx,_sk.get_bone_pose_rotation(_idx)*turn.slerp(Quaternion.IDENTITY,relax))
	_fit_support_arm(_idx,socket+outward,Vector3.ZERO,reach,pole)
	var palm := bone_world_transform()*PALM
	if guard:
		palm -= basis.z*.065
	global_transform = Transform3D(basis,palm.lerp(mount.origin,smoothstep(.43,.78,t)))


func _gather_pose(frame: Basis) -> void:
	var weight: float = gather_rig.weight
	var handle: Transform3D = gather_rig.tool
	var slide: float = gather_rig.slide
	var carry := frame*Basis(Vector3.BACK,.22)*Basis(Vector3.RIGHT,.63)
	var basis := carry.slerp(handle.basis,weight)
	# The upper hand guides and slides down the shaft, the lower one holds the butt.
	_align_wrist(_idx,bone_world_transform(),basis.y,1.)
	_fit_support_arm(_idx,handle.origin+basis.y*slide,Vector3.ZERO,weight,frame*Vector3(-1,-.75,-.38))
	global_transform = Transform3D(basis,bone_world_transform()*PALM-basis.y*slide*weight)
	var lower := _sk.find_bone("LeftHand")
	_align_wrist(lower,_sk.global_transform*_sk.get_bone_global_pose(lower),basis.y,weight)
	_fit_support_arm(lower,global_position-basis.y*.15,Vector3.ZERO,weight,frame*Vector3(1,-.75,-.38))


func _aligned_hand(hand: Transform3D, axis: Vector3) -> Transform3D:
	var across := hand.basis.x.normalized()
	if across.dot(axis) < 0.0:
		axis = -axis
	return Transform3D(Basis(Quaternion(across, axis)) * hand.basis, hand.origin)


func _align_wrist(idx: int, hand: Transform3D, axis: Vector3, weight: float) -> void:
	var target := _aligned_hand(hand, axis)
	var turn := (hand.basis.inverse() * target.basis).orthonormalized().get_rotation_quaternion()
	var delta := Quaternion.IDENTITY.slerp(turn, weight)
	_sk.set_bone_pose_rotation(idx, _sk.get_bone_pose_rotation(idx) * delta)

# Preserve the animated elbow plane and arm lengths. Only move the support
# wrist perpendicular to the shaft, so it can still slide along the grip.
func _fit_support_arm(wrist: int, origin: Vector3, axis: Vector3, weight: float, pole := Vector3.ZERO) -> void:
	var fore := _sk.get_bone_parent(wrist)
	var upper := _sk.get_bone_parent(fore)
	var shoulder := _sk.global_transform * _sk.get_bone_global_pose(upper)
	var elbow := _sk.global_transform * _sk.get_bone_global_pose(fore)
	var hand := _sk.global_transform * _sk.get_bone_global_pose(wrist)
	var palm := hand * PALM
	var offset := palm - origin
	var target := hand.origin - weight * (offset - axis * offset.dot(axis))
	var reach := target - shoulder.origin
	var length_a := elbow.origin.distance_to(shoulder.origin)
	var length_b := hand.origin.distance_to(elbow.origin)
	var distance := clampf(reach.length(), absf(length_a - length_b) + 0.0001, length_a + length_b - 0.0001)
	var direction := reach.normalized()
	var bend := (elbow.origin - shoulder.origin).slide(direction).normalized()
	if not pole.is_zero_approx():
		bend = bend.lerp(pole.slide(direction).normalized(),weight).normalized()
	if bend.is_zero_approx() or direction.is_zero_approx():
		return
	var along := (length_a * length_a - length_b * length_b + distance * distance) / (2.0 * distance)
	var height := sqrt(maxf(0.0, length_a * length_a - along * along))
	var joint := shoulder.origin + direction * along + bend * height
	_aim_segment(upper, elbow.origin - shoulder.origin, joint - shoulder.origin)
	var moved := _sk.global_transform * _sk.get_bone_global_pose(wrist)
	_aim_segment(fore, moved.origin - joint, shoulder.origin + direction * distance - joint)
	var current := _sk.global_transform * _sk.get_bone_global_pose(wrist)
	var restore := (current.basis.inverse() * hand.basis).orthonormalized().get_rotation_quaternion()
	_sk.set_bone_pose_rotation(wrist, _sk.get_bone_pose_rotation(wrist) * restore)


func _aim_segment(idx: int, from: Vector3, to: Vector3) -> void:
	var pose := _sk.global_transform * _sk.get_bone_global_pose(idx)
	var inverse := pose.basis.inverse()
	var turn := Quaternion((inverse * from).normalized(), (inverse * to).normalized())
	_sk.set_bone_pose_rotation(idx, _sk.get_bone_pose_rotation(idx) * turn)
