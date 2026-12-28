extends SkeletonModifier3D
## Weightless follow-through. The tentacles hang behind when he turns, starts or
## stops, on top of whichever clip is playing. The engine restores the pose.
const STRAND := ["Silk","Mid","Thread","Tip"]
var actor: Node3D
var bones: Array[PackedInt32Array] = []
var yaw := 0.
var twist := 0.
var twist_speed := 0.
var last := Vector3.ZERO
var glide := Vector3.ZERO
var sway := Vector3.ZERO
var sway_speed := Vector3.ZERO
var ready_pose := false

func setup(owner_actor: Node3D, rig: Skeleton3D) -> void:
	actor = owner_actor
	for i in 8:
		var chain := PackedInt32Array()
		for part in STRAND:
			chain.append(rig.find_bone(part+str(i)))
		bones.append(chain)

func _process_modification_with_delta(delta: float) -> void:
	var rig := get_skeleton()
	if not rig or not is_instance_valid(actor) or delta <= 0.:
		return
	var facing := actor.global_rotation.y
	var here := actor.global_position
	if not ready_pose or here.distance_squared_to(last) > 4.:
		ready_pose = true
		yaw = facing
		last = here
		glide = Vector3.ZERO
	delta = minf(delta,.05)
	# Both springs settle in about a second with one visible overshoot.
	twist = clampf(twist-angle_difference(yaw,facing),-1.1,1.1)
	yaw = facing
	twist_speed += (-46.*twist-6.5*twist_speed)*delta
	twist += twist_speed*delta
	var speed := (here-last)/delta
	last = here
	var before := glide
	glide = glide.lerp(speed.limit_length(4.),1.-exp(-9.*delta))
	sway_speed -= (glide-before)*1.5
	sway_speed += (-34.*sway-5.*sway_speed)*delta
	sway = (sway+sway_speed*delta).limit_length(.8)
	if absf(twist)+sway.length() < .004:
		return
	var local := sway.rotated(Vector3.UP,-facing)
	var tilt := Vector3(-local.z,0,local.x)
	for i in 8:
		for j in 4:
			var bone := bones[i][j]
			var turn := Quaternion.from_euler(Vector3(0,twist*(.55 if j == 0 else .22),0))
			var lean := tilt*(.5 if j == 0 else .28)
			var amount := lean.length()
			if amount > .0001:
				turn = Quaternion(lean/amount,amount)*turn
			rig.set_bone_pose_rotation(bone,turn*rig.get_bone_pose_rotation(bone))
