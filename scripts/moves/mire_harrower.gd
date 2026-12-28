extends "res://scripts/fx_kit.gd"
## Rakes with both hands, leaving crossed claw marks burning in the air; for his skill
## he drops out of the sky and a crown of blood thorns bursts up around the victim.
var hands: Array[int] = []

func setup() -> void:
	palette(["d80c3c","ffb0a0","7a1038"])
	solid("thorn",horn(.15,.5),40,"gem",.4)
	hands = [bone("Hand1"),bone("Hand-1")]

func _rake(at: Vector3, d: float, age: float, size: float) -> void:
	if age <= 0. or age > .55: return
	var go := 1.-pow(1.-minf(age/.1,1.),2.)
	var fade := 1.-smoothstep(.14,.55,age)
	for i in 4:
		var off := Vector3((i-1.5)*.2,(1.5-i)*.09*d,0)
		var points: Array = []
		for k in 11:
			var f := lerpf(-1.,1.,go*(1.-k/10.))
			points.append(at+off+Vector3(d*f*.62,-f*.8,.3*(1.-f*f))*size)
		ribbon(points,.085,tint[0],1.5*fade,0,1)
		ribbon(points,.03,tint[1],1.4*fade,0,1)
		if age > .1: # The marks weep.
			for k in 3:
				var q: Vector3 = points[2+k*3]
				strike._line(q,q+Vector3.DOWN*(age-.1)*.9*(.5+_chance(i*3+k,d)),.018*fade,hue(0))

func main(p: float, s: float, ground: Vector3) -> void:
	lunge(p,s,1.35,.6,.25,-.5,.9)
	var windup: float = strike.impact_seconds()
	var hit := ground+Vector3.UP*1.
	var glow := smoothstep(.08,.5,p)*(1.-smoothstep(.1,.45,s))
	for h in hands:
		var tip := _point(h,Vector3(0,-.25,.12))
		_glow(tip,.5*glow,tint[0],glow)
		gather(tip,glow*float(s <= 0.),10,.7,3.)
	shine(hit,2.4*smoothstep(.7,1.,p)*(1.-smoothstep(0.,.5,s)))
	_rake(hit,1.,(p-.88)*windup+s,1.1)
	_rake(hit,-1.,(p-.97)*windup+s,1.1)
	if s > 0.:
		disc(3,hit,1.4,tint[1],1.1*(1.-smoothstep(.02,.22,s)),0.,7.,facing(Vector3.BACK),2.)
		spray(hit,s/.6,30,1.3,.05,1.3)

func power(p: float, s: float, ground: Vector3) -> void:
	var far: float = strike.length_m
	var fly := smoothstep(.5,.96,p)
	place(lerpf(0.,far-.95,fly)*(1.-smoothstep(.4,.93,s)))
	var here := Vector3(0,0,strike.actor._model.position.z)
	var leap := clampf((p-.24)/.3,0.,1.)
	dust_ring(Vector3.ZERO,leap,1.2,Color("4a3a44"),12,.7*float(leap > 0.))
	# His shadow on the ground, closing on the victim, then a ring of buds.
	var mark := smoothstep(.2,.6,p)
	disc(1,ground+Vector3.UP*.06,1.4*mark,tint[0],mark*(1.-smoothstep(.45,.85,s)),clock*.9,6.)
	disc(7,ground+Vector3.UP*.05,1.3*mark,tint[2],mark*(1.-smoothstep(.3,.7,s)),-clock,5.)
	disc(0,ground+Vector3.UP*.07,lerpf(1.5,.4,smoothstep(.55,1.,p)),tint[1],mark*float(s <= 0.),0.,.4)
	var stoop := smoothstep(.72,1.,p)
	for h in hands: # Red streaks off his hands all the way down.
		var tip := _point(h,Vector3(0,-.2,.1))
		_glow(tip,.6,tint[0],mark*(1.-smoothstep(.1,.5,s)))
		if stoop > 0.:
			ribbon([tip,tip.lerp(here+Vector3(tip.x,3.2,-.6),.3*stoop),tip.lerp(here+Vector3(tip.x*1.2,3.8,-1.1),.9*stoop)],.16,tint[0],stoop*(1.-smoothstep(0.,.25,s)),1,2)
	shine(ground+Vector3.UP,1.4*mark+5.*stoop*(1.-smoothstep(0.,.6,s)))
	if s > 0.:
		for ring in 2:
			var count := 9+7*ring
			for i in count:
				var age := s-.05*ring-.02*_chance(i,1.)
				if age <= 0.: continue
				var a := (i+.4*ring)*TAU/count
				var out := Vector3(cos(a),0,sin(a))
				var up := (1.-pow(1.-minf(age/.11,1.),3.))*(1.-smoothstep(.5,.86,s))
				var lean := .35+.35*ring
				put("thorn",ground+out*(.6+.55*ring)+Vector3.DOWN*.15,Basis(Vector3.UP,atan2(out.x,out.z))*Basis(Vector3.RIGHT,lean-.55),Vector3(.9,1.,.9)*(1.05-.3*ring)*(.8+.4*_chance(i,2.))*up,tint[0] if i%3 else tint[2])
		disc(3,ground+Vector3.UP*.7,2.1,tint[1],1.3*(1.-smoothstep(.02,.26,s)),0.,11.,facing(Vector3.BACK),5.)
		disc(0,ground+Vector3.UP*.08,.6+4.*s,tint[0],1.4*(1.-smoothstep(.1,.55,s)),0.,.7)
		column(ground,.8+.5*s,1.9*minf(1.,s*8.),tint[0],1.*(1.-smoothstep(.1,.45,s)),0,.9)
		spray(ground+Vector3.UP*.5,s/.8,44,1.9,.055,1.6,.6)
		dust_ring(ground,s/.7,1.7,Color("4a3a44"),12,.7)
