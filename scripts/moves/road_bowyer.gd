extends "res://scripts/fx_kit.gd"
## Looses one arrow that splits into three on the way; for his skill the arrow turns
## into a hawk of green light that stoops on the victim.
func setup() -> void:
	palette(["5edc4a","fff0b8","2fb878"])
	solid("arrow",lathe([Vector2(.0,.0),Vector2(.012,.01),Vector2(.012,.84),Vector2(.04,.84),Vector2(.0,1.)],6),5,"gem",.35)
	solid("body",lathe([Vector2(0,-.6),Vector2(.09,-.35),Vector2(.17,.1),Vector2(.12,.42),Vector2(.13,.58),Vector2(.05,.74),Vector2(0,.86)],8),1,"ghost")
	solid("plume",crystal(.13,.35),24,"ghost")
	solid("leaf",_leaf(),40,"gem",.45)

static func _leaf() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for side in [-1.,1.]:
		for flip in [1.,-1.]:
			var n := Vector3(-side*.35*flip,flip,0).normalized()
			st.set_normal(n)
			var tri := [Vector3.ZERO,Vector3(side*.3,.1,.45),Vector3(0,0,1)]
			if (tri[2]-tri[0]).cross(tri[1]-tri[0]).dot(n) < 0.:
				tri = [tri[0],tri[2],tri[1]]
			for v in tri:
				st.add_vertex(v)
	return st.commit()

func _nock(p: float) -> Vector3:
	return _joint(bone("String"))

func _leaves(at: Vector3, s: float, count: int, far: float) -> void:
	for i in count:
		var a := i*2.39996+s*2.
		var out := far*(1.-pow(1.-minf(s/.7,1.),2.5))*(.4+.6*_chance(i,1.))
		var fit := 1.-smoothstep(.45,.9,s)
		put("leaf",at+Vector3(cos(a)*out,.6*sin(PI*minf(s,1.))*_chance(i,2.)+.2-s*.7,sin(a)*out),Basis(Vector3(sin(i),1,cos(i*2.)).normalized(),clock*6.+i),.2*fit,tint[i%3])

func main(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var loose := .74
	var goal := ground+Vector3.UP*1.
	var string := _nock(p)
	var draw := smoothstep(.12,.56,p)*float(p < loose)
	var bow := string+Vector3(0,-.02,.45)
	var aim := (goal-string).normalized()
	put("arrow",string,_along(aim),Vector3.ONE*.9*float(draw > .05),Color("d8c088"))
	_glow(string+aim*.85,.45*draw,tint[0],draw)
	gather(string+aim*.8,draw,16,.7,4.)
	disc(1,string+aim*.95,.5*draw,tint[0],draw,clock*2.,5.,facing(aim))
	shine(string+aim*.6,1.6*draw)
	var go := clampf((p-loose)/(1.-loose),0.,1.)
	if go > 0.:
		var fade := 1.-smoothstep(.05,.35,s)
		disc(0,bow+aim*.6,.2+1.*go,tint[1],1.-go,0.,.3,facing(aim))
		for i in 3: # One arrow until halfway, then three that curl back in.
			var side := (i-1)*.95*sin(PI*smoothstep(.28,1.,go))
			var at := func(f: float) -> Vector3:
				return (bow+aim*.4).lerp(goal,f)+Vector3((i-1)*.95*sin(PI*smoothstep(.28,1.,f))+(i-1)*.12*f,(.35 if i == 1 else .12)*sin(PI*f),0)
			var here: Vector3 = at.call(go)
			var way: Vector3 = (at.call(minf(1.,go+.04))-at.call(go-.04)).normalized()
			put("arrow",here-way*.8,_along(way),Vector3.ONE*.95*fade*float(i == 1 or go > .28),Color("d8c088") if i == 1 else tint[0])
			var trail: Array = []
			for k in 8:
				trail.append(at.call(maxf(go-k*.05,0.)))
			ribbon(trail,.09,tint[i%2 if i != 1 else 0],1.1*fade,0,2)
			_glow(here,.35,tint[0],fade)
			if side == 9.: return
		shine(goal,2.*fade)
	if s > 0.:
		disc(3,goal,1.3,tint[1],1.1*(1.-smoothstep(.02,.22,s)),0.,7.,facing(Vector3.BACK),2.)
		disc(0,goal,.25+2.*s,tint[0],1.-smoothstep(.08,.4,s),0.,.3,facing(Vector3.BACK))
		_leaves(goal,s,18,1.2)
		spray(goal,s/.5,18,1.,.04,.4)

func _hawk(at: Vector3, basis: Basis, size: float, flap: float, strength: float) -> void:
	# Forward is +Z, up +Y. Solid feathers of light, a pale edge along the front.
	var spot := func(x: float, y: float, z: float) -> Vector3:
		return at+basis*(Vector3(x,y,z)*size)
	put("body",at,_along(basis.z),Vector3(1,1,1)*size,Color(tint[1],strength))
	for d in [-1.,1.]:
		for k in 8:
			var f := (k+1)/8.
			var root: Vector3 = spot.call(d*(.08+f*1.0),flap*f*f*.7,.28-.12*f)
			var tip: Vector3 = spot.call(d*(.12+f*1.35),flap*f*f*.85,-.42-.30*sin(PI*f*.8))
			put("plume",root,_along((tip-root).normalized(),0.),Vector3(1.5,1.,.5)*(tip-root).length(),Color(tint[0] if k%2 else tint[2],strength*1.3))
		ribbon([spot.call(d*1.42,flap*.92,-.25),spot.call(d*1.1,flap*.72,.16),spot.call(d*.6,flap*.24,.33),spot.call(d*.05,.03,.36)],.07*size,tint[1],strength*1.3,0,0)
		_glow(spot.call(d*.07,.1,.62),.16*size,tint[1],strength)
	for k in 5:
		var a := (k-2)*.24
		put("plume",spot.call(0,0,-.4),_along(basis*Vector3(sin(a),0,-cos(a))),Vector3(1.4,1.,.5)*.62*size,Color(tint[0],strength))

func power(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var loose := .74
	var goal := ground+Vector3.UP*.95
	var string := _nock(p)
	var draw := smoothstep(.2,.66,p)*float(p < loose)
	var aim := (goal-string).normalized()
	var hold := smoothstep(.1,.5,p)*float(p < loose)
	put("arrow",string,_along(aim),Vector3.ONE*.95*float(draw > .02),tint[1])
	for i in 2:
		disc(1,string+aim*(.95+.35*i),(.75-.2*i)*hold,tint[i*2],hold,clock*(2.-4.*i),5.,facing(aim))
	gather(string+aim*.8,hold,30,1.5,5.)
	disc(7,Vector3(0,.06,0),1.1*hold,tint[0],.8*hold,clock,4.)
	for i in 10: # Leaves lifted off the ground around him.
		var a := i*TAU/10.+clock*3.
		put("leaf",Vector3(cos(a)*.95,.2+1.6*fposmod(_chance(i,1.)+clock*.7,1.),sin(a)*.95),Basis(Vector3(1,.3,.2).normalized(),clock*7.+i),.17*hold,tint[i%3])
	shine(string+aim*.6,2.6*hold)
	disc(1,ground+Vector3.UP*.06,1.15*hold+.0,tint[0],hold,-clock,5.)
	var go := clampf((p-loose)/(1.-loose),0.,1.)
	if go > 0.:
		var fade := 1.-smoothstep(.0,.2,s)
		var at := func(f: float) -> Vector3: # Up off the bow, then a stoop.
			return (string+aim*.5).lerp(goal,f)+Vector3.UP*1.15*sin(PI*pow(f,.8))
		var here: Vector3 = at.call(go)
		var way: Vector3 = (at.call(minf(1.,go+.03))-at.call(go-.03)).normalized()
		var side := Vector3.UP.cross(way).normalized()
		var basis := Basis(side,way.cross(side),way)
		_hawk(here,basis,.55+.65*smoothstep(0.,.4,go),lerpf(.35+.45*sin(clock*24.),.75,smoothstep(.5,.9,go)),1.25*fade)
		for d in [-1.,1.]:
			var trail: Array = []
			for k in 9:
				var f := maxf(go-k*.05,0.)
				trail.append(at.call(f)+side*d*(.3+.7*smoothstep(0.,.4,f))+Vector3.UP*.3)
			ribbon(trail,.08,tint[0],fade,0,2)
		disc(0,string+aim*1.1,.3+1.8*go,tint[1],1.2*(1.-go),0.,.4,facing(aim))
		shine(here,3.*fade)
	if s > 0.:
		shine(goal,4.5*(1.-smoothstep(0.,.5,s)))
		disc(3,goal,2.,tint[1],1.3*(1.-smoothstep(.02,.26,s)),0.,10.,facing(Vector3.BACK),6.)
		disc(0,ground+Vector3.UP*.07,.5+3.8*s,tint[0],1.3*(1.-smoothstep(.1,.55,s)),0.,.5)
		var fade := 1.-smoothstep(.4,.9,s)
		for i in 5: # Vines whip up and hold, silencing them.
			var points: Array = []
			var grow := 1.-pow(1.-minf(s/.25,1.),2.)
			for k in 12:
				var h := (1.-k/11.)*grow
				var a := i*TAU/5.+h*4.4
				points.append(ground+Vector3(cos(a),0,sin(a))*lerpf(.8,.36,h)+Vector3.UP*1.5*h)
			ribbon(points,.085,tint[2 if i%2 else 0],1.1*fade,2,2)
		_leaves(goal,s,30,1.8)
