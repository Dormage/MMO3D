extends "res://scripts/fx_kit.gd"
## Scoops a coal from his own furnace and lobs it; for his skill he opens the sky and
## a meteor comes down on a burning sigil.
var hand := 0
var fists: Array[int] = []

func setup() -> void:
	palette(["ff3a08","ffc13a","ff7a1c"])
	solid("rock",crystal(.55,.5),30,"rock",.2)
	hand = bone("Wrist-1")
	fists = [bone("Wrist1"),bone("Wrist-1")]

func _fire(points: Array, wide: float, strength: float) -> void:
	ribbon(points,wide,tint[0],strength,1,2)
	ribbon(points,wide*.55,tint[1],strength,1,2)

func main(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var held := _point(hand,Vector3(-.1,-.7,.25))
	var furnace := _joint(bone("Furnace"))
	var lit := smoothstep(.12,.3,p)
	var go := clampf((p-.72)/.28,0.,1.)
	var goal := ground+Vector3.UP*.85
	var path := func(f: float) -> Vector3:
		return Vector3(-.4,2.2,1.2).lerp(goal,f)+Vector3.UP*1.15*sin(PI*f)
	var spot: Vector3 = held if go <= 0. else path.call(go)
	disc(2,furnace,1.*(1.+.2*sin(clock*17.)),tint[2],.6*smoothstep(0.,.2,p)*(1.-smoothstep(.2,.8,s)),0.,0.,facing(Vector3.BACK))
	var alive := lit*float(s <= 0.)
	orb(spot,.16+.16*smoothstep(.2,.65,p),alive)
	shine(spot,3.*alive)
	gather(spot,lit*(1.-go)*float(s <= 0.),22,1.1,5.)
	if go > 0. and s < .3:
		for i in 3: # Three tongues of flame twisting round the coal.
			var points: Array = []
			for k in 9:
				var f := maxf(go-k*.05,0.)
				var a := k*.9+clock*16.+i*TAU/3.
				points.append(path.call(f)+Vector3(cos(a),sin(a),0)*.17*minf(1.,k*.3))
			_fire(points,.3-.05*i,1.-smoothstep(0.,.25,s))
	if s > 0.:
		var fade := 1.-smoothstep(.1,.6,s)
		disc(3,goal,1.9,tint[1],1.3*(1.-smoothstep(.02,.28,s)),0.,10.,facing(Vector3.BACK),2.)
		disc(0,ground+Vector3.UP*.07,.4+3.4*s,tint[0],1.2*fade,0.,.7)
		for i in 9: # Splashing flames that lick up from where it burst.
			var a := i*TAU/9.
			var out := Vector3(cos(a),0,sin(a))*(.25+1.1*(1.-pow(1.-minf(s/.4,1.),2.)))
			_fire([ground+out+Vector3.UP*(.95+.3*sin(clock*13.+i)),ground+out*.95+Vector3.UP*.45,ground+out*.8],.24*fade,fade)
		debris("rock",goal,s,14,.14,2.,2.6,.85,[Color("6a4034"),Color("b04a20")])
		spray(goal,s/.7,34,1.6,.055,.4,.5)
		shine(goal,5.*(1.-smoothstep(0.,.5,s)))

func power(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var call := smoothstep(.06,.4,p)
	for i in 2:
		var fist := _point(fists[i],Vector3(0,-.6,0))
		var burn := call*(1.-smoothstep(.0,.3,s))
		_glow(fist,.9*burn,tint[2],burn)
		var points: Array = []
		for k in 7:
			points.append(fist+Vector3(.12*sin(clock*12.+k+i*2.),.14*k,.08*cos(clock*10.+k)))
		_fire(points,.24*burn,burn)
	# The sigil it falls on: drawn, then filling with fire from the rim inwards.
	var fade := 1.-smoothstep(.45,.9,s)
	disc(1,ground+Vector3.UP*.06,1.75*call,tint[0],1.2*call*fade,clock*.6,5.)
	disc(0,ground+Vector3.UP*.07,lerpf(1.7,.15,smoothstep(.3,1.,p)),tint[1],1.2*call*float(s <= 0.),0.,.8)
	for i in 10:
		var a := i*TAU/10.+clock*.6
		var at := ground+Vector3(cos(a),0,sin(a))*1.62
		var tall := .3+.25*sin(clock*11.+i*2.)
		_fire([at+Vector3.UP*tall,at+Vector3.UP*tall*.5,at],.16*call,call*fade)
	var drop := clampf((p-.66)/.34,0.,1.)
	drop = drop*drop
	var sky := ground+Vector3(1.6,9.,2.4)
	if p > .3: # A hot rent in the sky above.
		disc(7,ground+Vector3(1.1,6.4,1.7),1.7*smoothstep(.3,.6,p),tint[0],smoothstep(.3,.6,p)*(1.-smoothstep(.1,.4,s)),clock,4.)
	if drop > 0. and s <= 0.:
		var at := sky.lerp(ground+Vector3.UP*.5,drop)
		var back := (sky-ground).normalized()
		put("rock",at-Vector3.UP*.45,Basis(Vector3(.3,.8,.5).normalized(),clock*7.),Vector3.ONE*1.25,Color("a8482a"))
		put("rock",at-Vector3.UP*.3,Basis(Vector3(.9,.1,.4).normalized(),clock*7.+1.),Vector3.ONE*1.1,Color("d8601c"))
		orb(at,.5,.85)
		for i in 4:
			var points: Array = []
			for k in 9:
				var a := k*.7-clock*18.+i*TAU/4.
				points.append(at+back*(k*.34-.35)+(Vector3.RIGHT*cos(a)+Vector3.UP*sin(a)*.5)*.3)
			_fire(points,.5,1.2)
	shine(ground+Vector3.UP*1.2,2.*call+7.*maxf(drop,0.)*(1.-smoothstep(0.,.7,s)))
	if s > 0.:
		var up := 1.-pow(1.-minf(s/.18,1.),3.)
		column(ground,.95+.5*s,4.2*up,tint[0],1.4*(1.-smoothstep(.2,.65,s)),0,.85,.02,2.)
		column(ground,.5,3.4*up,tint[1],1.2*(1.-smoothstep(.1,.45,s)),0,.8,.02,3.)
		disc(3,ground+Vector3.UP*.8,3.,tint[1],1.4*(1.-smoothstep(.02,.3,s)),0.,14.,facing(Vector3.BACK),9.)
		disc(0,ground+Vector3.UP*.08,.7+5.*(1.-pow(1.-minf(s/.7,1.),2.))*.8,tint[2],1.5*fade,0.,.8)
		debris("rock",ground+Vector3.UP*.2,s,28,.26,3.2,5.4,.95,[Color("6a4034"),Color("c0501c"),Color("7a4a38")])
		spray(ground+Vector3.UP*.6,s/.9,50,2.6,.06,1.,.6)
		dust_ring(ground,s/.8,2.4,Color("7a4a38"),14,.7)
