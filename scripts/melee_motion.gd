extends SkeletonModifier3D
## Additive choreography over the character's planted attack clips. Runs before
## wrist alignment so the two-handed grips follow both palms through the turn.
const Gathering := preload("res://scripts/gather_motion.gd")
const ACTIONS := ["rend","flurry","execute","gouge","shatter","bonk",
	"waraxe_blood_rush","impale","harvest","lunge"]
const Tuning := preload("res://scripts/combat_tuning.gd")
const Arrow := preload("res://scripts/bow_arrow.gd")
var actor: CharacterBody3D
var action := ""

func _turn(sk: Skeleton3D, bone: String, axis: Vector3, angle: float) -> void:
	var index := sk.find_bone(bone)
	var pose := sk.global_transform * sk.get_bone_global_pose(index)
	var local := (pose.basis.inverse() * axis).normalized()
	sk.set_bone_pose_rotation(index,sk.get_bone_pose_rotation(index) * Quaternion(local,angle))

func _process_modification_with_delta(_delta: float) -> void:
	if not actor._attacking:
		return
	# Basic cuts have no choreography of their own. Widen them into a flat arc.
	if action.is_empty() and actor._attack_clip not in ["1H_Slash","SwordShield","2H_Slash"]:
		return
	var t: float = actor.attack_progress()
	if action in ["mine","chop"]:
		var pose := Gathering.torso(t,action=="mine")
		var body := get_skeleton()
		var facing: Basis = actor._pivot.global_basis.orthonormalized()
		for bone in ["Spine","Spine2"]:
			_turn(body,bone,facing.y,pose.y*.5)
			_turn(body,bone,facing.x,pose.x*.5)
			_turn(body,bone,facing.z,pose.z*.5)
		_turn(body,"Head",facing.y,-pose.y*.72)
		_turn(body,"Head",facing.x,-pose.x*.46)
		return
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


func _draw_bow(t: float, contact: float) -> void:
	var great := action == Arrow.GREAT
	var release := contact * Arrow.release_phase(action)
	var draw := smoothstep(0.0,release*0.68,t) * (1.0-smoothstep(release,release+0.12,t))
	var snap := smoothstep(release-0.045,release+0.09,t) * (1.0-smoothstep(contact,0.94,t))
	var frame: Basis = actor._pivot.global_basis.orthonormalized()
	var sk := get_skeleton()
	var roll := -0.07*draw if great else 0.32*draw - 0.17*snap
	var lean := -0.15*draw + 0.07*snap if great else 0.19*draw
	_turn(sk,"Spine2",frame.z,roll)
	_turn(sk,"Spine2",frame.x,lean)
	_turn(sk,"Head",frame.z,-roll*0.8)
	_turn(sk,"Head",frame.x,-lean*0.7)
	_turn(sk,"RightArm",frame.y,0.25*draw - (0.41 if great else 0.62)*snap)
	_turn(sk,"RightForeArm",frame.x,-0.23*draw + 0.32*snap)
	_turn(sk,"LeftArm",frame.x,lean * -0.86)
