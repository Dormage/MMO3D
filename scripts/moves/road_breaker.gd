extends "res://scripts/fx_kit.gd"
## Brings a maul down two-handed; for his skill he whirls it into a wheel of fire and
## the road itself comes up in slabs.
const ROAD := [Color("8d8a80"),Color("6f6c66"),Color("a39a86")]
var maul := 0

func setup() -> void:
	palette(["ff5a1c","ffc862","ff8a30"])
	var slab := BoxMesh.new()
	slab.size = Vector3(1,.28,1)
	solid("slab",slab,26,"rock",.1)
	solid("stone",crystal(.5,.5),30,"rock",.1)
	maul = bone("Weapon1")

func _head() -> Vector3:
	return _point(maul,Vector3(.005,.5,.24))

func main(p: float, s: float, ground: Vector3) -> void:
	lunge(p,s,1.45,.62,.15,-.6,.8)
	var head := _head()
	var hot := smoothstep(.2,.65,p)*(1.-smoothstep(.1,.45,s))
	_glow(head,.8*hot,tint[0],hot*.8)
	shine(head,2.*hot)
	var go := smoothstep(.76,1.,p)
	var fade := 1.-smoothstep(.02,.3,s)
	var hub: Vector3 = Vector3(.1,1.35,strike.actor._model.position.z+.1)
	var out := Vector2(head.z-hub.z,head.y-hub.y)
	var a := atan2(out.y,out.x)
	var trail := arc(hub,Vector3(0,0,out.length()),Vector3(0,out.length(),0),a,a+2.1*go,16)
	ribbon(trail,.32,tint[0],go*fade,1,2,Vector3.RIGHT)
	ribbon(trail,.12,tint[1],go*fade,0,2,Vector3.RIGHT)
	if s > 0.:
		disc(3,ground+Vector3.UP*.5,1.6,tint[1],1.1*(1.-smoothstep(.02,.24,s)),0.,8.,facing(Vector3.BACK),2.)
		disc(0,ground+Vector3.UP*.07,.4+3.4*(1.-pow(1.-minf(s/.5,1.),2.))*.7,tint[0],1.3*(1.-smoothstep(.1,.5,s)),0.,.6)
		dust_ring(ground,s/.7,1.6,Color("a59a86"),14,.8)
		debris("stone",ground,s,16,.15,2.,3.4,.9,ROAD)
		_cracks(ground,s,7,1.3)

func _cracks(ground: Vector3, s: float, count: int, far: float) -> void:
	for i in count:
		var a := i*TAU/count+.4*_chance(i,2.)
		var points: Array = []
		for k in 6:
			var f := 1.-k/5.
			points.append(ground+strike._rad(a+.35*sin(f*7.+i))*(.15+far*f*minf(1.,s*9.))+Vector3.UP*.06)
		ribbon(points,.085,tint[0],1.3*(1.-smoothstep(.3,.85,s)),1,0,Vector3.UP.cross(strike._rad(a)))

func power(p: float, s: float, ground: Vector3) -> void:
	var goal: float = clampf(strike.length_m-1.45,-.4,1.)
	place(goal*smoothstep(.3,1.,p)*(1.-smoothstep(.35,.9,s)))
	var here: float = strike.actor._model.position.z
	var turn := smoothstep(.14,.36,p)*(1.-smoothstep(.72,.82,p))
	var head := _head()
	var hub := Vector3(0,head.y,here)
	var out := Vector2(head.x-hub.x,head.z-hub.z)
	var a := atan2(out.y,out.x)
	var r := out.length()
	# A wheel of fire that thickens as he speeds up.
	ribbon(arc(hub,Vector3(r,0,0),Vector3(0,0,r),a,a+lerpf(1.2,5.2,turn),26),.34*turn,tint[0],1.4*turn,1,2,Vector3.UP)
	ribbon(arc(hub,Vector3(r*.94,0,0),Vector3(0,0,r*.94),a,a+lerpf(.8,3.6,turn),22),.14*turn,tint[1],1.3*turn,1,2,Vector3.UP)
	disc(0,Vector3(0,.07,here),1.6+.1*sin(clock*30.),Color("a59a86"),.8*turn,0.,.8)
	disc(7,Vector3(0,.06,here),1.5,tint[2],.7*turn,clock*2.,3.)
	dust_ring(Vector3(0,0,here),fposmod(clock*2.2,1.),1.4,Color("a59a86"),8,.5*turn)
	var drop := smoothstep(.8,1.,p)*(1.-smoothstep(0.,.2,s))
	if drop > 0.: # The last swing comes straight down, trailing sparks.
		var top := head+Vector3(0,1.7,-1.)*smoothstep(.8,1.,p)
		ribbon([head,head.lerp(top,.35)+Vector3.UP*.25,top.lerp(head,.25)+Vector3.UP*.3,top],.46*drop,tint[0],1.4*drop,1,2,Vector3.RIGHT)
		ribbon([head,head.lerp(top,.5)+Vector3.UP*.3,top],.18*drop,tint[1],1.3*drop,1,2,Vector3.RIGHT)
		gather(head,drop,12,.8,1.)
	_glow(head,1.1,tint[0],smoothstep(.1,.3,p)*(1.-smoothstep(.0,.3,s)))
	shine(head,3.*smoothstep(.1,.4,p)*(1.-smoothstep(.1,.5,s)))
	if s <= 0.:
		return
	shine(ground+Vector3.UP,6.*(1.-smoothstep(0.,.6,s)))
	for ring in 2: # Paving thrown up in two tilted rings.
		var count := 7+5*ring
		for i in count:
			var age := s-.07*ring
			if age <= 0.: continue
			var b := (i+.5*ring)*TAU/count
			var way := Vector3(cos(b),0,sin(b))
			var up := (1.-pow(1.-minf(age/.12,1.),3.))*(1.-smoothstep(.5,.88,s))
			put("slab",ground+way*(.62+.62*ring)+Vector3.UP*(-.18+.34*up),Basis(Vector3(-way.z,0,way.x),(.62+.25*_chance(i,3.))*up)*Basis(Vector3.UP,-b),Vector3(.42,.55,.5)*minf(1.,up*3.),ROAD[(i+ring)%3])
	_cracks(ground,s,10,2.)
	column(ground,.5+.5*s,2.2*minf(1.,s*9.),tint[0],1.2*(1.-smoothstep(.1,.4,s)),0,.8,.03,2.)
	disc(3,ground+Vector3.UP*.6,2.2,tint[1],1.3*(1.-smoothstep(.02,.28,s)),0.,12.,facing(Vector3.BACK),5.)
	disc(0,ground+Vector3.UP*.08,.6+4.6*(1.-pow(1.-minf(s/.6,1.),2.))*.7,tint[0],1.4*(1.-smoothstep(.12,.6,s)),0.,.7)
	dust_ring(ground,s/.8,2.4,Color("a59a86"),14,.9)
	debris("stone",ground,s,26,.2,2.8,4.8,.93,ROAD)
