extends "res://scripts/fx_kit.gd"
## Rams with the disc between his horns; for his skill he kneads a small sun and rolls
## it over the victim.
func setup() -> void:
	palette(["ff9d12","ffe08a","2fdcc0"])
	solid("shard",crystal(.24,.5),30,"gem",.9)

func main(p: float, s: float, ground: Vector3) -> void:
	lunge(p,s,1.35,.64,.3)
	var disc_at := _point(0,Vector3(0,.72,1.25))
	var power := smoothstep(.05,.6,p)*(1.-smoothstep(.0,.35,s))
	disc(1,disc_at,.62+.3*power,tint[0],power*.9,clock*2.6,8.,facing(Vector3.BACK))
	disc(3,disc_at,.5+1.1*power,tint[1],power*.8,0.,9.,facing(Vector3.BACK,clock*.8),1.)
	_glow(disc_at,.9*power,tint[1],power*.8)
	gather(disc_at,1.-s*4. if s > 0. else p,20)
	shine(disc_at,2.2*power)
	if s > 0.:
		var hit := ground+Vector3.UP*.75
		disc(3,hit,1.9*(1.-pow(1.-minf(s/.35,1.),3.)),tint[1],1.4*(1.-smoothstep(.05,.4,s)),0.,12.,facing(Vector3.BACK),4.)
		disc(0,hit,.3+3.4*s,tint[0],1.2*(1.-smoothstep(.1,.5,s)),0.,.4,facing(Vector3.BACK))
		spray(hit,s/.6,34,1.4,.055)
		for i in 9: # Flares curl off the disc like a corona.
			var a := i*TAU/9.+.3
			var way := Vector3(cos(a),sin(a),.25)
			var side := Vector3(-sin(a),cos(a),0)
			var out := .2+2.*s
			ribbon([hit+way*(out+.5)+side*.35*s,hit+way*(out+.2)+side*.1,hit+way*out*.6],.12,tint[0],1.-smoothstep(.1,.5,s),1,2)

func power(p: float, s: float, ground: Vector3) -> void:
	place(.0)
	var grow := smoothstep(.12,.68,p)
	var size := .16+.62*grow
	var go := clampf((p-.76)/.24,0.,1.)
	var from := Vector3(0,size,1.05)
	var spot := from.lerp(ground+Vector3.UP*(size-.05),go*go*.4+go*.6)
	spot.z -= .28*sin(PI*clampf((p-.66)/.1,0.,1.))
	var alive := smoothstep(.1,.22,p)*(1.-smoothstep(0.,.09,s))
	orb(spot,size*(1.+4.*s),alive)
	disc(2,spot,size*2.4,tint[0],.35*alive,0.,0.,facing(Vector3(0,.7,1)))
	for i in 7: # Prominences loop off the surface as it turns.
		var spin := Basis(Vector3.RIGHT,clock*(3.+7.*go))*Basis(Vector3(sin(i*2.1),cos(i*1.7),.3).normalized(),i*2.4)
		ribbon(arc(spot,spin.x*size*1.3,spin.y*size*1.3,-.2,1.5+.5*sin(clock*5.+i)),.06+.05*size,tint[i%2],alive*.9,1)
	disc(1,Vector3(0,.05,1.05),.9*grow,tint[0],.8*grow*(1.-go)*float(s <= 0.),clock,8.)
	gather(spot,p*(1.-go),34,1.8,4.)
	shine(spot,3.4*alive)
	if go > 0.: # A scorched, glowing track behind it.
		var track: Array = []
		for i in 9:
			var f := i/8.
			track.append(Vector3(sin(f*9.)*.06,.05,lerpf(spot.z,1.,f)))
		ribbon(track,.42,tint[0],.9*(1.-smoothstep(.25,.8,s)),1,2,Vector3.RIGHT)
	if s > 0.:
		var fade := 1.-smoothstep(.15,.75,s)
		shine(ground+Vector3.UP,6.*(1.-smoothstep(0.,.5,s)))
		disc(3,ground+Vector3.UP*.8,.8+4.*minf(s,.4),tint[1],1.5*(1.-smoothstep(.05,.4,s)),0.,14.,facing(Vector3.BACK),7.)
		disc(0,ground+Vector3.UP*.08,.4+4.4*(1.-pow(1.-minf(s/.6,1.),2.)),tint[0],1.5*fade,0.,.7)
		disc(1,ground+Vector3.UP*.06,1.5,tint[2],fade,s*1.2,8.)
		column(ground,.75+s*.7,2.7*(1.-pow(1.-minf(s/.3,1.),3.)),tint[0],fade,0,.7,0.,1.6)
		debris("shard",ground+Vector3.UP*.4,s,18,.3,2.6,4.4,.9)
		spray(ground+Vector3.UP*.7,s/.8,50,2.2,.06,1.2,.5)
		dust_ring(ground,s/.7,1.8,Color("d6a25a"))
