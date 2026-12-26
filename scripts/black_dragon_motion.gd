extends RefCounted
## The four lair rigs share the same skeleton space (+Z forward, 4.28 tall).
## Work directly on the sampled clip so the mouth, tail and FX all see the
## same pose. Restore before each seek, including bones without tracks.
var rig: Skeleton3D
var element: String
var original: Array[Transform3D] = []
var dying_from: Array[Transform3D] = []

func _init(skeleton: Skeleton3D, kind: String) -> void:
	rig = skeleton
	element = kind

func capture() -> Array[Transform3D]:
	var poses: Array[Transform3D] = []
	for i in rig.get_bone_count():
		poses.append(rig.get_bone_pose(i))
	return poses

func restore() -> void:
	for i in original.size():
		rig.set_bone_pose(i, original[i])
	original.clear()

func _turn(bone: String, pitch: float, yaw: float, roll: float) -> void:
	var i := rig.find_bone(bone)
	var pose := rig.get_bone_global_pose(i)
	pose.basis = Basis.from_euler(Vector3(pitch,yaw,roll))*pose.basis
	rig.set_bone_global_pose(i,pose)

func _move(bone: String, offset: Vector3) -> void:
	var i := rig.find_bone(bone)
	var pose := rig.get_bone_global_pose(i)
	pose.origin += offset
	rig.set_bone_global_pose(i,pose)

func _point(bone: String) -> Vector3:
	return rig.get_bone_global_pose(rig.find_bone(bone)).origin

# Aim along the chain without stretching the skinned mesh.
func _aim(bone: String, child: String, direction: Vector3, weight: float) -> void:
	var i := rig.find_bone(bone)
	var pose := rig.get_bone_global_pose(i)
	var turn := Quaternion((_point(child)-pose.origin).normalized(),direction.normalized())
	pose.basis = Basis(Quaternion.IDENTITY.slerp(turn,weight))*pose.basis
	rig.set_bone_global_pose(i,pose)

func _wings(spread: float, snap: float, bank: float) -> void:
	for suffix in ["_L","_R"]:
		var side := 1. if suffix=="_L" else -1.
		_turn("Wing_Arm"+suffix,-.14*spread,side*.19*snap,bank-side*.53*spread)
		_turn("Wing_Fore"+suffix,.26*snap,-side*.22*spread,side*(.21*spread-.25*snap))
		_turn("Wing_Hand"+suffix,-.24*snap,side*.24*spread,-side*.32*snap)

func cast(key: String, seconds: float, hit: float, length: float) -> void:
	original = capture()
	var t := seconds/hit
	var recover := clampf((seconds-hit)/(length-hit),0.,1.)
	var hold := 1.-smoothstep(.2,1.,recover)
	var coil := smoothstep(0.,.78,t)*(1.-smoothstep(.79,1.,t))
	var drive := smoothstep(.78,1.,t)*hold
	var snap := smoothstep(.88,1.04,t)*(1.-smoothstep(.06,.68,recover))
	var twist := 1. if element!="Frost" else -1.
	if key=="wingstorm":
		var air := smoothstep(.07,.38,t)*(1.-smoothstep(.72,1.,t))
		var beat := sin(seconds*5.38-.6)
		_wings(air*(.43+.46*beat)+.69*drive,air*sin(seconds*5.38-1.4),air*.13*cos(seconds*2.7))
		_turn("Neck1",.18*air+.23*drive,.33*air*sin(seconds*2.6),-.18*air)
		_turn("Head",-.14*air+.14*snap,0.,0.)
	elif key=="nova":
		_wings(.41*coil+1.24*drive,snap,twist*.18*coil)
		_turn("Neck1",-.12*coil+.76*drive,twist*(.34*coil-.21*drive),.14*coil)
		_turn("Neck3",.39*snap,-twist*.24*coil,.16*drive)
		_turn("Head",-.27*drive,0.,-.19*coil)
		_turn("Jaw",.24*drive,0.,0.)
		match element:
			"Fire":
				_turn("Neck2",.33*drive,-.5*coil,.16*coil)
			"Frost":
				_turn("Neck2",-.24*coil,.14*drive,-.27*drive)
			"Thunder":
				_turn("Neck2",.18*drive,.32*coil*sin(13.*t),0.)
				_wings(.31*coil*sin(18.*t),.23*coil,0.)
	else:
		var bite := key=="rend"
		var sweep := sin(recover*TAU)*hold
		_wings(.29*coil+.93*drive,.94*snap,twist*.17*(coil-drive))
		_turn("Neck1",-.13*coil+(.39 if bite else .12)*drive,twist*(.48*coil-.17*drive+.23*sweep),-.14*coil)
		_turn("Neck3",.14*drive,-twist*.22*coil,.15*snap)
		_turn("Head",.16*drive,twist*.15*sweep,twist*(.26*coil-.18*drive))
		_turn("Jaw",.36*coil+(-.16 if bite else .22)*drive,0.,0.)
		# Whelps spring off their haunches. Thunder double-feints, frost
		# braces low, fire leaps high.
		if element!="Void":
			var leap := smoothstep(.59,.96,t)*(1.-smoothstep(0.,.46,recover))
			if element=="Thunder":
				_turn("Neck2",0.,.39*coil*sin(13.*t),0.)
			_move("Hips",Vector3(0.,leap*(.54 if element=="Fire" else .21),-.19*coil+.22*drive))
	_tail(t, recover, twist, key=="wingstorm")

func _tail(t: float, recover: float, twist: float, flying: bool) -> void:
	# Propagate a whip down the chain. The tip hits just after the jaws.
	for i in range(1,7):
		var bone := "Tail"+str(i)
		var next := "Tail"+str(i+1)
		var lag := float(i-1)/5.
		var wind := smoothstep(.04,.71,t-.12*lag)
		var whip := smoothstep(.76+.10*lag,1.+.20*lag,minf(t,1.)+recover)
		var hold := 1.-smoothstep(.31,1.,recover)
		var arc := (.94*wind-2.04*whip)*twist*hold
		var lift := .42*wind*(1.-whip)
		if flying:
			arc = .68*sin(9.*t-lag*2.)*smoothstep(.05,.4,t)*hold
			lift = -.24*wind*(1.-whip)
		var target := Vector3(sin(arc+lag*.22*wind),lift-.48+.21*lag,-cos(arc+lag*.22*wind))
		var weight := wind*hold
		_aim(bone,next,target,weight)
		var start := _point(bone)
		var end := _point(next)
		var floor_y := .12+.12*(1.-lag)
		if end.y < floor_y:
			var dir := end-start
			var y := clampf(floor_y-start.y,-dir.length(),dir.length())
			var flat := dir.slide(Vector3.UP).normalized()*sqrt(maxf(0.,dir.length_squared()-y*y))
			_aim(bone,next,flat+Vector3.UP*y,1.)

func collapse(p: float) -> void:
	original = capture()
	var rise := smoothstep(0.,.15,p)*(1.-smoothstep(.16,.4,p))
	var buckle := smoothstep(.18,.32,p)
	var slam := pow(smoothstep(.31,.53,p),2.6)
	var bounce := smoothstep(.53,.56,p)*(1.-smoothstep(.56,.61,p))
	var rest := slam-.075*bounce
	var drop := pow(smoothstep(.48,.66,p),2.4)
	var gasp := smoothstep(.67,.72,p)*(1.-smoothstep(.72,.79,p))
	_move("Hips",Vector3(.32*rest,-.18*buckle-.91*rest,.23*rest))
	_turn("Spine",-.21*rise+.29*buckle-.25*rest,.17*rise,-.17*buckle-.1*rest)
	_turn("Neck1",-.51*rise+.2*buckle,.48*rise-.25*buckle,.19*rise)
	_turn("Neck3",.13*rise,-.24*rise,.17*buckle)
	_turn("Head",-.17*rise+.1*buckle,0.,-.24*rise)
	_turn("Jaw",.58*rise+.26*buckle-.19*drop+.12*gasp,0.,0.)
	_wings(1.13*rise+.43*buckle,rise,.23*rise)
	for suffix in ["_L","_R"]:
		var side := 1. if suffix=="_L" else -1.
		var fold := smoothstep(.25 if side>0. else .39,.58 if side>0. else .71,p)
		_aim("Wing_Arm"+suffix,"Wing_Fore"+suffix,Vector3(side,-.19,-.55),fold)
		_aim("Wing_Fore"+suffix,"Wing_Hand"+suffix,Vector3(side,-.17,.77),fold)
		for j in range(1,5):
			var finger := "Wing_Finger"+str(j)
			_aim(finger+suffix,finger+"b"+suffix,Vector3(side*(1.4-.38*j),-.035,-1.),fold)
		for limb in ["Fore_","Hind_"]:
			var kneel := buckle if limb=="Fore_" else rest
			var fore := 1. if limb=="Fore_" else -1.
			_aim(limb+"Thigh"+suffix,limb+"Shin"+suffix,Vector3(side,-.26,-fore*.38),kneel)
			_aim(limb+"Shin"+suffix,limb+"Ankle"+suffix,Vector3(-.12*side,-.11,fore),kneel)
			for joint in ["Shin","Ankle","Foot"]:
				var joint_name: String = limb+joint+suffix
				var pos := _point(joint_name)
				var level := .11 if joint=="Foot" else .2
				_move(joint_name,Vector3.UP*(lerpf(pos.y,level,kneel)-pos.y))
	for j in range(1,5):
		var bone := "Neck"+str(j)
		var next := "Neck"+str(j+1) if j<4 else "Head"
		_aim(bone,next,Vector3(.37-.21*j,-.12+gasp*.12,1.),drop)
	_turn("Head",-.18*drop,-.45*drop,-.91*drop)
	for j in range(1,7):
		var lag := j*.012
		var fall := smoothstep(.43+lag,.54+lag,p)
		_aim("Tail"+str(j),"Tail"+str(j+1),Vector3(-.94+.23*j,.39*rise-.07*fall,-1.),maxf(rise,fall))
	# Blend out of the exact interrupted pose, even midway through a dive.
	if p<.12:
		for i in dying_from.size():
			rig.set_bone_pose(i,dying_from[i].interpolate_with(rig.get_bone_pose(i),smoothstep(0.,.12,p)))
