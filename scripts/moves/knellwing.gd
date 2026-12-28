extends "res://scripts/fx_kit.gd"
## Tolls the bell he carries and the sound itself hits; for his skill a ghost bell the
## size of a house drops over the victim and is rung once.
var bell := 0

func setup() -> void:
	palette(["18dcc4","ffd676","4a78ff"])
	solid("bell",lathe([Vector2(1.02,0),Vector2(1.,.05),Vector2(.84,.2),Vector2(.7,.55),Vector2(.62,1.),Vector2(.55,1.35),Vector2(.38,1.58),Vector2(.14,1.68),Vector2(.12,1.8),Vector2(.0,1.86)],24),1,"ghost")
	solid("clapper",lathe([Vector2(0,-.16),Vector2(.13,-.08),Vector2(.16,.04),Vector2(.1,.14),Vector2(.03,.2),Vector2(.03,1.3),Vector2(0,1.3)],10),1,"ghost")
	bell = bone("Clapper")

func main(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var mouth := _joint(bell)
	var goal := ground+Vector3.UP*.95
	var ring := smoothstep(.05,.4,p)*(1.-smoothstep(.2,.7,s))
	_glow(mouth,.8*ring,tint[0],ring)
	gather(mouth,ring*float(p < .7),16,1.,2.)
	var way := (goal-mouth).normalized()
	for i in 4: # Rings of sound, each wider, that arrive as one.
		var from := .68+.045*i
		var go := clampf((p-from)/(1.-from),0.,1.)
		if go <= 0. or s > .1: continue
		var at := mouth.lerp(goal,go)
		var throb := 1.+.07*sin(clock*45.+i*2.)
		disc(0,at,(.28+.62*go)*throb,tint[i%2],1.35*(1.-.5*absf(go-.5)),0.,.25,facing(way))
		disc(0,at-way*.12,(.2+.5*go)*throb,tint[0],.8,0.,.6,facing(way))
	for i in 3: # Moth dust shaken from the wings and drawn along.
		var points: Array = []
		var go := smoothstep(.66,1.,p)
		for k in 9:
			var f := maxf(go-k*.07,0.)
			points.append(mouth.lerp(goal,f)+Vector3(cos(f*11.+i*2.1),sin(f*11.+i*2.1),0)*.42*sin(PI*f))
		ribbon(points,.07,tint[i],go*(1.-smoothstep(0.,.25,s)),0,2)
	shine(mouth if p < .8 else goal,2.2*ring)
	if s > 0.:
		disc(3,goal,1.4,tint[1],1.1*(1.-smoothstep(.02,.24,s)),0.,8.,facing(Vector3.BACK),2.)
		for i in 3:
			var age := s-.08*i
			if age > 0.:
				disc(0,goal,.35+2.8*age,tint[i%2],1.3*(1.-smoothstep(.06,.42,age)),0.,.3,facing(way))
		spray(goal,s/.6,24,1.2,.045,.3)

func power(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var call := smoothstep(.05,.4,p)
	var mouth := _joint(bell)
	_glow(mouth,1.*call,tint[0],call*(1.-smoothstep(.2,.6,s)))
	gather(mouth,call*(1.-smoothstep(.7,.9,p)),24,1.5,3.)
	var form := smoothstep(.34,.66,p)
	var drop := clampf((p-.8)/.2,0.,1.)
	drop *= drop
	var fade := 1.-smoothstep(.5,.92,s)
	var ringing := smoothstep(0.,.03,s)*(1.-smoothstep(.2,.8,s))
	var sway := .10*sin(clock*3.)*(1.-drop)+.13*sin(s*30.)*ringing
	var foot := ground+Vector3.UP*lerpf(3.1,.02,drop)
	var tilt := Basis(Vector3.FORWARD,sway)
	var squash := 1.+.10*sin(s*46.)*ringing
	put("bell",foot,tilt,Vector3(1.05*squash,1.25/squash,1.05*squash)*(.6+.4*form),Color(tint[0],1.5*form*fade))
	put("clapper",foot+Vector3.UP*.45,Basis(Vector3.FORWARD,sway*4.),1.1*form,Color(tint[1],1.4*form*fade))
	for i in 3: # Gilded bands on it.
		var h: float = [.12,.72,1.5][i]
		disc(0,foot+tilt*Vector3.UP*h*1.25,[1.1,.76,.6][i]*squash*(.6+.4*form),tint[1],1.2*form*fade,0.,.12,tilt)
	disc(1,ground+Vector3.UP*.06,1.45*call,tint[0],call*fade,clock*.6,8.)
	disc(2,ground+Vector3.UP*.05,1.3*form,tint[2],.6*form*fade)
	for i in 4: # Chains of light it hangs from, let go as it falls.
		var a := i*TAU/4.+.4
		ribbon([foot+Vector3.UP*2.2,foot+Vector3(cos(a)*.35,3.4,sin(a)*.35),foot+Vector3(cos(a)*.9,5.,sin(a)*.9)],.05,tint[1],form*(1.-drop),0,2)
	shine(ground+Vector3.UP*1.2,1.8*form*fade+5.*ringing)
	if s > 0.:
		for i in 4: # The toll goes out in four walls of sound.
			var age := s-.11*i
			if age > 0.:
				disc(0,ground+Vector3.UP*(.1+.3*i),1.1+4.6*age,tint[i%2],1.5*(1.-smoothstep(.08,.5,age)),0.,.35)
		disc(3,ground+Vector3.UP*.9,2.3,tint[1],1.3*(1.-smoothstep(.02,.28,s)),0.,12.,facing(Vector3.BACK),7.)
		dust_ring(ground,s/.7,2.2,Color("6a7a84"),14,.7)
		spray(ground+Vector3.UP*.5,s/.8,36,2.2,.045,.3,.5)
