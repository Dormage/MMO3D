extends "res://scripts/fx_kit.gd"
## His three heads bite in turn, each in its own colour; for his skill they spit at
## once and the three streams wind into one.
const NAMES := ["Left","Right","Crown"]
const HITS := [.8,.9,1.]
var heads: Array[int] = []

func setup() -> void:
	palette(["a326f0","ffbe3c","f02fb4"])
	solid("fang",horn(.16,.4),12,"ghost")
	solid("bloom",crystal(.15,.72),26,"gem",.6)
	for n in NAMES:
		heads.append(bone(n+"Jaw"))

func main(p: float, s: float, ground: Vector3) -> void:
	lunge(p,s,1.55,.5,.12,-.5,.7)
	var windup: float = strike.impact_seconds()
	var hit := ground+Vector3.UP*1.
	for i in 3:
		var tone: Color = tint[[0,1,2][i]]
		var from: float = HITS[i]
		var age := (p-from)*windup+s
		var mouth := _joint(heads[i])
		var ready := smoothstep(from-.6,from-.25,p)*(1.-smoothstep(0.,.15,age))
		_glow(mouth,.5*ready,tone,ready)
		var spot := hit+Vector3([.32,-.32,0.][i],[-.15,.05,.3][i],0)
		var go := smoothstep(from-.2,from,p)
		var fade := 1.-smoothstep(.04,.28,age)
		var side: float = [1.,-1.,0.][i]
		if go > 0.:
			ribbon([mouth.lerp(spot,go),mouth.lerp(spot,go*.6)+Vector3(side*.3,.2,0),mouth.lerp(spot,go*.2)+Vector3(side*.45,.3,-.1)],.2,tone,1.2*go*fade,1,2)
			for k in 4: # Two fangs above, two below, in the head's colour.
				var up := 1. if k < 2 else -1.
				var gap := lerpf(.5,.05,go*go)
				put("fang",spot+Vector3((k%2-.5)*.26,up*(gap+.34),-.2),Basis(Vector3.RIGHT,PI if up > 0. else 0.),.42*go,Color(tone,1.8*fade*go))
		if age > 0.:
			disc(3,spot,1.*(1.+.4*float(i == 2)),tone,1.2*(1.-smoothstep(.02,.22,age)),0.,7.,facing(Vector3.BACK),i+2.)
			disc(0,spot,.2+2.2*age,tone,1.2*(1.-smoothstep(.06,.34,age)),0.,.3,facing(Vector3.BACK))
			for k in 8: # Venom flicked off.
				var v := Vector3((_chance(k+i*8,1.)-.5)*2.4,1.6*_chance(k+i*8,2.)+.6,(_chance(k+i*8,3.)-.3)*1.6)
				var at := spot+v*age+Vector3.DOWN*4.9*age*age
				if at.y > .04:
					strike._line(at,at-(v+Vector3.DOWN*9.8*age)*.035,.045*(1.-smoothstep(.3,.75,age)),Color(tone*LINE,1.))
	shine(hit,2.*smoothstep(.7,.8,p)*(1.-smoothstep(0.,.5,s)))

func power(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var goal := ground+Vector3.UP*.95
	var charge := smoothstep(.06,.5,p)
	var flow := smoothstep(.68,.74,p)
	var stop := 1.-smoothstep(.22,.45,s)
	var reach := smoothstep(.7,1.,p)
	disc(1,ground+Vector3.UP*.06,1.3*charge,tint[0],charge*(1.-smoothstep(.4,.75,s)),clock,3.)
	var meet := Vector3(0,1.35,lerpf(.9,goal.z,.42))
	for i in 3:
		var mouth := _joint(heads[i])
		var tone := tint[i]
		_glow(mouth,.8*charge,tone,charge*stop)
		disc(7,mouth,.5*charge,tone,charge*(1.-flow),clock*3.,3.,facing(Vector3(0,.2,1)))
		gather(mouth,charge*(1.-flow),9,.8,4.)
		if flow > 0. and stop > 0.:
			var points: Array = []
			for k in 24:
				var f := (1.-k/23.)*reach
				var bind := smoothstep(.0,.45,f)
				var line := mouth.lerp(meet,f/.45) if f < .45 else meet.lerp(goal,(f-.45)/.55)
				var a := f*17.-clock*21.+i*TAU/3.
				var r := .30*bind*(1.-.75*smoothstep(.8,1.,f))
				points.append(line+Vector3(cos(a)*r,sin(a)*r,0))
			ribbon(points,.21,tone,1.3*stop,3,0)
			ribbon(points,.07,tone,1.3*stop,0,0)
	if flow > 0.:
		disc(2,meet.lerp(goal,.5),.9,tint[0],.35*flow*stop,0.,0.,facing(Vector3(0,.5,1)))
		_glow(goal,1.3*(1.+.15*sin(clock*40.)),tint[2],reach*stop)
	shine(goal if p > .8 else Vector3(0,1.8,.6),1.6*charge*stop+3.*reach*stop)
	if s > 0.: # Where it lands, amethyst sets out of the venom.
		disc(3,goal,1.9,tint[1],1.3*(1.-smoothstep(.02,.26,s)),0.,10.,facing(Vector3.BACK),5.)
		disc(0,ground+Vector3.UP*.08,.4+3.8*s,tint[2],1.3*(1.-smoothstep(.1,.5,s)),0.,.6)
		disc(7,ground+Vector3.UP*.05,1.5*minf(1.,s*6.),tint[0],1.2*(1.-smoothstep(.45,.78,s)),clock*.6,5.)
		for i in 22:
			var a := i*2.39996
			var out := .35+.95*sqrt((i+.5)/22.)
			var grow := smoothstep(.02+.12*out,.14+.12*out,s)*(1.-smoothstep(.5,.78,s))
			var way := Vector3(cos(a),0,sin(a))
			put("bloom",ground+way*out+Vector3.DOWN*.08,Basis(Vector3(way.z,0,-way.x),.55*out),Vector3(1.1,1.,1.1)*(.35+.5*_chance(i,2.))*grow,tint[i%3])
		spray(goal,s/.6,40,1.6,.055,1.2,.4)
