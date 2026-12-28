extends "res://scripts/fx_kit.gd"
## Runs his shield into the victim behind a golden crest; for his skill he throws the
## shield itself, spinning, and catches it on the way back.
var shield := 0

func setup() -> void:
	palette(["ffa41c","fff0a0","ff6a2a"])
	solid("shield",_shield(),2,"gem",.2)
	solid("crest",_shield(),3,"ghost")
	solid("chip",crystal(.4,.5),16,"gem",.6)
	shield = bone("Weapon-1")

## Eight-sided, domed, lying flat with its face up.
static func _shield() -> ArrayMesh:
	return lathe([Vector2(0,-.03),Vector2(.36,-.03),Vector2(.4,.0),Vector2(.36,.05),Vector2(.31,.03),Vector2(.14,.07),Vector2(.11,.13),Vector2(0,.15)],8)

func main(p: float, s: float, ground: Vector3) -> void:
	lunge(p,s,1.2,.6,.3,-.5,1.)
	var at := _joint(shield)
	var set_ := smoothstep(.08,.5,p)
	var go := smoothstep(.62,1.,p)
	var fade := 1.-smoothstep(.04,.4,s)
	var front := at+Vector3(.1,.12,.3)
	# A crest of light three times the size of the real shield goes ahead of it.
	put("crest",front+Vector3.BACK*.12*go,facing(Vector3.BACK,PI/8.),Vector3.ONE*(1.2+1.*go)*set_,Color(tint[0],set_*fade))
	disc(1,front+Vector3.BACK*.2,(.5+.45*go)*set_,tint[1],set_*fade,clock*1.5,8.,facing(Vector3.BACK))
	gather(front,set_*(1.-go),18,1.2,2.)
	for i in 4: # Speed lines off the rim.
		var a := i*TAU/4.+.78
		var rim := front+Vector3(cos(a),sin(a),0)*.75
		ribbon([rim,rim+Vector3.FORWARD*.5*go,rim+Vector3.FORWARD*1.3*go],.07,tint[i%2],go*fade,0,2)
	shine(front,2.4*set_*fade)
	if s > 0.:
		var hit := ground+Vector3.UP*.95
		disc(0,hit,.4+3.4*s,tint[0],1.4*(1.-smoothstep(.1,.45,s)),0.,.6,facing(Vector3.BACK))
		disc(0,hit,.2+2.2*s,tint[1],1.2*(1.-smoothstep(.08,.4,s)),0.,.2,facing(Vector3.BACK))
		disc(3,hit,1.7,tint[1],1.2*(1.-smoothstep(.02,.25,s)),0.,8.,facing(Vector3.BACK),2.)
		dust_ring(ground,s/.5,1.1,Color("a59a86"),10,.5)
		spray(hit,s/.6,30,1.5,.05,.7)

func power(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var loose := .7
	var hit := ground+Vector3.UP*1.
	var hand := _joint(shield) if p < loose else Vector3(-.35,1.15,.55)
	var wind := smoothstep(.06,.42,p)
	var go := clampf((p-loose)/(1.-loose),0.,1.)
	var home := clampf((s-.06)/.36,0.,1.)
	disc(1,hand,(.55+.3*wind)*wind,tint[0],wind*float(p < loose),clock*3.,8.,facing(Vector3(-.4,.2,1)))
	gather(hand,wind*float(p < loose),24,1.4,6.)
	_glow(hand,.9*wind,tint[0],wind*float(p < loose)*.8)
	var out := func(f: float) -> Vector3: # A wide curve out on his right, back on his left.
		return Vector3(-.35,1.15,.7).lerp(hit,f)+Vector3(-1.1*sin(PI*f),.15*sin(PI*f),0)
	var back := func(f: float) -> Vector3:
		return hit.lerp(Vector3(-.4,1.15,.4),f)+Vector3(1.2*sin(PI*f),1.*sin(PI*f),0)
	if go > 0. and home < 1.:
		var at: Vector3 = out.call(go) if s <= .06 else back.call(home)
		var tilt := Basis(Vector3.FORWARD,.35 if s <= .06 else -.4)
		put("shield",at,tilt*Basis(Vector3.UP,clock*30.),1.15,Color("c8283c"))
		put("crest",at,tilt*Basis(Vector3.UP,clock*30.),Vector3(1.75,1.2,1.75),Color(tint[0],1.))
		disc(5,at,.95,tint[0],1.2,0.,0.,tilt*Basis(Vector3.UP,-clock*24.))
		disc(5,at,.95,tint[1],1.,0.,0.,tilt*Basis(Vector3.UP,PI-clock*24.))
		var trail: Array = []
		for k in 11:
			trail.append(out.call(maxf(go-k*.05,0.)) if s <= .06 else back.call(maxf(home-k*.05,0.)))
		ribbon(trail,.42,tint[0],1.1,1,2,tilt.x)
		ribbon(trail,.1,tint[1],1.1,0,2)
		shine(at,2.8)
	if home >= 1.: # The catch.
		var t := (s-.42)/.4
		disc(0,Vector3(-.4,1.15,.5),.2+.9*t,tint[1],1.-t,0.,.3,facing(Vector3.BACK))
		spray(Vector3(-.4,1.15,.5),t,12,.6,.035)
	disc(1,ground+Vector3.UP*.06,1.2*wind,tint[0],.9*wind*(1.-smoothstep(.3,.7,s)),-clock,8.)
	if s > 0.:
		disc(3,hit,2.2,tint[1],1.4*(1.-smoothstep(.02,.28,s)),0.,12.,facing(Vector3.BACK),2.)
		disc(0,hit,.5+3.8*s,tint[0],1.4*(1.-smoothstep(.1,.5,s)),0.,.6,facing(Vector3.BACK))
		disc(0,ground+Vector3.UP*.07,.5+3.6*s,tint[2],1.2*(1.-smoothstep(.1,.5,s)),0.,.5)
		column(ground,.6+.6*s,2.4*minf(1.,s*8.),tint[0],.9*(1.-smoothstep(.1,.45,s)),0,.9)
		debris("chip",hit,s,16,.14,2.4,3.,.8)
		spray(hit,s/.7,40,2.,.055,.7)
