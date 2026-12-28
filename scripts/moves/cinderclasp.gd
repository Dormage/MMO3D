extends "res://scripts/fx_kit.gd"
## Snaps both pincers shut in a splash of burning honey; for his skill he drives them
## into the ground and a claw of amber closes round the victim, sets, and bursts.
var claws: Array[int] = []

func setup() -> void:
	palette(["ff6a12","ffd24a","ffb021"])
	solid("claw",_talon(),14,"gem",.22)
	solid("chip",crystal(.42,.5),40,"gem",.8)
	claws = [bone("Claw1"),bone("Claw-1")]

static func _talon() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var ring := func(j: int, i: int) -> Vector3:
		var v := j/9.
		var wide := .2*(1.-pow(v,2.2))+.006
		var a := i*TAU/6.
		return Vector3(cos(a)*wide,v+sin(a)*wide*.3,sin(a)*wide-.22*sin(PI*v*.9)+.62*v*v)
	_skin_rings(st,ring,9,6)
	return st.commit()

func _honey(from: Vector3, amount: float, seed: int) -> void:
	for i in 5:
		var f := fposmod(clock*1.3+_chance(i+seed,3.),1.)
		var drop := from+Vector3((_chance(i+seed,4.)-.5)*.3,-.75*f*f,(_chance(i+seed,5.)-.5)*.3)
		strike._line(drop,drop+Vector3.UP*(.05+.2*f),.034*amount*(1.-f),hue(i))

func main(p: float, s: float, ground: Vector3) -> void:
	lunge(p,s,1.75,.62,.2,-.8,.6)
	var hot := smoothstep(.05,.55,p)*(1.-smoothstep(.15,.6,s))
	var hit := ground+Vector3.UP*.75
	for i in 2:
		var d := 1-i*2
		var tip := _point(claws[i],Vector3(-d*.05,.0,.7))
		_glow(tip,.6*hot,tint[0],hot)
		_honey(tip,hot,i*7)
		gather(tip,hot*float(s <= 0.),10,.7,3.)
		var go := smoothstep(.72,1.,p)
		# Molten jaws that shut a moment before the shell does.
		var close := lerpf(1.25,.05,go*go)
		ribbon(arc(hit+Vector3(0,0,-.25),Vector3(d*(.35+close),0,0),Vector3(0,.0,.75),-.7,1.35,14),.2,tint[0],go*(1.-smoothstep(0.,.22,s))*1.3,1,1,Vector3.UP)
		ribbon(arc(hit+Vector3(0,0,-.25),Vector3(d*(.3+close),0,0),Vector3(0,.0,.68),-.7,1.3,14),.06,tint[1],go*(1.-smoothstep(0.,.22,s))*1.3)
	shine(hit,2.4*hot)
	if s > 0.:
		disc(3,hit,1.5,tint[1],1.2*(1.-smoothstep(.02,.25,s)),0.,8.,facing(Vector3.BACK),2.)
		for i in 12: # Strings of honey stretched out by the snap.
			var a := i*TAU/12.+.2
			var way := Vector3(cos(a),sin(a)*.8+.3,.2)
			var far := (.35+.8*_chance(i,1.))*(1.-pow(1.-minf(s/.3,1.),2.))
			var sag := Vector3.DOWN*(2.2*s*s)
			ribbon([hit+way*far+sag*1.4,hit+way*far*.6+sag*.8,hit+way*.1],.075*(1.-smoothstep(.2,.6,s)),tint[i%2],1.-smoothstep(.25,.6,s),1,0)
		debris("chip",hit,s,12,.11,1.8,2.2,.7,[tint[2],tint[1]])
		dust_ring(ground,s/.5,.9,Color("ff8a3a"),8,.3)

func power(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var gleam := smoothstep(.05,.4,p)*(1.-smoothstep(.3,.7,s))
	for i in 2:
		var tip := _point(claws[i],Vector3(0,0,.7))
		_glow(tip,.75*gleam,tint[0],gleam*(1.-smoothstep(.72,.8,p)))
		_honey(tip,gleam*(1.-smoothstep(.6,.7,p)),i*7)
	var slam := (p-.74)/.26 # From his fists to the victim, underground.
	if slam > 0.:
		var fade := 1.-smoothstep(.2,.7,s)
		for i in 3:
			var points: Array = []
			var reach := clampf(slam*2.2,0.,1.)
			for k in 11:
				var f := (1.-k/10.)*reach
				points.append(Vector3((i-1)*.5*(1.-f)+sin(f*13.+i*2.)*.13,.06,lerpf(1.,ground.z,f)))
			ribbon(points,.17,tint[i%2],fade*1.3,1,0,Vector3.RIGHT)
		disc(0,Vector3(0,.07,1.),.3+1.6*clampf(slam*1.6,0.,1.),tint[0],1.2*(1.-smoothstep(.5,1.,slam)),0.,.6)
		dust_ring(Vector3(0,0,1.),slam,1.1,Color("a86a44"),8,.5)
	disc(1,ground+Vector3.UP*.06,1.3*smoothstep(.2,.7,p),tint[2],smoothstep(.2,.6,p)*(1.-smoothstep(.3,.6,s)),clock*.8,6.)
	var rise := smoothstep(.8,1.,p)
	var burst := maxf(0.,s-.34)
	if rise > 0. and burst <= 0.:
		var hold := 1.+.02*sin(clock*70.)*smoothstep(.16,.34,s)
		for i in 7: # Seven talons that close overhead.
			var a := i*TAU/7.
			var out := Vector3(cos(a),0,sin(a))
			var open := 1.-rise*rise
			var basis := Basis(Vector3.UP,atan2(-out.x,-out.z))*Basis(Vector3.RIGHT,-.75*open)
			put("claw",ground+out*(.86+.3*open)+Vector3.DOWN*(1.3*open),basis,Vector3(1.05,1.75,1.05)*hold,Color("e8860c") if i%2 else Color("c9500a"))
		column(ground,.8,1.7,tint[2],rise*.8,2,1.)
	shine(ground+Vector3.UP,3.*rise+5.*float(burst > 0.)-9.*burst)
	light.light_energy = maxf(0.,light.light_energy)
	if burst > 0.:
		var hit := ground+Vector3.UP*.9
		disc(3,hit,2.,tint[1],1.4*(1.-smoothstep(.02,.25,burst)),0.,12.,facing(Vector3.BACK),6.)
		disc(0,ground+Vector3.UP*.07,.8+4.*burst,tint[0],1.3*(1.-smoothstep(.1,.5,burst)),0.,.6)
		debris("chip",ground+Vector3.UP*.7,burst,38,.24,3.,4.,.56,[tint[2],tint[0],tint[1]])
		spray(hit,burst/.5,36,1.9,.05)
	elif s > 0.:
		spray(ground+Vector3.UP*.5,s/.34,20,1.2,.04)
