extends "res://scripts/fx_kit.gd"
## Sends a fan of ice lances from her fingertips; for her skill a cage of ice grows
## round the victim, closes with her hands, and is broken.
const ICE := [Color("3aa6ff"),Color("d4f4ff"),Color("6a6cf4")]
var palms: Array[int] = []

func setup() -> void:
	palette(["3a9eff","e4fbff","8a7cff"])
	solid("lance",crystal(.11,.72),16,"gem",.5)
	solid("bar",crystal(.17,.8),24,"gem",.35)
	solid("chip",crystal(.42,.5),46,"gem",.45)
	palms = [bone("Palm.L"),bone("Palm.R")]

func main(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var palm := _joint(palms[1])
	var goal := ground+Vector3.UP*1.
	var cold := smoothstep(.04,.4,p)
	_glow(palm,.8*cold,tint[0],cold*(1.-smoothstep(.1,.4,s)))
	gather(palm,cold*float(p < .6),16,1.,4.)
	disc(6,palm+Vector3(0,.1,.3),.8*cold,tint[0],cold*(1.-smoothstep(.6,.85,p)),clock,0.,facing(Vector3(0,.2,1)))
	shine(palm if p < .8 else goal,2.*cold*(1.-smoothstep(0.,.35,s)))
	const COUNT := 5
	for i in COUNT:
		var spread := i-(COUNT-1)*.5
		var from := .56+.045*i
		var set_ := smoothstep(.2+.05*i,.36+.05*i,p)
		var go := clampf((p-from)/(1.-from),0.,1.)
		var home := Vector3(spread*.52,2.35-.17*absf(spread),.35) # Hung in an arch over her.
		var end := goal+Vector3(spread*.12,.10*sin(i*2.),0)
		var at := home.lerp(end,go*go*.5+go*.5)+Vector3(spread*.28,.2,0)*sin(PI*go)
		var way := (goal-home).normalized()
		if s <= .0:
			put("lance",at-way*.55,_along(way,i),Vector3(1.2,1.,1.2)*1.05*set_,ICE[i%3])
		_glow(at+way*.4,.34*set_,tint[1],set_*(1.-smoothstep(0.,.15,s)))
		if go > 0.:
			ribbon([at,at-way*.7*go,at-way*1.7*go],.13,tint[i%2*2],1.1*(1.-smoothstep(0.,.2,s)),0,2)
			if s <= 0.: # Ice dust falling off them.
				for k in 5:
					var f := .3*k+.3*_chance(i*5+k,floorf(clock*12.))
					var fleck := at-way*(.3+f*go)+Vector3(_chance(k,i)-.5,-.5*f,_chance(i,k)-.5)*.3
					strike._line(fleck,fleck-way*.12,.03*(1.-f*.5),hue(k))
	if s > 0.:
		disc(6,goal,.6+2.4*s,tint[0],1.4*(1.-smoothstep(.12,.46,s)),s*1.4,0.,facing(Vector3.BACK))
		disc(3,goal,1.6,tint[1],1.2*(1.-smoothstep(.02,.22,s)),0.,9.,facing(Vector3.BACK),2.)
		for i in 7: # Broken lances stay stuck a moment.
			var a := i*TAU/7.
			put("lance",ground+Vector3(cos(a)*.6,-.1,sin(a)*.6),Basis(Vector3(sin(a),0,-cos(a)),-.5-.2*sin(i*3.)),Vector3(1.4,.75,1.4)*smoothstep(0.,.06,s)*(1.-smoothstep(.34,.5,s)),ICE[i%3])
		debris("chip",goal,s,18,.16,2.2,2.4,.54,ICE)
		spray(goal,s/.45,24,1.3,.045)

func power(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var call := smoothstep(.04,.35,p)
	for i in palms:
		var palm := _joint(i)
		_glow(palm,.9*call,tint[0],call*(1.-smoothstep(.05,.3,s)))
		gather(palm,call*float(s <= 0.),12,.9,4.)
	var hold := 1.-smoothstep(.12,.4,s)
	disc(6,ground+Vector3.UP*.07,1.9*call,tint[0],1.4*call*hold,clock*.35)
	disc(1,ground+Vector3.UP*.06,2.05*call,tint[2],.8*call*hold,-clock*.6,6.)
	disc(2,ground+Vector3.UP*.05,1.9*call,tint[0],.5*call*hold)
	var shut := smoothstep(.5,.9,p)*.6+.4*pow(clampf((p-.88)/.12,0.,1.),2.)
	const BARS := 11
	if s <= .07:
		for i in BARS: # They come up one after another, then lean in.
			var a := i*TAU/BARS+.35*shut
			var way := Vector3(cos(a),0,sin(a))
			var up := smoothstep(.2+.022*i,.36+.022*i,p)
			var r := lerpf(1.6,.68,shut)
			var tall := (2.+.5*sin(i*2.6))*up
			put("bar",ground+way*r+Vector3.DOWN*.12,Basis(Vector3(-way.z,0,way.x),.10+.28*shut),Vector3(1.05,1.,1.05)*tall*Vector3(1.,1.,1.),ICE[i%3])
			put("bar",ground+way*(r+.2)+Vector3.DOWN*.1,Basis(Vector3(-way.z,0,way.x),-.3),Vector3(1.2,1.,1.2)*.5*up,ICE[(i+1)%3])
			_puff(ground+way*r+Vector3.UP*.15,.45,.5*up*(1.-shut),Color("cdeeff"))
		for ring in 3: # Bands of frost tie the bars together as it closes.
			disc(0,ground+Vector3.UP*(.5+.55*ring),lerpf(1.62,.66-.08*ring,shut),tint[ring%2],shut*1.1,0.,.12)
	for i in 16: # Snow, drawn inwards.
		var f := fposmod(_chance(i,1.)+clock*.8,1.)
		var a := i*2.39996+clock*2.4
		_glow(ground+Vector3(cos(a),0,sin(a))*lerpf(1.9,.3,f)+Vector3.UP*(2.3*(1.-f)+.1),.13,tint[1],call*hold*sin(PI*f))
	shine(ground+Vector3.UP*1.1,2.*call*hold+6.*float(s > 0.)*(1.-smoothstep(0.,.35,s)))
	if s > 0.:
		disc(3,ground+Vector3.UP,2.5,tint[1],1.4*(1.-smoothstep(.02,.24,s)),0.,14.,facing(Vector3.BACK),4.)
		disc(0,ground+Vector3.UP*.08,.7+6.*s,tint[0],1.5*(1.-smoothstep(.08,.45,s)),0.,.7)
		disc(6,ground+Vector3.UP*1.1,.8+3.*s,tint[1],1.3*(1.-smoothstep(.08,.42,s)),s*2.,0.,facing(Vector3.BACK))
		column(ground,.7+1.6*s,2.8*minf(1.,s*12.),tint[0],1.1*(1.-smoothstep(.06,.36,s)),0,.8)
		debris("chip",ground+Vector3.UP*.9,s,44,.27,3.8,3.4,.55,ICE)
		spray(ground+Vector3.UP,s/.5,40,2.4,.05,.5)
