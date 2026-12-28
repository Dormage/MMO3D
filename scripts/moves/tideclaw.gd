extends "res://scripts/fx_kit.gd"
## A boxer's hook that lands like a breaker; for his skill he lifts the sea behind him
## with both claws and throws it over the victim.
const SEA := [Color("0fa0b4"),Color("0a5e94"),Color("8ff4ea")]
var fist := 0

func setup() -> void:
	palette(["ff6a3a","ffe08a","18b8c8"])
	solid("wave",_wave(),1,"gem",.22)
	fist = bone("Pincer-1")

## A breaker two units wide and one tall, rolling towards +Z.
static func _wave() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var cut := [[-1.15,0.],[-.85,.1],[-.55,.32],[-.3,.62],[-.05,.88],[.22,1.],[.47,.93],[.62,.72],[.6,.52],[.46,.66],[.24,.7],[.08,.52],[.02,.26],[.1,0.]]
	var at := func(j: int, i: int) -> Vector3:
		var x := i/7.-1.
		var fall := 1.-.75*pow(absf(x),2.6)
		var chop := .05*sin(i*2.3+j*.9)
		return Vector3(x*(1.-.06*j/13.),cut[j][1]*(fall+chop),cut[j][0]*(.55+.45*fall)-.5*x*x+chop)
	for j in cut.size()-1:
		for i in 14:
			var a: Vector3 = at.call(j,i)
			var b: Vector3 = at.call(j,i+1)
			var c: Vector3 = at.call(j+1,i+1)
			var d: Vector3 = at.call(j+1,i)
			for tri in [[a,b,c],[a,c,d]]:
				var n: Vector3 = (tri[2]-tri[0]).cross(tri[1]-tri[0]).normalized()
				# White on the lip, deep at the foot.
				st.set_color(Color.WHITE)
				st.set_normal(n)
				for v in tri: st.add_vertex(v)
				st.set_normal(-n)
				for k in [0,2,1]: st.add_vertex(tri[k])
	return st.commit()

func _drops(at: Vector3, s: float, count: int, far: float, up: float) -> void:
	for i in count:
		var way: Vector3 = strike._rad(i*2.4)*(.3+_chance(i,1.))*far+Vector3.UP*(.4+_chance(i,2.))*up
		var drop := at+way*s+Vector3.DOWN*4.9*s*s
		if drop.y > .04:
			strike._line(drop,drop+(way+Vector3.DOWN*9.8*s)*.032,.05*(1.-smoothstep(.4,.9,s)),Color(SEA[i%3]*LINE*1.3,1.))

func main(p: float, s: float, ground: Vector3) -> void:
	lunge(p,s,1.45,.6,.2,-.6,.6)
	var claw := _point(fist,Vector3(.1,.0,.45))
	var hit := ground+Vector3.UP*.85
	var ready := smoothstep(.06,.5,p)*(1.-smoothstep(.1,.4,s))
	_glow(claw,.7*ready,tint[0],ready)
	gather(claw,ready*float(s <= 0.),16,.9,4.)
	var go := smoothstep(.66,1.,p)
	var fade := 1.-smoothstep(.04,.34,s)
	# The hook drags a curl of water round from the right.
	for i in 3:
		var r := 1.25-.22*i
		var a := lerpf(-2.9,-1.35,go*go)
		ribbon(arc(hit+Vector3(.15,.1*i-.1,-.3),Vector3(r,.12,0),Vector3(0,0,-r*.75),a+PI*0.,a-1.5*go,16),.3-.07*i,SEA[i],1.3*go*fade,3,2,Vector3.UP)
	disc(0,claw,.3+.2*sin(clock*30.),tint[1],go*fade,0.,.4,facing(Vector3(1,0,.4)))
	shine(claw,2.4*ready)
	if s > 0.:
		disc(3,hit,1.6,tint[1],1.2*(1.-smoothstep(.02,.24,s)),0.,8.,facing(Vector3.BACK),2.)
		disc(0,hit,.3+3.*s,SEA[0],1.4*(1.-smoothstep(.08,.42,s)),0.,.6,facing(Vector3(.8,0,1)))
		column(ground,.7+s,1.5*sin(PI*minf(s/.55,1.)),SEA[0],1.2*(1.-smoothstep(.3,.55,s)),2,.55)
		_drops(hit,s,34,1.8,2.8)

func power(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var far: float = strike.length_m
	var swell := smoothstep(.12,.62,p)
	var run := smoothstep(.72,1.,p)
	run *= run
	var crash := smoothstep(0.,.3,s)
	var fade := 1.-smoothstep(.3,.7,s)
	disc(7,Vector3(0,.06,0),1.7*swell,SEA[0],swell*(1.-run),clock,5.)
	gather(Vector3(0,.5,-.2),swell*(1.-run),22,1.8,4.)
	# The breaker: it heaves up behind him, runs through and falls apart on the victim.
	var z := lerpf(-1.1,far-.35,run)+1.1*crash
	var high := lerpf(.05,1.95,swell)*(1.-.85*crash)
	var wide := lerpf(.7,1.65,swell)*(1.+.25*crash)
	if fade > .02:
		put("wave",Vector3(0,-.02,z),Basis.IDENTITY,Vector3(wide,high,1.25*(.6+.4*run)+.5*crash),SEA[0])
	for i in 13: # Foam and spray along the lip.
		var x := lerpf(-1.,1.,i/12.)
		var lip := Vector3(x*wide*.95,high*(1.-.75*pow(absf(x),2.6)),z+.35-.6*x*x)
		_puff(lip+Vector3.UP*.04*sin(clock*14.+i),.17+.06*sin(i*2.),.8*swell*fade,Color("d4fff8"))
		if i < 12:
			var f := fposmod(clock*2.+_chance(i,1.),1.)
			strike._line(lip+Vector3(0,.35*f-.5*f*f,.6*f),lip+Vector3(0,.35*f-.5*f*f+.08,.6*f+.03),.035*swell*fade*(1.-f),Color(SEA[2]*LINE,1.))
	if run > 0.: # The wet track it leaves.
		var track: Array = []
		for k in 8:
			track.append(Vector3(.1*sin(k*2.),.05,lerpf(z,.2,k/7.)))
		ribbon(track,1.1*run,SEA[1],.7*(1.-smoothstep(.5,.93,s)),3,2,Vector3.RIGHT)
	disc(1,ground+Vector3.UP*.06,1.2*swell,tint[0],.9*swell*(1.-smoothstep(.2,.6,s)),clock,7.)
	shine(Vector3(0,1.2,z+.6),2.2*swell*fade,SEA[2])
	if s > 0.:
		column(ground,1.+1.3*s,2.7*sin(PI*minf(s/.75,1.)),SEA[0],1.3*(1.-smoothstep(.45,.75,s)),2,.6)
		column(ground,.5+.8*s,3.1*sin(PI*minf(s/.65,1.)),SEA[2],1.1*(1.-smoothstep(.4,.65,s)),2,.5)
		disc(0,ground+Vector3.UP*.08,.7+4.2*s,SEA[2],1.4*(1.-smoothstep(.15,.65,s)),0.,.8)
		disc(3,ground+Vector3.UP*.9,2.,tint[1],1.1*(1.-smoothstep(.02,.25,s)),0.,9.,facing(Vector3.BACK),4.)
		_drops(ground+Vector3.UP*.8,s,70,2.4,4.)
