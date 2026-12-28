extends "res://scripts/fx_kit.gd"
## Two crossing cuts; for his skill he vanishes in smoke, steps out behind the victim,
## and leaves three stabs and a fan of knives in the air.
const SMOKE := Color("24444e")
var blades: Array[int] = []

func setup() -> void:
	palette(["12c8c8","e8fffa","2a86d8"])
	solid("knife",crystal(.1,.3),16,"gem",.4)
	blades = [bone("Weapon1"),bone("Weapon-1")]
	ghostly(3)

func _cut(at: Vector3, tilt: float, age: float, size: float) -> void:
	if age <= 0. or age > .4: return
	var go := 1.-pow(1.-minf(age/.09,1.),2.)
	var fade := 1.-smoothstep(.1,.4,age)
	var x := Vector3(cos(tilt),sin(tilt),0)
	var points: Array = []
	for k in 13:
		var f := lerpf(-1.,1.,go*(1.-k/12.))
		points.append(at+x*f*size+Vector3(0,0,.34*(1.-f*f)))
	ribbon(points,.2*fade,tint[0],1.3*fade)
	ribbon(points,.07*fade,tint[1],1.4*fade)

func main(p: float, s: float, ground: Vector3) -> void:
	lunge(p,s,1.05,.4,.15,-.4,1.1)
	var hit := ground+Vector3.UP*1.
	var windup: float = strike.impact_seconds()
	var glint := smoothstep(.1,.4,p)*(1.-smoothstep(.1,.4,s))
	for i in 2:
		var tip := _point(blades[i],Vector3(0,.4,.2))
		_glow(tip,.3*glint,tint[0],glint*(.7+.3*sin(clock*40.+i)))
	_cut(hit,-.7,(p-.74)*windup+s,1.05)
	_cut(hit,PI+.7,(p-.93)*windup+s,1.15)
	shine(hit,2.2*smoothstep(.75,1.,p)*(1.-smoothstep(0.,.35,s)))
	if s > 0.:
		disc(3,hit,1.3,tint[1],1.1*(1.-smoothstep(.02,.2,s)),0.,7.,facing(Vector3.BACK),3.)
		spray(hit,s/.5,24,1.2,.04)
	else:
		gather(Vector3(0,1.,.4),smoothstep(.05,.3,p)*(1.-smoothstep(.5,.7,p)),10,.7,2.)

func power(p: float, s: float, ground: Vector3) -> void:
	var far: float = strike.length_m
	var home := Vector3.UP*.1
	var behind := ground+Vector3(0,.1,1.1)
	var model: Node3D = strike.actor._model
	var there := p > .46 and s < .42
	model.visible = p < .34 or there or s > .56
	place(far+1.05 if there else 0.,0.,0.,PI if there else 0.)
	var windup: float = strike.impact_seconds()
	var hit := ground+Vector3.UP*1.
	# Smoke at every jump.
	for jump in [[home,(p-.26)*windup+s,.55],[behind,(p-.42)*windup+s,.5],[behind,s-.36,.5],[home,s-.5,.42]]:
		var age: float = jump[1]
		if age > 0. and age < jump[2]:
			var t: float = age/jump[2]
			dust_ring(jump[0],t,.6,SMOKE,9,1.1)
			for i in 5:
				_puff(jump[0]+Vector3((_chance(i,1.)-.5)*.5,.35+.32*i+.3*t,(_chance(i,2.)-.5)*.5),.42+.4*t,(1.-t)*.95,SMOKE)
			disc(7,jump[0],1.*(.5+.5*t),tint[0],1.-t,clock*2.,4.)
	# The path he takes, seen only as a flicker of himself.
	var slip := clampf((p-.33)/.14,0.,1.)
	if slip > 0. and slip < 1.:
		for i in 3:
			var f := clampf(slip*1.3-.13*i,0.,1.)
			var a := PI*f
			ghost(i,Transform3D(Basis(Vector3.UP,PI*f),Vector3(sin(a)*1.25,0,lerpf(0.,far+1.05,f))),tint[i%2*2],.8-.2*i)
	_cut(hit,.15,(p-.655)*windup+s,.95)
	_cut(hit,PI-.35,(p-.795)*windup+s,.95)
	_cut(hit,-1.35,(p-.98)*windup+s,1.35)
	for i in 9: # Knives of light hang round the victim, then all go in.
		var a := i*TAU/9.+.35
		var way := Vector3(cos(a),.35+.25*sin(i*2.),sin(a)).normalized()
		var seen := smoothstep(.5+.035*i,.56+.035*i,p)
		var go := smoothstep(.93,1.,p)
		var at := hit+way*lerpf(1.6,.25,go*go)
		put("knife",at+way*.0,_along(-way,clock*3.),Vector3(1.3,.62,1.3)*seen*(1.-smoothstep(.02,.16,s)),tint[1] if i%3 == 0 else tint[0])
		if go > 0.:
			ribbon([at,at+way*.6*(1.-go*.4),at+way*1.2*go],.05,tint[0],1.-smoothstep(0.,.25,s),0,2)
	shine(hit,1.8*smoothstep(.55,.8,p)+3.*smoothstep(.95,1.,p)*(1.-smoothstep(0.,.5,s))-1.8*smoothstep(0.,.4,s))
	disc(1,ground+Vector3.UP*.06,1.3*smoothstep(.45,.7,p),tint[0],smoothstep(.45,.7,p)*(1.-smoothstep(.2,.6,s)),clock*1.5,9.)
	if s > 0.:
		disc(3,hit,1.9,tint[1],1.3*(1.-smoothstep(.02,.25,s)),0.,10.,facing(Vector3.BACK),4.)
		disc(0,ground+Vector3.UP*.07,.4+3.6*s,tint[0],1.2*(1.-smoothstep(.1,.5,s)),0.,.4)
		spray(hit,s/.6,40,1.8,.045,.6)
