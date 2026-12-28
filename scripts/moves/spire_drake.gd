extends "res://scripts/fx_kit.gd"
## Bites with a snap of frost-blue crystal; for his skill he stamps and a row of
## spires, each taller than the last, runs up to the victim.
const ICE := [Color("38b8ff"),Color("bff0ff"),Color("1a7ae0")]
var jaw := 0

func setup() -> void:
	palette(["2fb4ff","fff0b4","8fe4ff"])
	solid("spire",crystal(.2,.72),40,"gem",.4)
	solid("chip",crystal(.4,.5),34,"gem",.5)
	jaw = bone("Jaw")

func main(p: float, s: float, ground: Vector3) -> void:
	lunge(p,s,1.95,.64,.25,-.9,.6)
	var hit := ground+Vector3.UP*.8
	var mouth := _point(jaw,Vector3(0,.05,.55))
	var cold := smoothstep(.06,.5,p)*(1.-smoothstep(.1,.5,s))
	_glow(mouth,.8*cold,tint[0],cold)
	gather(mouth,cold*float(s <= 0.),18,1.,3.)
	var shut := smoothstep(.76,1.,p)
	shut *= shut
	var fade := 1.-smoothstep(.06,.26,s)
	for i in 10: # Crystal closing in from both sides like a second bite.
		var d := 1. if i%2 else -1.
		var h := (floorf(i/2.)-2.)*.24
		var root := hit+Vector3(d*lerpf(1.3,.62,shut),h*1.4,-.1)
		put("spire",root,_along(Vector3(-d,-h*.5,.1).normalized(),i),Vector3(1.1,1.,1.1)*(.62-.12*absf(h)*2.)*smoothstep(.5,.72,p)*fade,ICE[i%3])
	shine(hit,2.4*cold)
	if s > 0.:
		disc(6,hit,.5+1.8*s,tint[2],1.3*(1.-smoothstep(.12,.5,s)),s,0.,facing(Vector3.BACK))
		disc(3,hit,1.4,tint[1],1.1*(1.-smoothstep(.02,.22,s)),0.,8.,facing(Vector3.BACK),2.)
		debris("chip",hit,s,18,.17,2.2,2.6,.85,ICE)
		spray(hit,s/.5,22,1.2,.045,.8)

func power(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var charge := smoothstep(.05,.42,p)
	disc(6,Vector3(0,.06,.2),1.4*charge,tint[0],charge*(1.-smoothstep(.62,.8,p)),clock*.6)
	gather(Vector3(0,.5,.6),charge*(1.-smoothstep(.5,.62,p)),24,1.5,3.)
	var windup: float = strike.impact_seconds()
	var stomp := (p-.62)/.38
	if stomp > 0.:
		disc(0,Vector3(0,.07,.9),.3+2.*stomp,tint[0],1.3*(1.-stomp),0.,.6)
		dust_ring(Vector3(0,0,.9),stomp,1.2,Color("9ac4d4"),10,.6)
	disc(1,ground+Vector3.UP*.06,1.15*charge,tint[0],charge*(1.-smoothstep(.4,.8,s)),clock,6.)
	const ROWS := 5
	for i in ROWS:
		var f := float(i)/(ROWS-1)
		var age := (p-(.64+.36*f))*windup+s
		if age <= 0.: continue
		var last := i == ROWS-1
		var at := Vector3(0,0,lerpf(minf(1.35,ground.z-.7),ground.z,f))
		var grow := (1.-pow(1.-minf(age/.09,1.),3.))*(1.+.08*sin(minf(age,.3)*40.)*(1.-minf(age/.3,1.)))
		var gone := smoothstep(.52,.62,s)
		var tall := .55+.32*i
		if gone < 1.:
			for k in (8 if last else 4):
				var a := k*2.39996+i
				var out := (.62 if last else .24)*(.5+.5*_chance(k+i*8,1.))+(.16 if last else 0.)
				var way := Vector3(cos(a),0,sin(a))
				put("spire",at+way*out+Vector3.DOWN*.12,Basis(Vector3(way.z,0,-way.x),(.38 if last else .3)*out*1.7),Vector3(1.15,1.,1.15)*tall*(1. if k == 0 else .5+.4*_chance(k,2.))*grow*(1.-gone),ICE[(k+i)%3])
		_puff(at+Vector3.UP*.2,.5+age,.5*(1.-smoothstep(0.,.4,age)),Color("c4ecff"))
		_glow(at+Vector3.UP*.3,.9,tint[2],1.-smoothstep(0.,.25,age))
		shine(at+Vector3.UP,3.6*(1.-smoothstep(.0,.6,age)))
	if s > 0.:
		disc(3,ground+Vector3.UP*.9,2.1,tint[1],1.2*(1.-smoothstep(.02,.26,s)),0.,10.,facing(Vector3.BACK),4.)
		disc(0,ground+Vector3.UP*.08,.6+4.*s,tint[0],1.3*(1.-smoothstep(.1,.55,s)),0.,.6)
		spray(ground+Vector3.UP*.7,s/.7,30,1.7,.05,.9)
	if s > .54: # Then the whole row breaks.
		for i in 3:
			debris("chip",Vector3(0,.4,lerpf(1.2,ground.z,i*.5)),s-.54,11,.2,1.6,2.4,.4,ICE)
