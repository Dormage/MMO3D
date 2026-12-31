extends SkeletonModifier3D
## A glance lasts several steps. Keep its clock independent of stride speed and
## the shared AnimationLibrary, and let the head lead when the actor turns.
## Cycle seconds, glance yaw, head tilt and investigatory dip (degrees).
const STYLE := {
	"bear": Vector4(8.7, 17, 5, 12),
	"bear_cub": Vector4(5.8, 24, 13, 16),
	"elephant_calf": Vector4(6.7, 17, 7, 4),
	"mama_elephant": Vector4(9.1, 13, 5, 3),
	"papa_elephant": Vector4(10.3, 11, 4, 2),
	"deer": Vector4(7.5, 30, 7, 18),
	"wolf": Vector4(7.1, 21, 7, 12),
	"piglet": Vector4(5.9, 18, 8, 20),
	"lamb": Vector4(6.8, 23, 9, 17),
	"mole": Vector4(5.6, 14, 8, 11),
	"duck": Vector4(5.1, 25, 10, 12),
	"peacock": Vector4(7.0, 27, 8, 11),
	"bee": Vector4(4.9, 17, 9, 8),
}

var actor: PopulationActor
var style: Vector4
var phase := 0.0
var yaw := 0.0
var turn := 0.0
var attention := 0.0
var moving := 0.0
var head: int
var neck: int
var body: int
var ears: PackedInt32Array
var trunk: PackedInt32Array

func setup(owner_actor: PopulationActor) -> void:
	actor = owner_actor
	style = STYLE[actor.species]
	var id := int(actor.get_meta("server_id", actor.get_instance_id()))
	phase = fposmod(id * .618034, 1.0)
	yaw = actor.rotation.y
	var rig := get_skeleton()
	head = rig.find_bone("Head")
	neck = rig.find_bone("Neck")
	body = rig.find_bone("Body")
	if rig.find_bone("EarL") >= 0:
		ears = PackedInt32Array([rig.find_bone("EarL"),rig.find_bone("EarR")])
	if rig.find_bone("Trunk1") >= 0:
		for i in range(1,5):
			trunk.append(rig.find_bone("Trunk"+str(i)))

func _bend(rig: Skeleton3D, bone: int, angles: Vector3) -> void:
	var q := Quaternion.from_euler(angles * (PI / 180.0))
	rig.set_bone_pose_rotation(bone, rig.get_bone_pose_rotation(bone) * q)

func _process_modification_with_delta(delta: float) -> void:
	var player := actor._player
	var change := angle_difference(yaw,actor.rotation.y)
	yaw = actor.rotation.y
	var clip := player.current_animation
	var walking: bool = clip == actor._clips.walk or clip == actor._clips.run
	if actor._dead or (not walking and clip != actor._clips.idle):
		turn = 0.
		attention = 0.
		return
	var rig := get_skeleton()
	var dt := clampf(delta,0.,.08)
	phase = fposmod(phase + dt/style.x,1.)
	moving = lerpf(moving,float(walking),1.-exp(-7.*dt))
	# Keep the eyes forward in pursuit, and ease out of a look on a sharp turn.
	turn = clampf(turn*exp(-5.*dt)+rad_to_deg(change)*.38,-17.,17.)
	var hunting := actor.engaged or int(actor.get_meta("target_id",0)) > 0
	attention = lerpf(attention,0. if hunting else 1.,1.-exp(-6.*dt))
	var interest := attention*(1.-absf(turn)/21.)
	var left := smoothstep(.015,.13,phase)*(1.-smoothstep(.20,.34,phase))
	var right := smoothstep(.57,.68,phase)*(1.-smoothstep(.74,.87,phase))
	var glance := interest*(left-.79*right)
	var dip := smoothstep(.325,.42,phase)*(1.-smoothstep(.46,.555,phase))
	dip *= interest*(1.-.55*moving)
	var sniff := dip*(.87+.13*cos(phase*TAU*12.))
	var look := style.y*glance + turn
	var tilt := style.z*(right-left)*interest
	var pitch := style.w*sniff - absf(glance)*3.
	var share := .38 if neck >= 0 else 0.
	if neck >= 0:
		_bend(rig,neck,Vector3(pitch*.52,look*share,tilt*.23))
	_bend(rig,head,Vector3(pitch*(.48 if neck>=0 else 1.),look*(1.-share),tilt*.77))
	# The legs attach to Root. Transfer weight across the shoulders without
	# moving planted feet or changing the actor's collider.
	var step := TAU*player.current_animation_position/maxf(.01,player.current_animation_length)
	var sway := sin(step-.45)*moving
	var heavy := not trunk.is_empty()
	_bend(rig,body,Vector3(0.,1.7*sway,-.29*turn+(1.6 if heavy else 2.4)*sway))
	for i in ears.size():
		var side := 1. if i==0 else -1.
		var flick := sin(TAU*phase+2.7*i)
		flick = smoothstep(.92,1.,flick)
		_bend(rig,ears[i],Vector3(-6.*flick,side*(15.*flick if heavy else 9.*flick)-turn*.42,0.))
	for i in trunk.size():
		# The tip trails a change in heading, then curls up to sample the air.
		var curl := 9.*dip*(1. if i<2 else -1.)
		_bend(rig,trunk[i],Vector3(curl,0.,2.7*sin(TAU*phase*2.-i*.63)-turn*.13))
