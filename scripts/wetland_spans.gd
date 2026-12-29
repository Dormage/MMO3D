extends RefCounted
## The first four are surveyed from the deck surfaces of SM_Bridges, ordered west to east.
## The others are built by tools/build_reedwater.py from these rows: start, end, deck
## heights and half the width.
## The exported mesh also includes the hoops, rails and vertical supports.
const SPANS := [
	[Vector2(-79.83,-45.7),Vector2(-65.68,-52.28),[0.87,1.03,1.18,1.26,1.31,1.31,1.27,1.16,1.02,0.9,0.81,0.72,0.61]],
	[Vector2(-29.09,12.5),Vector2(-14.33,0.95),[0.91,0.82,0.75,0.86,1.09,1.34,1.49,1.61,1.68,1.68,1.62,1.58,1.51]],
	[Vector2(-20.73,-32.61),Vector2(-16.64,-21.91),[0.31,0.4,0.51,0.7,0.88,1.03,1.11,1.2,1.25,1.28,1.29,1.3,1.27]],
	[Vector2(15.58,13.01),Vector2(40.4,12.38),[0.94,1.3,1.59,1.73,1.84,1.91,1.93,1.9,1.82,1.69,1.55,1.31,1.01]],
	[Vector2(17.25,97.75),Vector2(32.25,111.25),[0.37,0.68,0.92,1.1,1.24,1.32,1.35,1.31,1.23,1.09,0.9,0.66,0.35],1.6],
	[Vector2(42.25,102.25),Vector2(44.25,90.75),[0.59,0.8,0.96,1.09,1.18,1.24,1.27,1.25,1.19,1.1,0.98,0.82,0.61],1.6],
	[Vector2(53.25,81.75),Vector2(70.75,85.75),[0.62,0.91,1.12,1.3,1.43,1.51,1.54,1.51,1.44,1.32,1.15,0.94,0.65],1.6],
	[Vector2(55.25,52.25),Vector2(59.75,47.75),[0.58,0.75,0.91,0.96,1.03,1.08,1.1,1.1,1.07,1.01,0.93,0.83,0.7],1.6],
	[Vector2(67.25,45.75),Vector2(69.75,40.25),[0.88,1.08,1.16,1.26,1.34,1.4,1.43,1.43,1.41,1.36,1.3,1.21,1.08],1.6],
	[Vector2(67.75,36.75),Vector2(71,21.25),[0.84,1.07,1.23,1.36,1.44,1.49,1.48,1.42,1.32,1.18,0.99,0.77,0.48],1.6],
	[Vector2(-81.25,-91.25),Vector2(-92.75,-96.25),[0.73,0.94,1.08,1.2,1.28,1.32,1.32,1.28,1.21,1.09,0.94,0.76,0.52],1.6]
]

static func on_span(pos: Vector3, width := 2.0) -> bool:
	var p := Vector2(pos.x,pos.z)
	for span in SPANS:
		var a: Vector2 = span[0]
		var b: Vector2 = span[1]
		if p.distance_squared_to(Geometry2D.get_closest_point_to_segment(p,a,b)) < width*width:
			return true
	return false

static func faces(nav: bool, rails: bool = false) -> PackedVector3Array:
	var out := PackedVector3Array()
	for span in SPANS:
		var a: Vector2 = span[0]
		var b: Vector2 = span[1]
		var axis := Vector3(b.x-a.x,0,b.y-a.y).normalized()
		var width: float = span[3] if span.size()>3 else 2.15 if a.x>0 else 1.38
		var side := Vector3.UP.cross(axis)*(width-0.23 if nav else width)
		var prev := Vector3.ZERO
		for i in span[2].size():
			var p := a.lerp(b,float(i)/(span[2].size()-1))
			var next := Vector3(p.x,span[2][i],p.y)
			if nav:
				if i==0:
					next -= axis*2.15
				elif i==span[2].size()-1:
					next += axis*2.15
			if i>0:
				if rails:
					for edge in [[prev-side,next-side],[next+side,prev+side]]:
						var u: Vector3 = edge[0]
						var v: Vector3 = edge[1]
						out.append_array([u,v,v+Vector3.UP,u,v+Vector3.UP,u+Vector3.UP])
				else:
					out.append_array([prev-side,prev+side,next+side,prev-side,next+side,next-side])
			prev = next
	return out

