extends "res://scripts/fx_kit.gd"
## Stoops with his talons out in a burst of feathers; for his skill a ring of violet
## feathers hangs in the air, turns to point inwards, and closes.
func setup() -> void:
	palette(["b43cff","ffc23a","7a2ae0"])
	solid("feather",_feather(),60,"gem",.4)
	solid("talon",horn(.13,.5),8,"ghost")

static func _feather() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rows := [[0.,.03],[.18,.13],[.55,.16],[.85,.1],[1.,.0]]
	for j in rows.size()-1:
		for side: float in [-1.,1.]:
			var a := Vector3(0,rows[j][0],.03)
			var b := Vector3(side*rows[j][1],rows[j][0]-.05,0)
			var c := Vector3(side*rows[j+1][1],rows[j+1][0]-.05,0)
			var d := Vector3(0,rows[j+1][0],.03)
			for flip: float in [1.,-1.]:
				var n := Vector3(side*.3,0,1).normalized()*flip
				st.set_normal(n)
				for tri in [[a,b,c],[a,c,d]]:
					if (tri[2]-tri[0]).cross(tri[1]-tri[0]).dot(n) < 0.:
						tri = [tri[0],tri[2],tri[1]]
					for v in tri:
						st.add_vertex(v)
	return st.commit()

func _molt(at: Vector3, s: float, count: int, far: float) -> void:
	for i in count: # Feathers knocked loose, rocking as they come down.
		var a := i*2.39996
		var out := far*(1.-pow(1.-minf(s/.6,1.),2.5))*(.35+.65*_chance(i,1.))
		var fit := smoothstep(0.,.05,s)*(1.-smoothstep(.6,.94,s))
		var rock := sin(s*11.+i)
		put("feather",at+Vector3(cos(a)*out+.1*rock,.3+.5*_chance(i,2.)-1.1*s*s,sin(a)*out),Basis(Vector3.UP,a)*Basis(Vector3.RIGHT,1.2+.5*rock)*Basis(Vector3.FORWARD,.5*rock),.34*fit,tint[i%3])

func main(p: float, s: float, ground: Vector3) -> void:
	lunge(p,s,1.25,.56,.35,-.5,1.)
	var hit := ground+Vector3.UP*1.
	var body: Vector3 = _joint(0)
	var go := smoothstep(.62,1.,p)
	var fade := 1.-smoothstep(.03,.32,s)
	gather(body,smoothstep(.05,.4,p)*(1.-go),14,1.2,3.)
	for i in 4: # Slipstream from both wings.
		var d := -1. if i%2 else 1.
		var wide := d*(.6+.75*floorf(i/2.))
		var points: Array = []
		for k in 8:
			points.append(body+Vector3(wide*(1.-.04*k),.12*k*go+.08*sin(k+clock*9.),-.05-.24*k*go))
		ribbon(points,.12,tint[i%2],go*fade,0,2)
	var close := smoothstep(.76,1.,p)
	for i in 6: # Ghost talons, three from each side.
		var d := -1. if i%2 else 1.
		var h := (floorf(i/2.)-1.)*.36
		var at := hit+Vector3(d*lerpf(1.15,.32,close*close),h+.3*(1.-close),-.3)
		put("talon",at,Basis(Vector3(0,1,0),Vector3(-d,-.35,.2).normalized(),Vector3(-d,-.35,.2).normalized().cross(Vector3.UP)*-1.).orthonormalized(),.8*close,Color(tint[1] if i > 3 else tint[0],1.6*close*fade))
	shine(hit,2.4*close*fade)
	if s > 0.:
		disc(3,hit,1.4,tint[1],1.1*(1.-smoothstep(.02,.22,s)),0.,7.,facing(Vector3.BACK),2.)
		for i in 3:
			var x := (i-1)*.3
			ribbon([hit+Vector3(x-.25,-.7,.15),hit+Vector3(x,0,.3),hit+Vector3(x+.25,.75,.1)],.12*(1.-smoothstep(.1,.4,s)),tint[0],1.4*(1.-smoothstep(.1,.4,s)))
		_molt(hit,s,18,1.2)
		spray(hit,s/.5,20,1.1,.04)

func power(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var body: Vector3 = _joint(0)
	var hit := ground+Vector3.UP*.95
	var whirl := smoothstep(.05,.2,p)*(1.-smoothstep(.45,.6,p))
	for i in 3:
		var a := clock*13.+i*TAU/3.
		ribbon(arc(body+Vector3.UP*(i-1)*.35,Vector3(1.15,0,0),Vector3(0,.0,1.15),a,a-2.2),.16,tint[i],whirl*1.2,0,2)
	const COUNT := 18
	var aim := smoothstep(.58,.74,p)
	var close := clampf((p-.88)/.12,0.,1.)
	close *= close
	for i in COUNT:
		var out := smoothstep(.26+.012*i,.48+.012*i,p)
		if out <= 0.: continue
		var a := i*TAU/COUNT+clock*.7*(1.-close)
		var ring := Vector3(cos(a),.28*sin(a*3.+clock*3.),sin(a))
		var spot := hit+ring*lerpf(1.75,.22,close)
		var from := body+Vector3(cos(a*2.),.2,sin(a*2.))*.5
		var at := from.lerp(spot,out)+Vector3.UP*.8*sin(PI*out)
		var inward := -Vector3(cos(a),.15*sin(a*3.),sin(a)).normalized()
		var rest_way := Vector3(-sin(a),.5,cos(a)).normalized()
		var way := rest_way.slerp(inward,aim)
		if s <= .06:
			put("feather",at,_along(way,clock*(9. if out < 1. else 1.)),Vector3(1.1,1.,1.)*.62,tint[i%2])
			_glow(at+way*.5,.3,tint[1 if i%2 else 0],aim*.8)
		if close > 0.:
			ribbon([spot,spot+ring*.35,spot+ring*1.1*(1.-close*.5)],.07,tint[i%2],1.-smoothstep(0.,.22,s),0,2)
	disc(0,hit,1.8,tint[0],aim*(1.-close)*float(s <= 0.),0.,.25)
	disc(1,ground+Vector3.UP*.06,1.5*smoothstep(.3,.6,p),tint[0],smoothstep(.3,.6,p)*(1.-smoothstep(.3,.7,s)),clock,9.)
	shine(hit,2.*aim+5.*float(s > 0.)*(1.-smoothstep(0.,.5,s))-2.*smoothstep(0.,.3,s))
	if s > 0.: # In, then out.
		disc(2,hit,1.7*(1.-smoothstep(0.,.14,s)),tint[0],1.3,0.,0.,facing(Vector3(0,.4,1)))
		disc(3,hit,2.1,tint[1],1.3*(1.-smoothstep(.04,.3,s)),0.,12.,facing(Vector3.BACK),5.)
		disc(0,hit,.3+4.4*s,tint[0],1.4*(1.-smoothstep(.1,.5,s)),0.,.5,facing(Vector3(0,.5,1)))
		disc(0,ground+Vector3.UP*.07,.5+3.8*s,tint[1],1.2*(1.-smoothstep(.1,.5,s)),0.,.4)
		_molt(hit,s,40,2.1)
		spray(hit,s/.7,36,1.8,.05,.4)
