extends "res://scripts/fx_kit.gd"
## Hooks his jaws up through the victim, slinging slag; for his skill he rears, stomps,
## and a row of vents breaks open one after another until the last is under them.
const CRUST := [Color("5a3a34"),Color("7a4a38"),Color("a8481e")]
var mouth := 0

func setup() -> void:
	palette(["ff4a0a","ffc04a","ff7d20"])
	solid("slab",crystal(.5,.6),44,"rock",.25)
	mouth = bone("Jaw")

func main(p: float, s: float, ground: Vector3) -> void:
	lunge(p,s,2.1,.64,.2,-.9,.8)
	var jaw := _point(mouth,Vector3(0,.02,.6))
	var hot := smoothstep(.05,.45,p)*(1.-smoothstep(.25,.7,s))
	var hit := ground+Vector3.UP*.85
	_glow(jaw,.9*hot,tint[0],hot)
	for i in 12: # Slag dribbles off his teeth and hisses on the ground.
		var f := fposmod(clock*1.5+_chance(i,1.),1.)
		var from := jaw+Vector3((_chance(i,2.)-.5)*.5,0,(_chance(i,3.)-.5)*.3)
		var at := Vector3(from.x,maxf(.04,from.y-1.6*f*f),from.z)
		strike._line(at,at+Vector3.UP*(.06+.16*f),.045*hot*(1.-f*.6),hue(i))
	shine(jaw,2.4*hot)
	# The hook: a molten arc from the low side up through the victim.
	var go := smoothstep(.7,1.,p)
	var fade := 1.-smoothstep(.02,.3,s)
	var points := arc(hit+Vector3(-.1,.25,-.3),Vector3(-1.25,-.35,0),Vector3(0,-.95,.45),PI*.0,-0.,2)
	points = []
	for k in 13:
		var f := go*(1.+.35*minf(s*5.,1.))-k*.075
		if f < 0.: break
		points.append(hit+Vector3(-1.2+2.3*f,-.75+1.5*f*f,-.5+.75*sin(PI*minf(f,1.))))
	ribbon(points,.34,tint[0],1.3*fade*go,1,2)
	ribbon(points,.12,tint[1],1.2*fade*go,1,2)
	if s > 0.:
		disc(3,hit,1.5,tint[1],1.2*(1.-smoothstep(.02,.25,s)),0.,8.,facing(Vector3.BACK),4.)
		for i in 14: # Gobbets thrown up and over in the direction of the hook.
			var v := Vector3(.5+1.6*_chance(i,4.),2.+2.*_chance(i,5.),-.4+1.2*_chance(i,6.))
			var at := hit+v*s+Vector3.DOWN*4.9*s*s
			if at.y > .04:
				ribbon([at,at-(v+Vector3.DOWN*9.8*s)*.03,at-(v+Vector3.DOWN*9.8*s)*.07],.09*(1.-smoothstep(.3,.7,s)),tint[i%3],1.,1,2)
		debris("slab",hit,s,8,.12,1.6,2.,.7,CRUST)

func power(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var charge := smoothstep(.05,.45,p)
	var jaw := _point(mouth,Vector3(0,.05,.5))
	_glow(jaw,.8*charge,tint[0],charge*(1.-smoothstep(.3,.7,s)))
	gather(Vector3(0,.3,1.),charge*(1.-smoothstep(.6,.68,p)),20,1.2,2.)
	var stomp := (p-.68)/.32
	var front := Vector3(0,0,1.1)
	if stomp > 0.:
		disc(0,front+Vector3.UP*.07,.4+2.*minf(stomp,1.),tint[0],1.3*(1.-smoothstep(.4,1.,stomp)),0.,.6)
		dust_ring(front,stomp,1.5,Color("7a5a4a"),12,.7)
		var cool := 1.-smoothstep(.4,.93,s)
		var seam: Array = []
		for k in 13:
			var f := clampf(stomp*1.1,0.,1.)*(1.-k/12.)
			seam.append(Vector3(sin(f*17.)*.16,.06,lerpf(1.,ground.z,f)))
		ribbon(seam,.26,tint[0],1.4*cool,1,0,Vector3.RIGHT)
		ribbon(seam,.09,tint[1],1.3*cool,1,0,Vector3.RIGHT)
	const VENTS := 4
	for i in VENTS:
		var f := (i+1.)/VENTS
		# Seconds since this vent opened; the last opens with the hit.
		var age: float = (p-(.68+.32*f))*strike.impact_seconds()+s
		if age <= 0.: continue
		var last := i == VENTS-1
		var big := 1.25 if last else .42+.14*i
		var at := Vector3(sin(f*17.)*.16*float(not last),0,lerpf(1.,ground.z,f))
		var jet := (1.-pow(1.-minf(age/.14,1.),2.))*(1.-smoothstep(.35,.75,age))
		column(at,.6*big,2.9*big*jet,tint[0],2.*jet,0,.55,.04,2.6)
		column(at,.34*big,2.4*big*jet,tint[1],1.8*jet,0,.6,.04,3.4)
		for k in 7: # Slabs of crust tip up round the mouth of it.
			var a := k*TAU/7.+i
			var out := Vector3(cos(a),0,sin(a))
			var tip := smoothstep(0.,.1,age)*(1.-smoothstep(.55,.9,age))
			put("slab",at+out*.42*big+Vector3.DOWN*.12,Basis(Vector3(sin(a),0,-cos(a)),-(.75+.25*sin(k*3.))),Vector3(.5,.42,.5)*big*tip,CRUST[k%3])
		for k in 8:
			var v: Vector3 = strike._rad(k*2.4+i)*(.5+_chance(k,1.))*big+Vector3.UP*(2.6+2.2*_chance(k,2.))*sqrt(big)
			var drop := at+Vector3.UP*.4+v*age+Vector3.DOWN*4.9*age*age
			if drop.y > .05:
				strike._line(drop,drop-(v+Vector3.DOWN*9.8*age)*.04,.06*big*(1.-smoothstep(.3,.8,age)),hue(k))
		if last:
			disc(3,at+Vector3.UP*.9,2.1,tint[1],1.2*(1.-smoothstep(.02,.28,age)),0.,10.,facing(Vector3.BACK),3.)
			disc(0,at+Vector3.UP*.08,.6+4.*age,tint[2],1.2*(1.-smoothstep(.1,.6,age)),0.,.7)
			dust_ring(at,age/.8,1.9,Color("7a5a4a"),12,.7)
		shine(at+Vector3.UP,4.5*(1.-smoothstep(.0,.6,age)))
