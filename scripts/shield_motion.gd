extends SkeletonModifier3D
## Animate the body before the holder fits the left palm to the shield grip.
const GUARDS := {"round_bash":"timed_block","tower_wall":"tower_wall","kite_guarded_advance":"kite_guard"}
const GUARD_SKILLS := {"round_shield":"round_bash","tower_shield":"tower_wall","kite_shield":"kite_guarded_advance"}
const SLAM := "aspis_shield_slam"
var actor: CharacterBody3D
var action := ""
var elapsed := 0.0
var duration := 0.0
var raised := 0.0
var push := 0.0
var recoil := 0.0
var recovery := false
var dip := 0.0

func begin(id: String, seconds: float, enemy: Node3D) -> void:
	reset()
	action = id
	duration = seconds
	dip = 0.0
	if id == SLAM and is_instance_valid(enemy):
		dip = clampf(1.55 - enemy.model_height * 0.65,0.0,0.34)

func reset() -> void:
	action = ""
	elapsed = 0.0
	raised = 0.0
	push = 0.0
	recoil = 0.0
	recovery = false

# The cast event can predate the guard by a movement step, or be absent
# altogether on entering view. Restore just the pose from the live effect.
func sync_guard(buffs: Dictionary) -> void:
	if not action.is_empty() or buffs.is_empty() or not actor.equipment.has("off_hand"):
		return
	var item: Array = actor.equipment.off_hand
	var skill: String = GUARD_SKILLS.get(item[0],"")
	if skill.is_empty():
		return
	var effect: Dictionary = buffs.get(GUARDS[skill],{})
	if effect.get("time",0.) > 0. and effect.tier == item[1]:
		begin(skill,0.,null)

func tick(delta: float, buffs: Dictionary, casting: String) -> void:
	if action.is_empty():
		return
	elapsed += delta
	recoil = move_toward(recoil,0.0,delta*5.5)
	if action == SLAM:
		raised = smoothstep(0.0,duration*0.52,elapsed)
		push = smoothstep(duration*0.52,duration,elapsed) * (1.0-smoothstep(duration+0.06,duration+0.31,elapsed))
		raised *= 1.0-smoothstep(duration+0.08,duration+0.36,elapsed)
		if elapsed >= duration+0.36:
			reset()
		return
	# Guarded Advance is instant on the wire, but kite_guard only starts
	# on arrival. Keep the arm moving for the cast's visual wind-up.
	var advancing := action == "kite_guarded_advance" and elapsed < duration
	recovery = not advancing and not casting.begins_with(action) and not buffs.has(GUARDS[action])
	if recovery:
		raised = move_toward(raised,0.0,delta*4.2)
		if raised <= 0.0:
			reset()
	else:
		var speed := 0.32 if action == "tower_wall" else (0.09 if action == "kite_guarded_advance" else 0.18)
		raised = smoothstep(0.0,speed,elapsed)

func palm_offset() -> Vector3:
	# From the left shoulder, in facing space.
	match action:
		"tower_wall": return Vector3(-0.19,-0.29,0.46)
		"kite_guarded_advance": return Vector3(-0.09,-0.25,0.52)
		"round_bash": return Vector3(-0.16,-0.18,0.43)
		_: return Vector3(-0.09,-0.12-dip*push,0.23+push*0.39)

func _process_modification_with_delta(_delta: float) -> void:
	if raised <= 0.0:
		return
	var frame: Basis = actor._pivot.global_basis.orthonormalized()
	var tilt := 0.12 * raised - recoil*0.14
	var turn := -0.18 * raised
	match action:
		SLAM:
			turn = 0.28 * raised - 0.77 * push
			tilt = -0.12 * raised + 0.52 * push
		"tower_wall": tilt += 0.09 * raised
		"kite_guarded_advance": tilt += 0.22 * raised * (1.0-smoothstep(0.12,0.54,elapsed))
		"round_bash": turn -= 0.21 * raised
	var sk := get_skeleton()
	actor.melee_motion._turn(sk,"Spine2",frame.y,turn)
	actor.melee_motion._turn(sk,"Spine2",frame.x,tilt)
	actor.melee_motion._turn(sk,"Head",frame.x,-tilt*0.6)
	actor.melee_motion._turn(sk,"Head",frame.y,-turn*0.65)
	if not actor._attacking:
		actor.melee_motion._turn(sk,"RightArm",frame.x,0.32*raised)

