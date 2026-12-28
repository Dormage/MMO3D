extends "res://scripts/fx_kit.gd"
## Pounces inside a pair of great spectral jaws; for his skill he howls a violet moon
## out of the dark and runs straight through his prey, leaving the air torn open.
func setup() -> void:
	palette(["8a24f0","ff58b4","c890ff"])
	solid("fang",horn(.15,.3),26,"ghost")
	ghostly(3)

func _jaws(at: Vector3, open: float, size: float, strength: float) -> void:
	for up in [1.,-1.]:
		for i in 9:
			var a := lerpf(-1.25,1.25,i/8.)
			var root := Vector3(sin(a)*.8,0,cos(a)*.75-.55)*size
			var lift: float = up*(open*1.05+.08)*size
			var big := (.62 if i in [2,6] else .38)*size
			put("fang",at+root+Vector3.UP*lift+Vector3.BACK*0.,Basis(Vector3.RIGHT,PI if up > 0. else 0.)*Basis(Vector3.UP,a if up < 0. else PI-a),big,Color(tint[i%2 if up > 0. else 0],strength))
		var gum: Array = []
		for i in 13:
			var a := lerpf(-1.4,1.4,i/12.)
			gum.append(at+Vector3(sin(a)*.84,0,cos(a)*.8-.55)*size+Vector3.UP*up*(open*1.05+.1)*size)
		ribbon(gum,.09*size,tint[0],strength*1.2)

func main(p: float, s: float, ground: Vector3) -> void:
	var goal: float = strike.length_m-1.55
	var go := smoothstep(.6,1.,p)
	place(lerpf(-.15*smoothstep(0.,.5,p),goal,go)*(1.-smoothstep(.35,.88,s)))
	var here: float = strike.actor._model.position.z
	var stalk := smoothstep(.05,.5,p)*(1.-go)
	disc(7,Vector3(0,.06,here),1.25,tint[0],stalk,clock,3.)
	gather(Vector3(0,.8,here+.7),stalk,18,1.2,3.)
	var bite := smoothstep(.62,.8,p)
	var shut := smoothstep(.84,1.,p)
	var fade := 1.-smoothstep(.05,.36,s)
	var mouth := Vector3(0,.95,lerpf(1.2,strike.length_m,go))
	_jaws(mouth+Vector3.BACK*.1,(1.-shut*shut)*(.35+.65*bite),1.15,bite*fade*2.)
	for i in 3: # Streaks torn out of the air by the leap.
		var points: Array = []
		for k in 8:
			points.append(Vector3((i-1)*.34,.6+.35*sin(PI*maxf(go-k*.06,0.))+.12*i,lerpf(.2,strike.length_m-.3,maxf(go-k*.07,0.))))
		ribbon(points,.13,tint[i%3],go*fade,1,2)
	shine(mouth,2.6*bite*fade)
	if s > 0.:
		var hit := ground+Vector3.UP*.9
		disc(3,hit,1.5,tint[1],1.2*(1.-smoothstep(.02,.24,s)),0.,8.,facing(Vector3.BACK),2.)
		disc(0,ground+Vector3.UP*.07,.4+3.*s,tint[0],1.2*(1.-smoothstep(.1,.5,s)),0.,.5)
		spray(hit,s/.6,30,1.4,.05,.9)

func power(p: float, s: float, ground: Vector3) -> void:
	var far: float = strike.length_m
	var dash := smoothstep(.8,1.,p)
	dash = pow((p-.8)/.2,1.4) if p > .8 else 0.
	var over := minf(1.,s/.16)
	var gone := s > .16 and s < .52
	strike.actor._model.visible = not gone
	place(lerpf(0.,far,dash)+1.7*over if s < .3 else 0.)
	var here: float = strike.actor._model.position.z
	var howl := smoothstep(.1,.3,p)*(1.-smoothstep(.62,.72,p))
	# The moon he calls up, and the rings of the howl.
	var moon := smoothstep(.12,.5,p)*(1.-smoothstep(.3,.8,s))
	var sky := Vector3(-.3,3.15,-.9)
	disc(2,sky,1.75*moon,tint[0],.5*moon,0.,0.,facing(Vector3(0,.5,1)))
	disc(5,sky,.85*moon,tint[2],1.3*moon,clock*.3,0.,facing(Vector3(0,.5,1),2.3))
	var mouth := _point(bone("Skull"),Vector3(0,.0,.55))
	for i in 3:
		var f := fposmod(clock*1.8+i/3.,1.)
		disc(0,mouth+Vector3(0,.55,.35)*f,.2+.75*f,tint[i%2],howl*sin(PI*f),0.,.3,facing(Vector3(0,.8,.6)))
	disc(7,Vector3(0,.06,0),1.4*smoothstep(.1,.4,p),tint[0],smoothstep(.1,.4,p)*(1.-smoothstep(.0,.2,s)),clock,3.)
	gather(Vector3(0,.8,.2),howl,22,1.7,3.)
	shine(Vector3(0,1.6,0) if p < .8 else ground+Vector3.UP,2.*howl+5.*dash*(1.-smoothstep(0.,.5,s)))
	if dash > 0.:
		for i in 3: # Afterimages strung out behind him.
			var back := (i+1)*.75
			if here-back > -.2:
				ghost(i,Transform3D(Basis.IDENTITY,Vector3(0,0,here-back)),tint[i%2],(.85-.22*i)*(1.-smoothstep(.02,.3,s)))
		var fade := 1.-smoothstep(.35,.85,s)
		var open := smoothstep(0.,.1,s)*(1.-smoothstep(.45,.85,s))
		for i in 3: # Three rifts, opened a moment after he has passed.
			var points: Array = []
			var reach := 1.-(1.-minf(1.,dash+over))
			for k in 15:
				var f := k/14.*reach
				var z := lerpf(far+1.5,far-1.7,1.-f)
				points.append(Vector3((i-1)*.5+.12*sin(z*4.+i),.5+.42*i+.1*sin(z*3.+i*2.),z))
			ribbon(points,.05+.22*open,tint[0],1.3*fade*dash)
			ribbon(points,.03+.08*open,tint[1],1.4*fade*dash)
	if s > 0.:
		var hit := ground+Vector3.UP*.95
		disc(3,hit,1.9,tint[1],1.3*(1.-smoothstep(.02,.26,s)),0.,10.,facing(Vector3.BACK),4.)
		disc(0,ground+Vector3.UP*.07,.5+4.*s,tint[0],1.3*(1.-smoothstep(.1,.55,s)),0.,.6)
		spray(hit,s/.7,44,2.,.055,.7)
	if s > .14 and s < .5:
		dust_ring(Vector3(0,.2,far+1.7),(s-.14)/.36,.8,tint[0].darkened(.6),10,.8)
	if s > .4:
		dust_ring(Vector3(0,.2,0),(s-.4)/.5,1.1,tint[0].darkened(.6),12,.9)
		disc(7,Vector3(0,.06,0),1.2,tint[0],1.-smoothstep(.5,.93,s),clock,3.)
