extends "res://scripts/fx_kit.gd"
## Flicks three homing embers, each with a mind of its own; for his skill he opens
## wide and drags a burning gaze along the ground onto the victim.
var iris := 0

func setup() -> void:
	palette(["ff3a0a","ffcf5a","ff7a1a"])
	iris = bone("Iris")

func main(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var pupil := _point(iris,Vector3(0,0,.85))
	var goal := ground+Vector3.UP*.95
	var open := smoothstep(.05,.45,p)*(1.-smoothstep(.2,.6,s))
	_glow(pupil,.9*open,tint[0],open*.8)
	gather(pupil,open*float(p < .6),18,1.,4.)
	shine(pupil if p < .85 else goal,2.2*open)
	for i in 3:
		var from := .60+.09*i
		var hold := smoothstep(.1+.1*i,.25+.1*i,p)
		var go := clampf((p-from)/(1.-from),0.,1.)
		var a := clock*4.+i*TAU/3.
		var orbit := pupil+Vector3(cos(a)*.75,sin(a)*.75,.1)
		var curl := Vector3([-1.,1.,.2][i],[.4,.5,1.2][i],0)
		var at := func(f: float) -> Vector3: # A wandering line that makes up its mind late.
			return orbit.lerp(goal,f*f*.45+f*.55)+(curl+Vector3(sin(f*9.+i),cos(f*8.+i),0)*.22)*sin(PI*f)
		var here: Vector3 = at.call(go)
		var alive := hold*(1.-smoothstep(0.,.06,s))
		_glow(here,.62,tint[1],alive)
		_glow(here,1.05,tint[0],alive*.8)
		if i == 0:
			orb(here,.13,alive)
		var tail: Array = []
		for k in 9:
			tail.append(at.call(maxf(go-k*.05,0.)) if go > 0. else pupil+Vector3(cos(a-k*.13)*.75,sin(a-k*.13)*.75,.1))
		ribbon(tail,.24,tint[0],1.2*hold*(1.-smoothstep(0.,.22,s)),1,2)
		ribbon(tail,.11,tint[1],1.1*hold*(1.-smoothstep(0.,.22,s)),1,2)
	if s > 0.:
		disc(3,goal,1.6,tint[1],1.2*(1.-smoothstep(.02,.26,s)),0.,9.,facing(Vector3.BACK),3.)
		disc(0,goal,.3+2.6*s,tint[0],1.2*(1.-smoothstep(.1,.45,s)),0.,.5,facing(Vector3.BACK))
		disc(8,goal,.9+.5*s,tint[0],1.1*(1.-smoothstep(.12,.5,s)),0.,1.-smoothstep(.2,.5,s),facing(Vector3.BACK,PI))
		spray(goal,s/.7,30,1.4,.05,.5)

func power(p: float, s: float, ground: Vector3) -> void:
	place(0.)
	var pupil := _point(iris,Vector3(0,0,.82))
	var far: float = strike.length_m
	var open := smoothstep(.08,.55,p)
	var fade := 1.-smoothstep(.32,.62,s)
	disc(8,pupil+Vector3.BACK*.15,1.25*open,tint[0],open*fade,0.,.35+.75*open,facing(Vector3(0,.15,1),PI))
	for i in 3:
		disc(0,pupil+Vector3.BACK*.2*i,lerpf(1.6,.25,fposmod(clock*1.4+i/3.,1.)),tint[i%2],open*float(p < .68)*fposmod(clock*1.4+i/3.,1.),0.,.3,facing(Vector3(0,.1,1)))
	gather(pupil,open*float(p < .66),34,1.8,3.)
	_glow(pupil,1.5*open,tint[1],open*fade)
	var beam := smoothstep(.66,.7,p)*(1.-smoothstep(.34,.5,s))
	var sweep := smoothstep(.68,1.,p)
	var end := Vector3(.5*sin(sweep*PI*1.5)*(1.-sweep),ground.y+.06,lerpf(1.35,far,sweep)) if s <= 0. else ground+Vector3.UP*lerpf(.06,.95,smoothstep(0.,.12,s))
	if beam > 0.:
		var shake := 1.+.12*sin(clock*70.)
		var line: Array = []
		for k in 9:
			line.append(end.lerp(pupil,k/8.))
		ribbon(line,.44*shake,tint[0],1.1*beam,1,0)
		ribbon(line,.2*shake,tint[2],1.3*beam,0,0)
		ribbon(line,.09,tint[1],1.4*beam,0,0)
		for q in 2: # Threads winding round the beam.
			var way := (end-pupil).normalized()
			var side := way.cross(Vector3.UP).normalized()
			var lift := side.cross(way)
			var points: Array = []
			for k in 20:
				var f := k/19.
				var a := f*15.-clock*24.+q*PI
				points.append(pupil.lerp(end,f)+(side*cos(a)+lift*sin(a))*.2*sin(PI*f))
			ribbon(points,.045,tint[1],beam,0)
		_glow(end,1.5*shake,tint[1],beam)
		disc(3,end+Vector3.UP*.1,.9*shake,tint[0],beam,0.,9.,facing(Vector3(0,.6,.8)),floorf(clock*20.))
		spray(end,fposmod(clock*4.,1.),16,.8,.04,.4,.8)
	# What the gaze has touched keeps burning.
	var burnt := sweep*float(p > .68)
	var cool := 1.-smoothstep(.5,.93,s)
	if burnt > 0.:
		var track: Array = []
		for k in 12:
			var f := burnt*(1.-k/11.)
			track.append(Vector3(.5*sin(f*PI*1.5)*(1.-f),.05,lerpf(1.35,far,f)))
		ribbon(track,.3,tint[0],1.3*cool,1,0,Vector3.RIGHT)
		for k in 8:
			var at: Vector3 = track[1+k]
			var tall := (.35+.25*sin(clock*15.+k*2.))*cool
			ribbon([at+Vector3.UP*tall,at+Vector3.UP*tall*.5,at],.15,tint[k%2*2],1.1*cool,1,2)
	shine(end if beam > 0. else pupil,2.4*open*fade+2.*beam)
	if s > 0.:
		disc(3,ground+Vector3.UP*.9,2.2,tint[1],1.3*(1.-smoothstep(.02,.28,s)),0.,12.,facing(Vector3.BACK),4.)
		disc(0,ground+Vector3.UP*.08,.5+4.*s,tint[0],1.4*(1.-smoothstep(.1,.55,s)),0.,.7)
		column(ground,.6+.5*s,2.5*minf(1.,s*8.),tint[0],1.2*(1.-smoothstep(.25,.7,s)),0,.85,.03,2.)
		spray(ground+Vector3.UP*.7,s/.9,44,2.,.055,.5,.6)
