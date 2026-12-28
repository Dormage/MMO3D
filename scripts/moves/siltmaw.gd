extends "res://scripts/fx_kit.gd"
## Lunges with a mouthful of sand; for his skill he dives, ploughs a furrow under the
## field and breaches beneath the victim.
const SAND := Color("c79a5a")
var jaw := 0

func setup() -> void:
	palette(["1fc9ae","ffd98a","d9a45c"])
	solid("fang",horn(.17,.35),16,"ghost")
	solid("stone",crystal(.5,.5),40,"rock",.1)
	jaw = bone("Skull")

func main(p: float, s: float, ground: Vector3) -> void:
	lunge(p,s,2.75,.66,.3,-1.,.7)
	var hit := ground+Vector3.UP*.8
	var mouth := _point(jaw,Vector3(0,-.1,.75))
	var hunger := smoothstep(.08,.5,p)*(1.-smoothstep(.72,.95,p))
	disc(7,mouth,.75*hunger,tint[0],hunger,-clock*2.,4.,facing(Vector3(0,.1,1)))
	gather(mouth,hunger,26,1.5,3.) # He breathes the sand in first.
	for i in 6:
		_puff(mouth+Vector3((_chance(i,1.)-.5)*1.4,-.3+.3*_chance(i,2.),.4+.9*fposmod(-clock*1.4+_chance(i,3.),1.)),.26,.3*hunger,SAND)
	# A ring of ghost teeth shuts a beat ahead of his own.
	var bite := smoothstep(.68,1.,p)
	var fade := 1.-smoothstep(.03,.24,s)
	for i in 10:
		var a := i*TAU/10.
		var out := Vector3(cos(a),sin(a),0)
		var wide := lerpf(1.2,.38,bite*bite)
		put("fang",hit+out*wide+Vector3(0,0,-.35),Basis(out.cross(Vector3.FORWARD),out,Vector3.FORWARD).orthonormalized()*Basis(Vector3.RIGHT,PI*.72),.75*bite,Color(tint[0],bite*fade))
	shine(hit,2.*bite*fade)
	if s > 0.:
		disc(3,hit,1.4,tint[1],1.1*(1.-smoothstep(.02,.22,s)),0.,8.,facing(Vector3.BACK),2.)
		disc(0,hit,.3+3.*s,tint[0],1.1*(1.-smoothstep(.08,.4,s)),0.,.4,facing(Vector3.BACK))
		dust_ring(hit+Vector3.DOWN*.4,s/.6,1.3,SAND,12,.6)
		spray(hit,s/.6,30,1.4,.05,1.4)

func power(p: float, s: float, ground: Vector3) -> void:
	# The clip does the diving; only the spot where he does it moves.
	var under := smoothstep(.40,.92,p)
	place(lerpf(0.,strike.length_m,under) if s < .6 else 0.)
	var hole := Vector3(0,.05,.3)
	var dug := smoothstep(.1,.35,p)
	dust_ring(hole,clampf((p-.12)/.38,0.,1.),1.3,SAND,14,.8)
	debris("stone",hole,maxf(0.,(p-.14)*strike.impact_seconds()),12,.16,1.4,3.,.8,[SAND,SAND.darkened(.3)])
	disc(7,hole,1.*dug,SAND.darkened(.45),dug*(1.-smoothstep(.5,.9,p)),clock,3.)
	var run := clampf((p-.42)/.5,0.,1.)
	if run > 0. and s < .6: # The furrow: a line of heaving earth.
		for i in 14:
			var f := i/13.
			var age := run-f
			if age < 0.: continue
			var at := Vector3(sin(f*8.)*.22*(1.-f),0,lerpf(.4,ground.z,f))
			var heave := smoothstep(0.,.08,age)*(1.-smoothstep(.25,.7,s))
			for d in [-1,1]:
				put("stone",at+Vector3(d*.2,-.1+.12*heave,0),Basis(Vector3(.2,.3,1).normalized(),d*(.9+.4*sin(i*3.))),Vector3(.5,.42,.5)*heave,SAND.darkened(.15+.2*_chance(i,d)))
			_puff(at+Vector3.UP*.15,.45,.4*(1.-smoothstep(0.,.45,age)),SAND)
	var warn := smoothstep(.45,.85,p)*(1.-smoothstep(.0,.2,s))
	disc(0,ground+Vector3.UP*.06,1.15-.15*sin(clock*24.),tint[0],warn,0.,.7)
	disc(7,ground+Vector3.UP*.06,1.05,SAND.darkened(.35),warn,clock*2.,4.)
	shine(ground+Vector3.UP*.9,1.5*warn+3.*float(s > 0.)*(1.-smoothstep(0.,.5,s)))
	if s > 0.:
		var fade := 1.-smoothstep(.15,.6,s)
		column(ground,1.05+s*.9,2.8*(1.-pow(1.-minf(s/.22,1.),2.)),SAND,1.3*fade,1,.75,.03,1.4)
		column(ground,.7+s*.5,2.2*minf(s*7.,1.),tint[0],.7*fade,0,.8)
		disc(0,ground+Vector3.UP*.07,.6+4.4*s,tint[1],1.2*(1.-smoothstep(.1,.5,s)),0.,.6)
		debris("stone",ground,s,24,.24,2.4,5.6,1.,[SAND,SAND.darkened(.3),tint[0].darkened(.3)])
		dust_ring(ground,s/.8,2.1,SAND,14,.8)
	if s > .55: # Home again, up through his own hole.
		dust_ring(hole,(s-.55)/.4,1.1,SAND,10,.6)
