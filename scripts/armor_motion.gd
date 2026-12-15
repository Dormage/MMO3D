extends SkeletonModifier3D
## Additive poses in facing space. Each pair is the preparation and release.
## Components are spine pitch, twist, left arm lift and right arm lift in radians.
const POSES := {
	"chood_focus":[Vector4(0.18,-0.18,1.14,0.28),Vector4(-0.15,0.22,0.54,1.16)],
	"lhelmet_hunters_speed":[Vector4(0.08,-0.42,0.42,0.84),Vector4(0.26,0.38,1.15,-0.32)],
	"coif_cleanse":[Vector4(0.25,0.0,0.6,0.6),Vector4(-0.24,0.0,1.45,1.45)],
	"phelmet_iron_will":[Vector4(-0.15,0.12,0.75,0.38),Vector4(0.22,-0.11,0.22,0.14)],
	"robe_time_skip":[Vector4(-0.12,-0.48,1.8,0.38),Vector4(0.14,0.5,0.3,1.52)],
	"tunic_vanish":[Vector4(0.29,0.52,0.84,0.28),Vector4(0.41,-0.48,-0.24,0.15)],
	"mail_hauberk_revenge":[Vector4(0.27,-0.4,0.14,0.84),Vector4(-0.27,0.31,1.15,1.03)],
	"plate_chestplate_guardian":[Vector4(0.16,0,0.85,0.85),Vector4(-0.19,0,1.22,1.22)],
	"pants_haste":[Vector4(0.23,0,0.53,0.53),Vector4(-0.04,0,0.24,0.24)],
	"life_charge":[Vector4(-0.2,0.38,1.38,0.24),Vector4(0.14,-0.42,0.41,1.04)],
	"leggings_kick":[Vector4(0.48,-0.28,0.19,-0.2),Vector4(-0.09,0.16,0.9,0.2)],
	"pleggings_brace":[Vector4(0,-0.22,0.28,0.38),Vector4(0.34,0.08,0.77,0.47)],
	"shoes_blink":[Vector4(0.41,0.44,0.4,-0.22),Vector4(-0.18,-0.33,1.1,0.34)],
	"lboots_dash":[Vector4(0.51,-0.39,-0.35,0.72),Vector4(0.21,0.28,0.72,-0.29)],
	"mboots_run_away":[Vector4(0.1,0.5,0.65,0),Vector4(0.34,-0.38,0,0.86)],
	"pboots_charge":[Vector4(-0.12,0.24,0.81,-0.21),Vector4(0.29,-0.17,0.08,0.58)]
}
var actor: CharacterBody3D
var action := ""
var elapsed := 0.0
var peak := 0.0
var tail := 0.0

func begin(id: String, cast: float) -> void:
	action = id
	elapsed = 0.0
	peak = maxf(cast,0.21)
	tail = 0.82 if id == "pants_haste" else 0.46

func tick(delta: float) -> void:
	elapsed += delta
	if elapsed >= peak + tail or actor.defeated:
		action = ""

func _process_modification_with_delta(_delta: float) -> void:
	if action.is_empty():
		return
	var sk := get_skeleton()
	var frame: Basis = actor._pivot.global_basis.orthonormalized()
	var draw := smoothstep(0.0,minf(0.35,peak*0.68),elapsed)
	var release := smoothstep(peak*0.75,peak+0.07,elapsed)
	var weight := draw*(1.0-smoothstep(peak+0.09,peak+tail,elapsed))
	# Keep the attack hand available when the next auto attack begins.
	var free := 1.0 if not actor._attacking else 1.0-smoothstep(0.0,0.24,actor.attack_progress())
	var pose: Vector4 = POSES[action][0].lerp(POSES[action][1],release)*weight
	var motion = actor.melee_motion
	motion._turn(sk,"Spine2",frame.x,pose.x*free)
	motion._turn(sk,"Spine2",frame.y,pose.y*free)
	motion._turn(sk,"Head",frame.x,(-pose.x*0.4 + (0.25*weight if action in ["pants_haste","chood_focus","phelmet_iron_will"] else 0.0))*free)
	motion._turn(sk,"Head",frame.y,(-pose.y*0.5 + (0.55*weight if action == "mboots_run_away" else 0.0))*free)
	var spread := 0.88*release if action in ["coif_cleanse","plate_chestplate_guardian","mail_hauberk_revenge"] else 0.1
	for side in ["Left","Right"]:
		var left: bool = side == "Left"
		var lift := pose.z if left else pose.w
		var bend := 1.22 if left and action in ["chood_focus","phelmet_iron_will","leggings_kick","pants_haste"] else 0.47
		motion._turn(sk,side+"Arm",frame.z,(1 if left else -1)*weight*spread*free)
		motion._turn(sk,side+"Arm",frame.x,-lift*free)
		motion._turn(sk,side+"ForeArm",frame.x,-bend*weight*(1.0-0.7*release)*free)
	if action in ["pboots_charge","lboots_dash","mboots_run_away","shoes_blink","pleggings_brace"] and actor.velocity.length() < 0.2:
		var step := weight*(1.0-release)*(0.86 if action == "pboots_charge" else 0.46)
		motion._turn(sk,sk.get_bone_name(sk.get_bone_parent(sk.find_bone("LeftLeg"))),frame.x,-step)
		motion._turn(sk,"LeftLeg",frame.x,step*1.35)

