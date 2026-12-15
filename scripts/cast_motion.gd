extends RefCounted
## Body-space casting poses sampled by both the skeleton modifier and palm follower.
## Each row is anticipation and release in radians. Positive pitch raises the arm.
const FLIGHT := 0.22
const POSES := {
	# Draw the staff back, then drive it forward with a shoulder turn.
	"fire": [Vector4(0.24,1.55,0.28,0.84), Vector4(1.48,0.12,0.04,0.38),
		Vector4(-0.41,0.17,-0.36,-0.10), Vector4(1.16,0.05,0.30,0.20)],
	# Open both arms wide and sweep inwards, palm extended.
	"frost": [Vector4(0.46,0.52,0.95,1.15), Vector4(0.99,0.58,0.16,1.46),
		Vector4(0.35,0.86,0.32,-0.05), Vector4(0.84,0.14,-0.16,0.07)],
	# Raise the staff like a standard, plant it and pull upwards with the free hand.
	"nature": [Vector4(1.54,0.74,0.20,0.38), Vector4(0.12,0.31,0.14,1.63),
		Vector4(0.18,0.24,-0.16,-0.15), Vector4(0.02,0.11,0.11,0.28)],
	"arcane": [Vector4(0.54,1.28,0.28,0.94), Vector4(1.19,0.31,0.12,1.06),
		Vector4(-0.13,0.29,-0.19,-0.08), Vector4(0.97,0.07,0.21,0.10)]
}
var style := "arcane"
var release := 0.56
var arms := Vector4.ZERO
var staff := Vector4.ZERO

func start(key: String, seconds: float) -> void:
	match key:
		"firebolt","kindle": style = "fire"
		"auto_attack_s_staff": style = "frost"
		"dstaff_entangling_roots": style = "nature"
		_: style = "arcane"
	release = 0.56 * (1.0 - FLIGHT / seconds) if seconds > FLIGHT else 0.56

func sample(t: float) -> void:
	var pose: Array = POSES[style]
	var draw := smoothstep(0.0,release * 0.58,t)
	var strike := smoothstep(release * 0.62,release,t)
	var recover := 1.0 - smoothstep(release + 0.12,1.0,t)
	var a := draw * (1.0 - strike)
	var b := strike * recover
	arms = pose[0] * a + pose[1] * b
	staff = pose[2] * a + pose[3] * b
	if style == "nature":
		arms.w += 0.58 * smoothstep(release,release + 0.22,t) * recover

