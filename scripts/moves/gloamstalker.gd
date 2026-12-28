extends "res://scripts/fx_kit.gd"
## Spins and lashes with a tail that draws a ribbon of cave water; for his skill his
## reflections step out of three pools and pounce together with him.
var tail: Array[int] = []

func setup() -> void:
	palette(["12d8d0","ff5a94","8ffff0"])
	for i in 6:
		tail.append(bone("Tail%d" % i))
	ghostly(3)

func main(p: float, s: float, ground: Vector3) -> void:
	lunge(p,s,1.9,.6,.15,-.8,.7)
	var hit := ground+Vector3.UP*.75
	var body := Vector3(0,.72,strike.actor._model.position.z)
	var tip := _point(tail[5],Vector3(0,0,-.55))
	var out := Vector2(tip.x-body.x,tip.z-body.z)
	var a := atan2(out.y,out.x)
	var fast := smoothstep(.62,.85,p)*(1.-smoothstep(.12,.5,s))
	# The tail swings the way the body turns, so the water trails behind it.
	var sweep := 2.7*smoothstep(.62,1.,p)*(1.-.4*smoothstep(0.,.4,s))
	var r := out.length()
	for i in 3:
		var points := arc(body+Vector3.UP*(tip.y-body.y),Vector3(r-.16*i,.1*i,0),Vector3(0,.07*i,r-.16*i),a,a+sweep*(1.-.13*i),18)
		ribbon(points,.24-.06*i,tint[[0,2,1][i]],fast*1.2,3 if i == 0 else 0,2)
	for i in 5:
		_glow(_joint(tail[i+1]),.3*smoothstep(.1,.5,p),tint[0],.7*smoothstep(.1,.5,p)*(1.-smoothstep(.1,.5,s)))
	gather(tip,float(s <= 0.)*smoothstep(.05,.5,p),16,.7,4.)
	shine(tip,2.*fast)
	disc(7,Vector3(0,.06,body.z),1.4,tint[0],.6*fast,clock*2.,3.)
	if s > 0.:
		disc(3,hit,1.5,tint[2],1.1*(1.-smoothstep(.02,.25,s)),0.,9.,facing(Vector3.BACK),5.)
		disc(0,ground+Vector3.UP*.07,.3+2.6*s,tint[0],1.-smoothstep(.1,.5,s),0.,.3)
		_drops(hit,s,22,1.5)

func _drops(at: Vector3, s: float, count: int, far: float) -> void:
	for i in count:
		var way: Vector3 = strike._rad(i*2.4)*(.4+_chance(i,1.))*far+Vector3.UP*(1.6+2.*_chance(i,2.))
		var drop := at+way*s+Vector3.DOWN*4.9*s*s
		if drop.y > .05:
			strike._line(drop,drop+(way+Vector3.DOWN*9.8*s)*.035,.045*(1.-smoothstep(.3,.7,s)),hue(i))

func power(p: float, s: float, ground: Vector3) -> void:
	var seen := smoothstep(.08,.4,p)
	var leap := smoothstep(.64,1.,p)
	var fade := 1.-smoothstep(.04,.34,s)
	lunge(p,s,1.55,.6,.2,-.7,.8)
	for i in 3:
		var a: float = [PI*.5+2.2,PI*.5-2.2,PI*.5][i] # Behind the victim on both sides, and beyond.
		var ring := ground+Vector3(cos(a),0,sin(a))*2.1
		var toward := (ground-ring).normalized()
		var spot := ring.lerp(ground-toward*.75,leap*leap)
		var from := Transform3D(Basis(Vector3.UP,atan2(toward.x,toward.z)),spot)
		var pool := ring+Vector3.UP*.06
		ghost(i,from,tint[i%2],seen*fade*(.9 if p < 1. else 1.2))
		disc(7,pool,.95*seen,tint[0],seen*(1.-smoothstep(.1,.5,s)),clock*.9,2.,FLAT,i)
		disc(0,pool,.95*seen+.08*sin(clock*9.+i),tint[i%2],seen*(1.-smoothstep(.1,.5,s)),0.,.25)
		gather(pool+Vector3.UP*.4,seen*(1.-leap),7,.7,3.)
		if leap > 0.: # Three claw lines behind each leap.
			for k in 3:
				var side := toward.cross(Vector3.UP)*(k-1)*.22
				ribbon([spot+side+Vector3.UP*(.5+.9*sin(PI*leap)*.6),spot.lerp(ring,.5)+side+Vector3.UP*.75,ring+side+Vector3.UP*.3],.09,tint[(i+k)%3],leap*fade,0,2)
	shine(ground+Vector3.UP,1.6*seen+4.*float(s > 0.)*(1.-smoothstep(0.,.4,s)))
	if s > 0.:
		var hit := ground+Vector3.UP*.8
		for i in 3: # A star of claw marks where they meet.
			var a := i*TAU/6.+.3
			var way := Vector3(cos(a),sin(a),0)*1.25*minf(1.,s*14.)
			ribbon([hit-way+Vector3.BACK*.1,hit,hit+way+Vector3.BACK*.1],.15*(1.-smoothstep(.1,.45,s)),tint[i],1.4*(1.-smoothstep(.1,.45,s)))
		disc(0,ground+Vector3.UP*.07,.4+4.*s,tint[1],1.3*(1.-smoothstep(.1,.55,s)),0.,.5)
		column(ground,.7+1.2*s,1.9*minf(1.,s*6.),tint[0],1.2*(1.-smoothstep(.1,.55,s)),2,.7)
		_drops(hit,s,40,2.2)
