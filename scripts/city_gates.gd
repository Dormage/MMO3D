extends RefCounted
# Centre lines sampled from the GT_M_paving landings and stone step ends.
const RUNS := [
	[Vector3(4,2.46,17),Vector3(4,2.52,27),Vector3(5.2,0.8,32),Vector3(5.2,0.72,34)],
	[Vector3(4,2.46,-69),Vector3(4,2.52,-78.5),Vector3(4,0.85,-84)],
	[Vector3(-56,2.45,-26),Vector3(-67,2.52,-27.5),Vector3(-73,0.81,-29)],
	[Vector3(66,1.08,-20),Vector3(71,2.52,-20),Vector3(76.7,2.52,-20),Vector3(81,1.16,-20)]
]

# Exclude the ramp footprints and two low obstacles that Recast otherwise
# treats as steps. The capsule catches on Hall 12 rubble and marker 08.
static func inside(p: Vector3) -> bool:
	if p.x>45 and p.x<49.5 and p.z> -18 and p.z< -15.5:
		return true
	if absf(p.x+86.4)<.85 and absf(p.z+3)<1.55:
		return true
	return _on_ramp(p)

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
	return out
