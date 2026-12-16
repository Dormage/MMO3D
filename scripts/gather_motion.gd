extends RefCounted
## Coordinates in the player's facing frame (+Z forward, -X right).
## Both strokes meet the resource at 60% of the server swing interval.
const CLIPS := ["MineOre", "ChopWood"]
const CONTACT := .60

static func install(library: AnimationLibrary) -> void:
	for name in CLIPS:
		if library.has_animation(name):
			continue
		# Use a planted stance. The skeleton modifiers author the stroke and
		# solve the hands after the torso has rotated into the swing.
		var clip := library.get_animation("Idle").duplicate() as Animation
		clip.length = 1.
		clip.loop_mode = Animation.LOOP_NONE
		library.add_animation(name,clip)

static func weight(t: float) -> float:
	return smoothstep(0.,.16,t)*(1.-smoothstep(.82,1.,t))

static func torso(t: float, mining: bool) -> Vector3:
	var draw := smoothstep(.02,.36,t)*(1.-smoothstep(.38,CONTACT,t))
	var hit := smoothstep(.37,.63,t)*(1.-smoothstep(.67,.98,t))
	if mining:
		return Vector3(.69*hit-.22*draw,-.26*draw+.12*hit,.14*draw)
	return Vector3(.12*draw+.33*hit,-.83*draw+.48*hit,-.11*hit)

static func handle(t: float, mining: bool) -> Transform3D:
	var upstroke := smoothstep(.03,.36,t)
	var strike := smoothstep(.37,.66,t)
	var rebound := smoothstep(.66,.95,t)
	var wind := upstroke*(1.-strike)
	var hit := strike*(1.-rebound)
	var center := Vector3(-.12,1.12,.33)
	var basis: Basis
	if mining:
		# Raise the hands past the right temple. The pick points behind
		# the shoulder at the top, then the leading tooth rotates downward.
		center += Vector3(-.205,.49,-.10)*wind + Vector3(.11,-.16,.19)*hit
		var pitch := .68-1.83*wind+1.28*hit
		var shaft := Vector3(0,cos(pitch),sin(pitch))
		basis = Basis(Vector3(0,-sin(pitch),cos(pitch)),shaft,Vector3.LEFT)
	else:
		# Hip-height horizontal arc. Keep the cutting edge tangent to the
		# arc, with a little travel beyond the trunk before recovery.
		center += Vector3(-.24,.04,-.24)*wind+Vector3(.17,-.10,.14)*hit
		var yaw := -.48-1.54*wind+.51*hit+.18*smoothstep(.6,.69,t)*(1.-rebound)
		var edge := Vector3(cos(yaw),0,-sin(yaw))
		var shaft := Vector3(sin(yaw),.54*(1.-upstroke+rebound)-.08*hit,cos(yaw)).normalized()
		basis = Basis(edge,shaft,edge.cross(shaft))
	return Transform3D(basis,center)
