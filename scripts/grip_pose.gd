extends SkeletonModifier3D
## Aim each phalanx in palm coordinates. Local +Z points into both palms.
var actor: CharacterBody3D
var right := false
var left := false
var chains := {}


func _ready() -> void:
	var sk := get_skeleton()
	for side in ["Left", "Right"]:
		var hand := sk.find_bone(side + "Hand")
		var fingers := []
		for finger in ["Index", "Middle", "Ring", "Pinky", "Thumb"]:
			var joints := PackedInt32Array()
			for i in range(1, 4):
				joints.append(sk.find_bone(side + "Hand" + finger + str(i)))
			fingers.append(joints)
		chains[side] = [hand, fingers]


func _process_modification_with_delta(delta: float) -> void:
	var carry = actor.carry
	carry.advance(actor,delta)
	if right and carry.weapon < .84:
		_close("Right", 1.0, 1.-smoothstep(.67,.84,carry.weapon))
	if left and carry.shield < .84:
		_close("Left", -1.0, 1.-smoothstep(.67,.84,carry.shield))


func _close(side: String, sign_x: float, weight: float) -> void:
	var sk := get_skeleton()
	var palm := sk.get_bone_global_pose(chains[side][0]).basis
	var fingers: Array = chains[side][1]
	for i in fingers.size():
		var directions := [Vector3(0, 0.73, 1), Vector3(0, -0.5, 1), Vector3(0, -1, -0.12)]
		if i == 4:
			directions = [Vector3(0.5 * sign_x, 0.7, 1), Vector3(-0.2 * sign_x, 1, 0.45), Vector3(-sign_x, 0.6, 0)]
		for j in 3:
			var idx: int = fingers[i][j]
			var basis := sk.get_bone_global_pose(idx).basis
			var target: Vector3 = palm * directions[j]
			var delta := Quaternion(Vector3.UP, (basis.inverse() * target).normalized())
			if weight < 1.:
				delta = Quaternion.IDENTITY.slerp(delta,weight)
			sk.set_bone_pose_rotation(idx, sk.get_bone_pose_rotation(idx) * delta)
