extends SkeletonModifier3D
## Additive choreography over the character's planted attack clips. Runs before
## wrist alignment so the two-handed grips follow both palms through the turn.
const ACTIONS := ["rend","flurry","execute","gouge","shatter","bonk",
	"waraxe_blood_rush","impale","harvest","lunge"]
const Tuning := preload("res://scripts/combat_tuning.gd")
const Arrow := preload("res://scripts/bow_arrow.gd")
var actor: CharacterBody3D
var action := ""
var left := false # which fist strikes next

## Bare hands have no clip of their own. This one is only a clock, the fists are
## drawn over the idle pose.
static func install(library: AnimationLibrary) -> void:
	if library.has_animation("Punch"):
		return
	var clip := library.get_animation("Idle").duplicate() as Animation
	clip.length = 0.8
	clip.loop_mode = Animation.LOOP_NONE
	library.add_animation("Punch",clip)

func _turn(sk: Skeleton3D, bone: String, axis: Vector3, angle: float) -> void:
	var index := sk.find_bone(bone)
	var pose := sk.global_transform * sk.get_bone_global_pose(index)
	var local := (pose.basis.inverse() * axis).normalized()
	sk.set_bone_pose_rotation(index,sk.get_bone_pose_rotation(index) * Quaternion(local,angle))

func _process_modification_with_delta(_delta: float) -> void:
	if not actor._attacking:
		return
	if actor._attack_clip == "Punch":
		if action.is_empty():
			_punch(actor.attack_progress(),actor.impact_phase())
		return
	# Basic cuts have no choreography of their own. Widen them into a flat arc.
	if action.is_empty() and actor._attack_clip not in ["1H_Slash","SwordShield","2H_Slash"]:
		return
	var t: float = actor.attack_progress()
	if action in ["mine","chop"]:
		return # gather_rig.gd
	var contact: float = actor.impact_phase()
	if action in Arrow.SKILLS:
		_draw_bow(t,contact)
		return
	var x := t / contact
	var draw := smoothstep(0.0,0.55,x) * (1.0 - smoothstep(0.56,0.97,x))
	var drive := smoothstep(0.55,1.0,x) * (1.0 - smoothstep(contact,1.0,t))
	var sweep := drive - draw
	var twist := 0.0
	var lean := 0.0
	var roll := 0.0
	var lift := 0.0
	var elbow := 0.0
	match action:
		"":
			twist = Tuning.swing_twist * sweep
			lean = 0.16 * drive
			roll = 0.1 * sweep
		"rend": # rising diagonal rip
			twist = 0.32 * sweep
			roll = -0.24 * sweep
			lift = 0.36 * drive
		"flurry": # three rapid reversals
			var beat := sin(x * PI * 5.0) * (draw + drive)
			twist = 0.24 * beat
			lift = 0.26 * beat
			elbow = 0.44 * beat
		"execute": # overhead lift and heavy downward finish
			# Mostly sideways: a straight chop is foreshortened from above.
			twist = 0.46 * sweep
			lean = 0.3 * drive - 0.2 * draw
			lift = 0.38 * draw - 0.16 * drive
		"gouge": # low hook across the body
			twist = 0.52 * sweep
			roll = 0.26 * drive
			elbow = 0.54 * drive
			lean = 0.21 * draw
		"shatter": # wind the chain wide before snapping it down
			roll = -0.28 * draw
			twist = 0.46 * sweep
			lift = 0.54 * sin(x * PI) * draw
			lean = 0.27 * drive
		"bonk": # tight elbow-led hammer blow
			elbow = 0.95 * draw - 0.31 * drive
			lift = 0.39 * draw
			lean = 0.24 * drive
		"waraxe_blood_rush":
			twist = 0.62 * sweep
			lean = 0.32 * (draw + drive)
			roll = -0.22 * drive
		"impale":
			var jab := sin(x * PI * 5.0) * draw
			lean = 0.21 * drive + 0.12 * jab
			elbow = 0.33 * jab
			roll = 0.12 * sweep
		"harvest": # broad waist-high reap
			twist = 0.74 * sweep
			lean = 0.16 * (drive + draw)
			roll = 0.18 * sweep
		"lunge":
			lean = 0.42 * drive - 0.12 * draw
			twist = -0.22 * drive
			elbow = 0.43 * draw
	var sk := get_skeleton()
	var frame: Basis = actor._pivot.global_basis.orthonormalized()
	if not action.is_empty():
		twist *= Tuning.skill_exaggeration
		roll *= Tuning.skill_exaggeration
	_turn(sk,"Spine2",frame.y,twist)
	_turn(sk,"Spine2",frame.x,lean)
	_turn(sk,"Spine2",frame.z,roll)
	_turn(sk,"Head",frame.y,-twist * 0.62)
	_turn(sk,"Head",frame.x,-lean * 0.55)
	_turn(sk,"RightArm",frame.x,-lift)
	_turn(sk,"RightForeArm",frame.x,-elbow)
	if actor._attack_clip in ["Thrust","2H_Slash"]:
		_turn(sk,"LeftArm",frame.x,-lift)
		_turn(sk,"LeftForeArm",frame.x,-elbow)


func _punch(t: float, contact: float) -> void:
	var sk := get_skeleton()
	var frame: Basis = actor._pivot.global_basis.orthonormalized()
	var weight := smoothstep(0.0,0.22,t) * (1.0 - smoothstep(0.72,0.98,t))
	var drive := pow(clampf((t - contact * 0.55) / (contact * 0.45),0.0,1.0),2.0) * (1.0 - smoothstep(contact + 0.1,0.86,t))
	var draw := weight * (1.0 - drive)
	var side := -1.0 if left else 1.0
	_turn(sk,"Spine2",frame.y,side * (0.62 * drive - 0.34 * draw))
	_turn(sk,"Spine2",frame.x,0.24 * drive + 0.05 * draw)
	_turn(sk,"Head",frame.y,-side * (0.4 * drive - 0.22 * draw))
	_turn(sk,"Head",frame.x,-0.14 * drive)
	for hand in ["Right","Left"]:
		if hand == "Left" and actor._shield != null:
			continue
		var out := -1.0 if hand == "Right" else 1.0
		var wrist := sk.find_bone(hand + "Hand")
		var shoulder := (sk.global_transform * sk.get_bone_global_pose(sk.find_bone(hand + "Arm"))).origin
		# Fists wait in front of the chest. The striking one starts at the ribs.
		var fist := shoulder + frame * Vector3(-0.08 * out,-0.02,0.36)
		if (hand == "Left") == left:
			var chin: Vector3 = actor._pivot.global_position + frame.z * 1.2
			chin.y = shoulder.y + 0.04
			fist = (shoulder + frame * Vector3(0.1 * out,-0.26,0.1)).lerp(chin,drive)
		var pose := (sk.global_transform * sk.get_bone_global_pose(wrist)).basis.orthonormalized()
		# Knuckles forward, palm down.
		var goal := Basis(frame.x,frame.z,-frame.y)
		sk.set_bone_pose_rotation(wrist,sk.get_bone_pose_rotation(wrist) * Quaternion.IDENTITY.slerp((pose.inverse() * goal).get_rotation_quaternion(),weight))
		actor._holder._fit_support_arm(wrist,fist,Vector3.ZERO,weight,frame * Vector3(0.5 * out,-0.8,-0.3))


func _draw_bow(t: float, contact: float) -> void:
	var great := action == Arrow.GREAT
	var release := contact * Arrow.release_phase(action)
	var draw := smoothstep(0.0,release*0.68,t) * (1.0-smoothstep(release,release+0.12,t))
	var snap := smoothstep(release-0.045,release+0.09,t) * (1.0-smoothstep(contact,0.94,t))
	var frame: Basis = actor._pivot.global_basis.orthonormalized()
	var sk := get_skeleton()
	var roll := 0.07*draw if great else -0.32*draw + 0.17*snap
	var lean := -0.15*draw + 0.07*snap if great else 0.19*draw
	_turn(sk,"Spine2",frame.z,roll)
	_turn(sk,"Spine2",frame.x,lean)
	_turn(sk,"Head",frame.z,-roll*0.8)
	_turn(sk,"Head",frame.x,-lean*0.7)
	_turn(sk,"LeftArm",frame.y,-0.25*draw + (0.41 if great else 0.62)*snap)
	_turn(sk,"LeftForeArm",frame.x,-0.23*draw + 0.32*snap)
	_turn(sk,"RightArm",frame.x,lean * -0.86)
