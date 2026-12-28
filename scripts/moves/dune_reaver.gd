extends "res://scripts/fx_kit.gd"
## Scissors both scythes shut through the victim; for his skill he spins like a top and
## ends in an X that grows amethyst out of the ground.
var tips: Array[int] = []
var past := [[],[]]
const GEODE := [Color("c03ae0"),Color("7a2fd0"),Color("ff62ea")]

func setup() -> void:
	palette(["ff8a1e","ffd28a","e03ee8"])
	solid("geode",crystal(.24,.7),44,"gem",.75)
	solid("chip",crystal(.45,.5),24,"gem",.6)
	tips = [bone("Pincer.L"),bone("Pincer.R")]

func _x(at: Vector3, s: float, size: float, fade: float) -> void:
	for d in [-1,1]:
		var open := 1.-pow(1.-minf(s/.12,1.),3.)
		var points: Array = []
		for k in 13:
			var f := lerpf(-1.,1.,k/12.)*open
			points.append(at+Vector3(d*f*size,f*size*.72,.32*(1.-f*f)))
		ribbon(points,.2*fade+.02,tint[0],1.4*fade)
		ribbon(points,.07,tint[2],1.5*fade)

func main(p: float, s: float, ground: Vector3) -> void:
	lunge(p,s,2.1,.66,.25,-.9,.8)
	var hit := ground+Vector3.UP*.95
	var sweep := smoothstep(.6,1.,p)
	for i in 2:
		var d := 1-i*2
		var glow := smoothstep(.1,.6,p)*(1.-smoothstep(0.,.3,s))
		var tip := _point(tips[i],Vector3(d*.05,.0,.75))
		_glow(tip,.34*glow,tint[2],glow)
		# Crescents that follow the blades in from both sides.
		var edge := arc(Vector3(0,hit.y,.35),Vector3(d*1.9,.35*d,0),Vector3(0,.1,hit.z-.2),lerpf(-.5,1.45,pow(sweep,2.)),lerpf(-.5,.1,sweep))
		ribbon(edge,.32*sweep,tint[0],1.2*sweep*(1.-smoothstep(0.,.2,s)),1,2)
		ribbon(edge,.09,tint[1],sweep*(1.-smoothstep(0.,.2,s)),0,2)
		gather(tip,glow*float(s <= 0.),10,.6)
	shine(hit,2.5*sweep*(1.-smoothstep(0.,.4,s)))
	if s > 0.:
		_x(hit,s,1.15,1.-smoothstep(.08,.42,s))
		disc(3,hit,1.4,tint[1],1.2*(1.-smoothstep(.02,.22,s)),0.,7.,facing(Vector3.BACK),3.)
		debris("chip",hit,s,12,.16,2.,2.,.7,GEODE)
		spray(hit,s/.55,30,1.3,.05)

func power(p: float, s: float, ground: Vector3) -> void:
	lunge(p,s,2.1,.5,.2,-.9,.8)
	var here: float = strike.actor._model.position.z
	var turn := smoothstep(.32,.5,p)*(1.-smoothstep(.9,.98,p))
	var fade := 1.-smoothstep(.3,.75,s)
	var hub := Vector3(0,1.25,here)
	for i in 4: # Two bright rings and two sandy ones around the spin.
		var a := -clock*(15.+i*2.)+i*PI*.5
		var r := 1.35+.14*i
		ribbon(arc(hub+Vector3.UP*(i-1.5)*.24,Vector3(r,.12,0),Vector3(0,.0,r),a,a+2.6,18),.26 if i%2 else .13,tint[0] if i%2 else tint[2],turn*1.2,i%2,2)
	disc(7,Vector3(0,.07,here),1.9,tint[0],turn*.8,clock*2.5,3.)
	column(Vector3(0,0,here),1.7,1.5,Color("d9924e"),turn*.7,1,.6,.04,3.)
	gather(hub,turn,20,1.8,5.)
	shine(hub.lerp(ground+Vector3.UP,float(s > 0.)),2.4*turn+4.5*(1.-smoothstep(0.,.5,s))*float(s > 0.),tint[2])
	disc(1,ground+Vector3.UP*.06,1.35,tint[2],smoothstep(.45,.9,p)*fade,clock*.7,5.)
	if s > 0.:
		var hit := ground+Vector3.UP*.95
		_x(hit,s,1.75,1.-smoothstep(.1,.45,s))
		disc(0,ground+Vector3.UP*.08,.5+3.4*s,tint[0],1.3*(1.-smoothstep(.1,.55,s)),0.,.6)
		# The geode: a bristling rosette, tallest in the middle ring.
		var bloom := 1.-pow(1.-minf(s/.16,1.),3.)
		var sink := smoothstep(.46,.75,s)
		for i in 32:
			var ring := i%3
			var a := i*2.39996
			var out := .42+.34*ring+.12*_chance(i,1.)
			var lean := .22+.33*ring
			var tall := (1.05-.22*ring)*(.65+.6*_chance(i,2.))*bloom
			var facing_out := Basis(Vector3(sin(a),0,-cos(a)),-lean)
			put("geode",ground+Vector3(cos(a)*out,-.1-1.1*sink,sin(a)*out),facing_out,Vector3(1.1,1.,1.1)*tall,GEODE[i%3])
		debris("chip",ground+Vector3.UP*.5,s,22,.2,2.6,4.2,.74,GEODE)
		spray(hit,s/.7,40,1.8,.055,1.)
		dust_ring(ground,s/.65,1.7,Color("d9a05a"))
