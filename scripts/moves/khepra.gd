extends "res://scripts/fx_kit.gd"
## Cracks a burial bandage across the field and winds it round the victim; for her
## skill a golden sarcophagus claps shut on them and bursts into scarabs.
const LINEN := Color("ead2a4")
var hand := 0

func setup() -> void:
	palette(["b04cff","ffd070","ffe1a4"])
	solid("lid",_coffin(),2,"gem",.18)
	solid("scarab",crystal(.42,.45),30,"gem",.7)
	hand = bone("Claws-1")

## One half of a coffin, open towards -X; its outline is the classic shouldered shape.
static func _coffin() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rows := [[0.,.30],[.05,.42],[.35,.40],[.9,.50],[1.35,.62],[1.55,.60],[1.66,.40],[1.95,.40],[2.12,.28],[2.18,.02]]
	var at := func(j: int, i: int) -> Vector3:
		var a := -PI*.5+PI*i/8.
		return Vector3(cos(a)*rows[j][1],rows[j][0],sin(a)*rows[j][1]*.85)
	for j in rows.size()-1:
		for i in 8:
			var q := [at.call(j,i),at.call(j,i+1),at.call(j+1,i+1),at.call(j+1,i)]
			var n: Vector3 = (q[2]-q[0]).cross(q[1]-q[0]).normalized()
			for flip in [1.,-1.]: # Seen from inside while it is open.
				st.set_normal(n*flip*signf(n.dot(q[0]+q[2]-Vector3.UP*(q[0].y+q[2].y))+.0001))
				for v in ([0,1,2,0,2,3] if flip > 0. else [0,2,1,0,3,2]):
					st.add_vertex(q[v])
	return st.commit()

func main(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var claw := _point(hand,Vector3(0,0,.12))
	var goal := ground+Vector3.UP*.95
	var go := clampf((p-.66)/.34,0.,1.)
	var glow := smoothstep(.05,.5,p)*(1.-smoothstep(.3,.7,s))
	_glow(claw,.7*glow,tint[0],glow)
	gather(claw,glow*(1.-go),18,.9,4.)
	if go > 0.:
		var fade := 1.-smoothstep(.42,.8,s)
		var tip := claw.lerp(goal,1.-pow(1.-go,1.7))
		var points: Array = []
		var wrap := smoothstep(0.,.2,s)
		if s > 0.: # Three quick turns round the victim, rising.
			for k in 26:
				var f := 1.-k/25.
				var a := -PI*.5+f*wrap*TAU*3.
				points.append(ground+Vector3(cos(a)*.46,.45+f*wrap*1.05,sin(a)*.46))
		for k in 18:
			var f := k/17.
			var wave := sin(f*13.-clock*26.)*.3*sin(PI*f)*(1.-.75*wrap)
			points.append(tip.lerp(claw,f) if s <= 0. else (ground+Vector3(0,.45,-.46)).lerp(claw,f))
			points[-1] += Vector3(wave*.7,wave,0)
		var slack := smoothstep(.3,.75,s)
		if slack > 0.:
			for k in points.size():
				points[k].y = maxf(.05,points[k].y-slack*slack*1.6)
		ribbon(points,.12,LINEN,fade,2,0)
		ribbon(points.slice(0,20),.05,tint[0],fade*.9,0,2)
		_glow(tip if s <= 0. else goal,.6,tint[0],(1. if s <= 0. else 1.-smoothstep(0.,.3,s)))
		shine(tip if s <= 0. else goal,2.4*fade)
	if s > 0.:
		disc(1,goal,.95,tint[0],1.2*(1.-smoothstep(.1,.5,s)),s*3.,6.,facing(Vector3.BACK))
		disc(3,goal,1.4,tint[1],1.-smoothstep(.02,.22,s),0.,9.,facing(Vector3.BACK),3.)
		spray(goal,s/.6,26,1.1,.045,.5)

func power(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var call := smoothstep(.05,.45,p)
	var heart := Vector3(0,1.55,.45)
	_glow(heart,1.*call,tint[0],call*(1.-smoothstep(.0,.2,s)))
	gather(heart,call*(1.-smoothstep(.75,.95,p)),24,1.3,4.)
	disc(1,ground+Vector3.UP*.06,1.45*call,tint[0],call*(1.-smoothstep(.45,.85,s)),clock*.7,8.)
	disc(7,ground+Vector3.UP*.05,1.2*call,tint[1],.5*call*(1.-smoothstep(.3,.7,s)),clock,4.)
	var rise := smoothstep(.3,.62,p)
	var shut := clampf((p-.8)/.2,0.,1.)
	shut = shut*shut*shut
	var burst := maxf(0.,s-.4)
	if rise > 0. and burst <= 0.:
		var shake := .018*sin(clock*80.)*smoothstep(.12,.4,s)
		for d in [1.,-1.]:
			var basis := Basis(Vector3.UP,0. if d > 0. else PI)*Basis(Vector3.UP,.0)
			var away := lerpf(1.35,.0,shut)+.05*sin(clock*4.+d)*(1.-shut)
			put("lid",ground+Vector3(d*away+shake,-2.3*(1.-rise)+.02,0),basis,Vector3(1.12,1.,1.12),Color("e8a63a"))
			ribbon([ground+Vector3(d*(away+.0),.1,-.62),ground+Vector3(d*away,1.2,-.7),ground+Vector3(d*away,2.1,-.35)],.05,tint[0],rise)
		for i in 5: # Glyphs of light down the seam once it is shut.
			_glow(ground+Vector3(0,.35+.38*i,-.58),.3,tint[0],smoothstep(.02,.1,s)*(.6+.4*sin(clock*20.+i)))
	shine(ground+Vector3(0,1.2,-.6),2.*call+6.*float(burst > 0.)*(1.-smoothstep(0.,.4,burst)))
	if s > 0. and burst <= 0.:
		dust_ring(ground,s/.4,1.2,Color("d9b074"),12)
		disc(0,ground+Vector3.UP*.07,.6+3.6*s,tint[1],1.2*(1.-s*2.4),0.,.4)
	if burst > 0.:
		var fade := 1.-smoothstep(.15,.52,burst)
		column(ground,.62+burst,3.*minf(1.,burst*9.),tint[0],.75*fade,0,.8)
		disc(3,ground+Vector3.UP*1.1,2.1,tint[1],1.3*(1.-smoothstep(.02,.25,burst)),0.,12.,facing(Vector3.BACK),8.)
		for i in 26: # Scarabs scatter on buzzing, curling paths.
			var a := i*2.39996+burst*(4. if i%2 else -4.)
			var far := .4+burst*(2.2+2.*_chance(i,1.))
			var at := ground+Vector3(cos(a)*far,.5+1.3*_chance(i,2.)+.9*burst+.1*sin(clock*30.+i),sin(a)*far)
			var way := Vector3(-sin(a),.2,cos(a))*(1. if i%2 else -1.)+Vector3(cos(a),0,sin(a))*.6
			put("scarab",at,_along(way.normalized()),Vector3(.9,.8,.6)*.2*fade,Color("e8a63a") if i%3 else tint[0])
			strike._line(at,at-way*.16,.02*fade,hue(1))
