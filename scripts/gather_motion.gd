extends RefCounted
## The woodcutting and mining strokes, as curves over one server swing.
## Everything is in the player's facing frame: +Z forward, -X right, Y from the
## feet. The curves are periodic, so one swing runs into the next without a stop.
## Both strokes meet the resource at 60% of the server swing interval.
const CLIPS := ["MineOre", "ChopWood"]
const CONTACT := .60
## Working edge of each tool in the grip's frame, the same for every tier.
const BITE := {"mine":Vector3(.305,.76,0),"chop":Vector3(.235,.97,0)}
## Distance from the feet to the resource that the strokes are drawn for.
const REACH := 1.8

enum { X, Y, Z, SWING, RISE, TILT, SLIDE, HIP_X, HIP_Y, HIP_Z, HIP_YAW, HIP_PITCH, TWIST, LEAN, ROLL, HEEL, COUNT }

# One row per key: time, then the channels above.
# X Y Z      grip of the tool          SWING  how far the shaft has turned
# RISE       chop: shaft above level, mine: shaft leaning out past the head
# TILT       roll of the edge          SLIDE  upper hand along the shaft
const CHOP := [
	#        X    Y    Z   SWING RISE TILT SLIDE  HX   HY    HZ  HYAW HPIT TWIST LEAN ROLL HEEL
	[.00, -.13,1.10, .40, -.95, .34, .05, .12, .00,-.050, .05,-.10, .02, -.18, .13, .00, .00],
	[.17, -.24,1.20, .22,-1.62, .52, .10, .20,-.04,-.045,-.03,-.34, .00, -.48, .04, .05, .00],
	[.35, -.31,1.30, .07,-2.28, .56, .16, .26,-.07,-.065,-.09,-.42,-.03, -.80,-.05, .10, .00],
	[.46, -.27,1.25, .24,-1.88, .40, .24, .20,-.03,-.085, .04,-.08, .02, -.60, .12, .06, .02],
	[.60, -.09,1.05, .67, -.30,-.05, .16, .03, .04,-.130, .22, .30, .10,  .24, .46,-.10, .07],
	[.68, -.09,1.06, .65, -.33,-.03, .14, .03, .04,-.125, .21, .28, .10,  .22, .43,-.09, .06],
	[.82, -.09,1.08, .54, -.52, .13, .06, .07, .02,-.080, .13, .10, .06,  .06, .26,-.04, .02]]
const MINE := [
	#        X    Y    Z   SWING RISE TILT SLIDE  HX   HY    HZ  HYAW HPIT TWIST LEAN ROLL HEEL
	[.00, -.12,1.25, .41,  .52, .10, .00, .12, .00,-.060, .05,-.05, .05, -.05, .20, .00, .00],
	[.18, -.23,1.50, .31, -.14, .30, .00, .28,-.03,-.055,-.02,-.16, .00, -.14, .00, .04, .00],
	[.35, -.24,1.74, .05,-1.20, .42, .00, .32,-.04,-.055,-.09,-.22,-.08, -.20,-.26, .06, .00],
	[.45, -.20,1.80, .20, -.72, .34, .00, .24,-.02,-.065,-.01,-.10,-.02, -.12,-.08, .04, .03],
	[.60, -.05,1.17, .63, 1.62, .00, .00, .05, .01,-.170, .19, .08, .20,  .08, .58, .00, .07],
	[.66, -.05,1.21, .60, 1.44, .00, .00, .05, .01,-.155, .17, .06, .18,  .07, .52, .00, .06],
	[.80, -.07,1.15, .47, 1.12, .02, .00, .08, .01,-.100, .11, .01, .11,  .02, .35, .00, .02]]

static func install(library: AnimationLibrary) -> void:
	for name in CLIPS:
		if library.has_animation(name):
			continue
		# Only a clock. gather_rig.gd draws the whole stroke over the idle pose.
		var clip := library.get_animation("Idle").duplicate() as Animation
		clip.length = 1.
		clip.loop_mode = Animation.LOOP_NONE
		library.add_animation(name,clip)

static func pose(t: float, mining: bool) -> PackedFloat32Array:
	var keys: Array = MINE if mining else CHOP
	var count := keys.size()
	t = clampf(t,0.,1.)
	var last := count-1
	while keys[last][0] > t:
		last -= 1
	var a: Array = keys[last]
	var b: Array = keys[(last+1)%count]
	var span: float = _gap(a[0],b[0])
	var u: float = (t-a[0])/span
	var result := PackedFloat32Array()
	result.resize(COUNT)
	for i in COUNT:
		var from := _slope(keys,last,i+1,false)*span
		var to := _slope(keys,(last+1)%count,i+1,true)*span
		var p: float = a[i+1]
		var q: float = b[i+1]
		result[i] = p+u*(from+u*(3.*(q-p)-2.*from-to+u*(2.*(p-q)+from+to)))
	return result

static func _gap(from: float, to: float) -> float:
	return to-from if to > from else to-from+1.

## The blow arrives at full speed and stops dead. Everywhere else the curve
## passes smoothly, and turning points are level so nothing overshoots.
static func _slope(keys: Array, k: int, channel: int, arriving: bool) -> float:
	var before: Array = keys[(k-1+keys.size())%keys.size()]
	var here: Array = keys[k]
	var after: Array = keys[(k+1)%keys.size()]
	var left: float = (here[channel]-before[channel])/_gap(before[0],here[0])
	var right: float = (after[channel]-here[channel])/_gap(here[0],after[0])
	if is_equal_approx(here[0],CONTACT):
		return left*1.75 if arriving else right*.4
	if left*right <= 0.:
		return 0.
	return 2.*left*right/(left+right)

## Small differences between swings. `seed` comes from the server's swing, so
## everyone nearby sees the same one. They vanish where swings join.
static func vary(p: PackedFloat32Array, t: float, mining: bool, seed: int) -> void:
	var window := pow(sin(PI*clampf(t,0.,1.)),2.)
	var a := _noise(seed)
	var b := _noise(seed+7919)
	var c := _noise(seed+15401)
	var back := smoothstep(.05,.35,t)*(1.-smoothstep(.38,CONTACT,t))
	var far := .5*a+(.75 if posmod(seed,5)==0 else 0.)
	p[SWING] -= .24*far*back
	p[TWIST] -= .12*far*back
	p[LEAN] += (-.08*far*back+.05*b*window)
	p[Y] += .055*b*window
	p[X] += .035*c*window
	p[HIP_X] += .018*c*window
	p[ROLL] += .05*c*window
	if not mining:
		p[RISE] += .11*b*back
		p[TILT] += .10*c*window

static func _noise(seed: int) -> float:
	return fposmod(sin(seed*12.9898)*43758.5453,1.)*2.-1.

## How much of the stroke is the blow itself: aims it at the actual resource.
static func strike(t: float) -> float:
	return smoothstep(.34,CONTACT-.03,t)*(1.-smoothstep(.70,.98,t))

## Tool transform relative to the feet, facing +Z.
static func handle(p: PackedFloat32Array, mining: bool) -> Transform3D:
	var basis: Basis
	if mining:
		var shaft := Vector3(0,cos(p[SWING]),sin(p[SWING]))
		basis = Basis(Vector3.BACK,p[RISE])*Basis(Vector3(0,-sin(p[SWING]),cos(p[SWING])),shaft,Vector3.LEFT)
	else:
		var level := cos(p[RISE])
		var shaft := Vector3(sin(p[SWING])*level,sin(p[RISE]),cos(p[SWING])*level)
		var edge := Vector3(cos(p[SWING]),0,-sin(p[SWING])).rotated(shaft,p[TILT])
		basis = Basis(edge,shaft,edge.cross(shaft))
	return Transform3D(basis,Vector3(p[X],p[Y],p[Z]))
