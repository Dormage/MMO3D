extends "res://scripts/fx_kit.gd"
## Winds himself up and fires a spinning gear; for his skill a clock opens under the
## victim and he brings the hour down on it.
func setup() -> void:
	palette(["ffab1f","fff0b0","22dcc8"])
	solid("gear",_gear(),5,"gem",.25)
	solid("cog",_gear(),26,"gem",.4)

static func _gear() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rim := func(i: int, out: float, y: float) -> Vector3:
		return Vector3(cos(i*TAU/40.)*out,y,sin(i*TAU/40.)*out)
	for i in 40:
		var out := 1. if i%5 < 3 else .8 # Eight square teeth.
		var next := 1. if (i+1)%5 < 3 else .8
		for y in [.09,-.09]:
			st.set_normal(Vector3(0,signf(y),0))
			var a: Vector3 = rim.call(i,.42,y)
			var b: Vector3 = rim.call(i+1,.42,y)
			var c: Vector3 = rim.call(i+1,out,y)
			var d: Vector3 = rim.call(i,out,y)
			for v in ([a,b,c,a,c,d] if y > 0. else [a,c,b,a,d,c]):
				st.add_vertex(v)
		var n := Vector3(cos((i+.5)*TAU/40.),0,sin((i+.5)*TAU/40.))
		for side in [[out,1.],[.42,-1.]]:
			st.set_normal(n*side[1])
			var a: Vector3 = rim.call(i,side[0],.09)
			var b: Vector3 = rim.call(i+1,side[0],.09)
			var c: Vector3 = rim.call(i+1,side[0],-.09)
			var d: Vector3 = rim.call(i,side[0],-.09)
			for v in ([a,b,c,a,c,d] if side[1] > 0. else [a,c,b,a,d,c]):
				st.add_vertex(v)
		if out != next:
			var way := n.cross(Vector3.UP)*signf(next-out)
			st.set_normal(way)
			var a: Vector3 = rim.call(i+1,.8,.09)
			var b: Vector3 = rim.call(i+1,1.,.09)
			var c: Vector3 = rim.call(i+1,1.,-.09)
			var d: Vector3 = rim.call(i+1,.8,-.09)
			for v in [a,b,c,a,c,d,a,c,b,a,d,c]:
				st.add_vertex(v)
	return st.commit()

func main(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var goal := ground+Vector3.UP*.9
	var wind := smoothstep(.05,.62,p)
	var go := clampf((p-.72)/.28,0.,1.)
	var from := Vector3(0,1.5,1.05)
	var spot := from.lerp(goal,go)+Vector3.UP*.25*sin(PI*go)
	var ticks := floorf(clock*9.)+smoothstep(.0,.3,fposmod(clock*9.,1.)) # It turns in ticks until it flies.
	var spin := ticks*.39 if go <= 0. else clock*26.
	var upright := facing(Vector3(0,.15,1),0.).rotated(Vector3.UP,.0)
	var flying := upright.slerp(Basis(Vector3.FORWARD,.25),smoothstep(0.,.3,go))
	var alive := float(s <= 0.)
	put("gear",spot,flying*Basis(Vector3.UP,spin),Vector3(1,1.4,1)*.42*wind*alive,tint[0])
	put("gear",spot+upright.y*.09*(1.-go),flying*Basis(Vector3.UP,-spin*1.6),Vector3(1,1.4,1)*.22*wind*alive,tint[2])
	disc(4,from,.95*wind,tint[2],wind*(1.-smoothstep(0.,.3,go))*alive,ticks/24.,0.,facing(Vector3.BACK))
	disc(2,spot,.95*wind,tint[0],.5*wind*alive,0.,0.,facing(Vector3(0,.6,1)))
	gather(from,wind*float(go <= 0.),18,1.,3.)
	shine(spot if s <= 0. else goal,2.6*wind*(1.-smoothstep(0.,.4,s)))
	if go > 0.:
		var fade := 1.-smoothstep(0.,.2,s)
		for d in [-1,1]: # Sparks grinding off both sides of the gear.
			var points: Array = []
			for k in 8:
				var f := maxf(go-k*.045,0.)
				points.append(from.lerp(goal,f)+Vector3(d*.36+d*.1*k*.3,.25*sin(PI*f)+.05*sin(k+clock*30.),0))
			ribbon(points,.09,tint[0 if d > 0 else 2],1.1*fade,0,2)
	if s > 0.:
		disc(3,goal,1.7,tint[1],1.2*(1.-smoothstep(.02,.25,s)),0.,8.,facing(Vector3.BACK),2.)
		disc(4,goal,.6+1.6*s,tint[0],1.2*(1.-smoothstep(.1,.45,s)),s*2.,0.,facing(Vector3.BACK))
		debris("cog",goal,s,10,.13,2.,2.6,.85)
		spray(goal,s/.6,28,1.4,.05,.6)

func power(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var open := smoothstep(.04,.22,p)
	var fade := 1.-smoothstep(.45,.9,s)
	# Twelve ticks; the hand reaches the top exactly with the hit.
	var hour := clampf((p-.12)/.88,0.,1.)*12.
	var tick := floorf(hour)+smoothstep(0.,.4,fposmod(hour,1.)) if p < 1. else 12.
	var beat := 1.-fposmod(hour,1.)
	var face := ground+Vector3.UP*.07
	disc(4,face,1.75*open,tint[0],1.3*open*fade,tick/12.,0.,Basis(Vector3.UP,PI),0.)
	disc(1,face+Vector3.DOWN*.01,1.95*open,tint[2],.55*open*fade,-tick*.26,12.)
	for i in 12: # Hour marks rise and light up one by one, and all burst at midnight.
		var a := i*TAU/12.+PI*.5
		var at := ground+Vector3(cos(a),0,sin(a))*1.62
		var lit := clampf(hour-i,0.,1.)
		put("cog",at+Vector3.UP*(.12+.55*smoothstep(0.,1.,lit)+(2.*s if s > 0. else 0.)),facing(Vector3(cos(a),.2,sin(a)))*Basis(Vector3.UP,clock*4.*lit),Vector3(1,1.3,1)*(.07+.12*lit)*open*(1.-smoothstep(.1,.5,s)),tint[0] if i%3 else tint[2])
		_glow(at+Vector3.UP*(.12+.55*lit),.4*lit,tint[1],lit*.7*(1.-smoothstep(0.,.3,s)))
	for i in 2: # Big gears turning in the air behind him.
		put("gear",Vector3([-1.05,1.15][i],[2.55,2.35][i],-.45),facing(Vector3.BACK)*Basis(Vector3.UP,(tick*.5+i*.2)*(1. if i else -1.)),Vector3(1,1.2,1)*[.62,.44][i]*open*fade,[tint[0],tint[2]][i])
	column(ground,1.75*open,.75+.25*beat,tint[0],.35*open*fade*float(s <= 0.)*(.5+.5*beat),0,1.)
	shine(ground+Vector3.UP*.9,(1.+1.6*beat)*open*float(s <= 0.)+7.*float(s > 0.)*(1.-smoothstep(0.,.6,s)))
	if s > 0.: # Midnight: the chime.
		for i in 3:
			var age := s-.13*i
			if age > 0.:
				disc(0,ground+Vector3.UP*(.1+.5*i),.4+4.*age,tint[[0,2,0][i]],1.5*(1.-smoothstep(.08,.5,age)),0.,.4)
		column(ground,.7+.6*s,3.6*(1.-pow(1.-minf(s/.15,1.),2.)),tint[0],1.2*(1.-smoothstep(.12,.55,s)),0,.9)
		disc(3,ground+Vector3.UP,2.5,tint[1],1.4*(1.-smoothstep(.02,.28,s)),0.,12.,facing(Vector3.BACK),12.)
		disc(4,ground+Vector3.UP*1.1,.9+1.2*s,tint[1],1.3*(1.-smoothstep(.15,.6,s)),0.,0.,facing(Vector3.BACK))
		debris("cog",ground+Vector3.UP*.6,s,14,.16,2.6,4.4,.92)
		spray(ground+Vector3.UP*.8,s/.8,40,2.2,.05,.6,.5)
