extends "res://scripts/fx_kit.gd"
## Claps two crescent blades of sand across the field; for his skill he whirls until a
## tornado breaks off him, crosses to the victim and swallows it.
const SAND := Color("bf7434")
var hands: Array[int] = []

func setup() -> void:
	palette(["ff8a26","ffd9a0","3fe0e6"])
	solid("grit",crystal(.5,.5),34,"rock",.2)
	hands = [bone("Hand1"),bone("Hand-1")]

func main(p: float, s: float, ground: Vector3) -> void:
	var goal := ground+Vector3.UP*.85
	for i in 2:
		var d := 1-i*2
		var from := .64+.08*i
		var hand := _joint(hands[i])
		var hold := smoothstep(.08,.45,p)*(1.-smoothstep(from-.03,from+.04,p))
		disc(7,hand,.55*hold,tint[2],hold,clock*2.,3.,facing(Vector3(d*.4,.2,1)))
		gather(hand,hold,12,.8,5.)
		var go := clampf((p-from)/(1.-from),0.,1.)
		if go <= 0.:
			continue
		# Each blade bows out to its own side and they cross on the victim.
		var after := s*4.5
		var at := func(f: float) -> Vector3:
			return Vector3(d*.7,1.45,.75).lerp(goal+Vector3(-d*.15,0,0),f)+Vector3(d*.95*sin(PI*minf(f,1.)),.12*sin(PI*minf(f,1.)),0)
		var here: Vector3 = at.call(go)+Vector3(-d*after*.4,0,after)
		var way: Vector3 = (at.call(minf(go+.05,1.))-at.call(go-.05)).normalized()
		var fade := 1.-smoothstep(.02,.22,s)
		# The crescent lies flat, leading edge forward, tilted like a thrown blade.
		var tilt := Basis(way,d*.65)*Basis(Vector3.UP,atan2(way.x,way.z)+PI)
		disc(5,here,.95,tint[0],1.35*fade,clock*2.,0.,tilt)
		disc(5,here+Vector3.UP*.03,.72,tint[2],.9*fade,clock*3.,0.,tilt)
		var trail: Array = []
		for k in 9:
			trail.append(at.call(maxf(go-k*.045,0.))-way*.1)
		ribbon(trail,.34,SAND,.75*fade,1,2)
		for k in 5:
			_puff(at.call(maxf(go-k*.07,0.)),.26+.05*k,.3*fade*(1.-k*.17),SAND)
	shine(goal if s > 0. else Vector3(0,1.8,.7),2.4*(p if s <= 0. else 1.-minf(s*3.,1.)))
	if s > 0.:
		disc(3,goal,1.7,tint[1],1.3*(1.-smoothstep(.03,.28,s)),0.,8.,facing(Vector3.BACK),2.)
		spray(goal,s/.6,34,1.5,.05,.6)
		dust_ring(ground,s/.6,1.2,SAND,10)

func power(p: float, s: float, ground: Vector3) -> void:
	var born := smoothstep(.1,.6,p)
	var go := smoothstep(.66,1.,p)
	var spot := Vector3(.5*sin(go*PI*2.)*(1.-go),0,0).lerp(ground,go) if go < 1. else ground
	spot.x += .5*sin(go*TAU)
	spot.y = lerpf(0.,ground.y,go)
	var over := smoothstep(0.,.18,s)
	var fade := 1.-smoothstep(.5,.93,s)
	var wide := (.45+.55*born+.3*over)*(1.+.25*smoothstep(.5,.93,s))
	var tall := (1.1+1.5*born+.5*over)
	# Two skins and a core, turning at different speeds.
	column(spot,wide,tall,SAND,born*fade*1.25,1,.22,.13,2.2)
	column(spot,wide*.72,tall*.94,tint[0],born*fade*.9,1,.24,.13,3.2)
	column(spot,wide*.3,tall*.9,tint[2],born*fade*.8,0,.3,.13,2.)
	disc(7,spot+Vector3.UP*.07,1.15*wide,tint[0],born*fade,clock*1.8,3.)
	disc(0,spot+Vector3.UP*.06,1.2*wide+.12*sin(clock*18.),SAND,.8*born*fade,0.,.7)
	for i in 26: # Stones caught in it.
		var h := fposmod(_chance(i,1.)+clock*(.35+.3*_chance(i,2.)),1.)
		var a := i*2.39996+clock*(9.+3.*_chance(i,3.))
		var r := wide*lerpf(.3,1.08,pow(h,1.3))
		put("grit",spot+Vector3(cos(a)*r,h*tall,sin(a)*r),Basis(Vector3(.4,.7,.6).normalized(),a*2.),.09*(.6+_chance(i,4.))*born*fade,
			SAND.darkened(.25) if i%4 else tint[2])
	for i in 4: # Bright streamers winding up the funnel.
		var points: Array = []
		for k in 14:
			var h := k/13.
			var a := i*TAU/4.+clock*11.-h*6.5
			points.append(spot+Vector3(cos(a),0,sin(a))*wide*lerpf(.24,1.06,pow(h,1.4))+Vector3.UP*h*tall)
		ribbon(points,.075,tint[i%3],born*fade,0)
	shine(spot+Vector3.UP*1.1,2.8*born*fade,tint[0])
	dust_ring(spot,fposmod(clock*2.,1.),1.1,SAND,8,.4*born*fade)
	if s > 0.:
		disc(0,ground+Vector3.UP*.08,.6+4.*s,tint[1],1.3*(1.-smoothstep(.1,.5,s)),0.,.5)
		spray(ground+Vector3.UP*.8,s/.8,44,2.,.05,.2,.5)
		dust_ring(ground,s/.8,2.2,SAND,12)
