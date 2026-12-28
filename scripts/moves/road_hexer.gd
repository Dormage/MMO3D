extends "res://scripts/fx_kit.gd"
## Deals four burning hex cards; for her skill chains rise out of a circle and drag
## the victim's light into the ground.
var orb_bone := 0
var staff := 0

func setup() -> void:
	palette(["9a2cf5","ff9cf0","6a34ff"])
	var card := BoxMesh.new()
	card.size = Vector3(.34,.5,.02)
	solid("card",card,5,"gem",.35)
	var link := TorusMesh.new()
	link.inner_radius = .055
	link.outer_radius = .1
	link.rings = 10
	link.ring_segments = 5
	solid("link",link,96,"gem",.45)
	orb_bone = bone("Weapon-1")
	staff = bone("Weapon1")

func main(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var orb_at := _joint(orb_bone)
	var goal := ground+Vector3.UP*.95
	var call := smoothstep(.05,.4,p)
	_glow(orb_at,.75*call,tint[0],call*(1.-smoothstep(.2,.6,s)))
	gather(orb_at,call*float(p < .62),20,.9,4.)
	shine(orb_at if p < .8 else goal,2.2*call*(1.-smoothstep(0.,.4,s)))
	for i in 4:
		var from := .62+.055*i
		var go := clampf((p-from)/(1.-from),0.,1.)
		var a := i*TAU/4.+clock*5.
		var ring := orb_at+Vector3(cos(a)*.5,sin(a)*.42,.15)
		var bend := Vector3([-.9,.75,-.35,1.1][i],[.5,.75,1.05,.25][i],0)
		var at := func(f: float) -> Vector3:
			return ring.lerp(goal,f)+bend*sin(PI*f)
		var here: Vector3 = at.call(go)
		var size := call*(1.-smoothstep(0.,.07,s))*smoothstep(.06*i,.06*i+.2,p)
		var spin := Basis(Vector3.UP,clock*(4.+20.*go)+i)*Basis(Vector3.RIGHT,.3)
		put("card",here,spin,size*.8,Color("3a1466") if i%2 else Color("5a1c8a"))
		put("card",here,spin,Vector3(.62,.62,1.6)*size,tint[1])
		if go > 0.:
			var trail: Array = []
			for k in 9:
				trail.append(at.call(maxf(go-k*.05,0.)))
			ribbon(trail,.17,tint[i%2 if i%2 else 0],1.-smoothstep(0.,.25,s),1,2)
	if s > 0.: # The four cards stamp a star and it burns out.
		disc(1,goal,1.15,tint[0],1.3*(1.-smoothstep(.15,.6,s)),s*2.5,4.,facing(Vector3.BACK))
		disc(3,goal,1.6,tint[1],1.2*(1.-smoothstep(.02,.25,s)),0.,8.,facing(Vector3.BACK),2.)
		disc(0,goal,.3+2.6*s,tint[0],1.2*(1.-smoothstep(.1,.45,s)),0.,.4,facing(Vector3.BACK))
		spray(goal,s/.7,30,1.4,.05,.2)

func power(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var up := smoothstep(.05,.36,p)
	var crown := _point(staff,Vector3(0,.95,0))
	_glow(crown,1.2*up,tint[0],up*(1.-smoothstep(.25,.7,s)))
	gather(crown,up*float(p < .6),26,1.5,5.)
	var slam := clampf((p-.68)/.3,0.,1.)
	if slam > 0.:
		disc(0,Vector3(.45,.07,.4),.2+1.8*slam,tint[1],1.3*(1.-slam),0.,.4)
	var circle := smoothstep(.12,.5,p)
	var fade := 1.-smoothstep(.55,.92,s)
	disc(1,ground+Vector3.UP*.06,1.75*circle,tint[0],1.2*circle*fade,clock*.8,7.)
	disc(1,ground+Vector3.UP*.07,1.*circle,tint[1],.9*circle*fade,-clock*1.3,3.)
	disc(7,ground+Vector3.UP*.05,1.6*circle,tint[2],.8*circle*fade,-clock*1.4,5.)
	# Six chains: up out of the rim, over, and tight round the chest.
	var rise := smoothstep(.70,1.,p)
	var tug := .05*sin(clock*46.)*(1.-smoothstep(.1,.5,s))*float(s > 0.)
	var snap := smoothstep(.5,.85,s)
	for i in 6:
		var a := i*TAU/6.+.26
		var out := Vector3(cos(a),0,sin(a))
		var foot := ground+out*1.62
		var chest := ground+Vector3.UP*(.72+.13*(i%3))+out*.27
		for k in 15:
			var f := k/14.
			if f > rise*1.02: break
			var bow := sin(PI*f)*lerpf(1.1,.12+tug,rise*rise)
			var at := foot.lerp(chest,f)+Vector3.UP*bow
			if snap > 0.:
				at += out*snap*.8*_chance(i*15+k,1.)+Vector3.DOWN*snap*snap*1.4
			var next := foot.lerp(chest,minf(1.,f+.05))+Vector3.UP*sin(PI*minf(1.,f+.05))*lerpf(1.1,.12,rise*rise)
			var way := (next-at).normalized() if (next-at).length() > .01 else (chest-foot).normalized()
			put("link",at,_along(way,PI*.5*(k%2))*Basis(Vector3.RIGHT,PI*.5)*Basis.from_scale(Vector3(.8,1.,1.35)),1.*(1.-snap),tint[0] if k%3 else tint[1])
		_glow(foot+Vector3.UP*.06,.55,tint[1],rise*fade*.8)
		if s > 0.: # Light pulled out of them along the chain.
			for q in 3:
				var f := 1.-fposmod(s*2.4+q/3.+i*.13,1.)
				_glow(foot.lerp(chest,f)+Vector3.UP*sin(PI*f)*.12,.3,tint[1],fade*(1.-snap))
	shine(ground+Vector3.UP,1.2*circle+4.*rise*(1.-smoothstep(.1,.8,s)))
	if s > 0.:
		disc(3,ground+Vector3.UP*.9,1.8,tint[1],1.2*(1.-smoothstep(.02,.26,s)),0.,9.,facing(Vector3.BACK),5.)
		disc(0,ground+Vector3.UP*.08,1.9*(1.-smoothstep(0.,.5,s))+.1,tint[0],1.2*fade,0.,.6)
		column(ground,.55,2.*(1.-snap),tint[0],.7*(1.-smoothstep(.2,.7,s)),0,1.2)
		spray(ground+Vector3.UP*.9,s/.6,26,1.2,.045,.8)
