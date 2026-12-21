extends RefCounted
# Centre lines sampled from the GT_M_paving landings and stone step ends.
const RUNS := [
	[Vector3(4,2.46,17),Vector3(4,2.52,27),Vector3(5.2,0.8,32),Vector3(5.2,0.72,34)],
	[Vector3(4,2.46,-69),Vector3(4,2.52,-78.5),Vector3(4,0.85,-84)],
	[Vector3(-56,2.45,-26),Vector3(-67,2.52,-27.5),Vector3(-73,0.81,-29)],
	[Vector3(66,1.08,-20),Vector3(71,2.52,-20),Vector3(76.7,2.52,-20),Vector3(81,1.16,-20)]
]

# Bridge_GT paving cross-sections, including the raised crown. The riverbed
# below the arch must not compete with the deck for the same navigation cell.
const NORTH_BRIDGE := [
	Vector3(10.65,2.24,-95.20), Vector3(10.88,2.24,-94.56),
	Vector3(11.74,3.66,-92.32), Vector3(12.68,3.30,-89.86),
	Vector3(13.62,2.64,-87.41), Vector3(14.13,1.69,-86.08),
	Vector3(14.64,.86,-83.61), Vector3(14.8,.86,-82.95)
]

static func bridge_lane(p: Vector3, width: float) -> bool:
	if p.z < -94.6 or p.z > -83.6:
		return false
	var x := 10.88 + minf(p.z+94.56,8.48)*.383 + maxf(p.z+86.08,0)*.21
	return absf(p.x-x) < width

# Exclude the ramp footprints and two low obstacles that Recast otherwise
# treats as steps. The capsule catches on Hall 12 rubble and marker 08.
static func inside(p: Vector3) -> bool:
	# Hall 10 has a broken wall lip just above the controller step limit.
	if absf(p.x-12.83)<.85 and absf(p.z-4.06)<.85:
		return true
	if p.x>45 and p.x<49.5 and p.z> -18 and p.z< -15.5:
		return true
	if absf(p.x+86.4)<.85 and absf(p.z+3)<1.55:
		return true
	return _on_ramp(p) or bridge_lane(p,2.25)

static func _on_ramp(p: Vector3) -> bool:
	if absf(p.x-4)<4.0:
		return (p.z>17 and p.z<34) or (p.z< -69 and p.z> -84)
	return (p.x>66 and p.x<81 and absf(p.z+20)<3.2) or (p.x< -56 and p.x> -73 and absf(p.z+27.5)<4.5)

# The cemetery approach follows the natural slope. Keep the ground and
# exclude the narrow doorway from the obstacle pass.
static func clearance(p: Vector3) -> bool:
	return _on_ramp(p) or (absf(p.x-114)<1.9 and absf(p.z+42)<4.0)

static func ramps() -> PackedVector3Array:
	var out := PackedVector3Array()
	for run in RUNS:
		var side := Vector3.RIGHT if run[0].x==4 else Vector3.BACK
		side *= 1.35
		for i in range(1,run.size()):
			var a: Vector3 = run[i-1]
			var b: Vector3 = run[i]
			if (b-a).cross(side).y>0:
				side = -side
			out.append_array([a-side,b-side,b+side,a-side,b+side,a+side])
	var across := Vector3(-1.65,0,.17)
	for i in range(1,NORTH_BRIDGE.size()):
		var a: Vector3 = NORTH_BRIDGE[i-1]
		var b: Vector3 = NORTH_BRIDGE[i]
		out.append_array([a-across,b-across,b+across,a-across,b+across,a+across])
	return out
