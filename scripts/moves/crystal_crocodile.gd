extends "res://scripts/fx_kit.gd"
## Claps shut a pair of ruby jaws far bigger than his own; for his skill he takes hold
## and rolls, dragging a whirl of ruby splinters round the victim.
func setup() -> void:
	palette(["f0142c","ffb070","ff4a3a"])
	solid("tooth",crystal(.2,.25),28,"gem",.75)
	solid("chip",crystal(.38,.5),44,"gem",.6)

func main(p: float, s: float, ground: Vector3) -> void:
	lunge(p,s,1.55,.6,.25,-.6,.8)
	var hit := ground+Vector3.UP*.95
	var rise := smoothstep(.3,.7,p)
	var shut := smoothstep(.8,1.,p)
	shut *= shut
	var fade := 1.-smoothstep(.12,.34,s)
	gather(_joint(bone("Jaw"))+Vector3(0,.1,.6),smoothstep(.05,.4,p)*(1.-shut),16,1.,3.)
	var mid := hit+Vector3(0,0,.1)
	for up in [1.,-1.]: # Rows of crystal teeth hinged behind him.
		var open := lerpf(.78,.06,shut)+.05*sin(s*60.)*float(s > 0.)*fade
		for i in 13:
			var a := lerpf(-1.75,1.75,i/12.)
			var root := mid+Vector3(sin(a)*.72,up*open,cos(a)*.62-.15)
			var big := (.62 if i%3 == 0 else .42)*rise*fade
			put("tooth",root+Vector3.UP*up*big*.8,_along(Vector3(-sin(a)*.18,-up,0).normalized(),i),Vector3(1.,1.,1.)*big,tint[0] if i%3 else tint[2])
		var gum: Array = []
		for i in 13:
			var a := lerpf(-1.8,1.8,i/12.)
			gum.append(mid+Vector3(sin(a)*.76,up*(open+.42*rise),cos(a)*.66-.15))
		ribbon(gum,.13,tint[0],rise*fade*1.2,1,1)
	shine(hit,2.4*rise*fade)
	if s > 0.:
		disc(3,hit,1.6,tint[1],1.2*(1.-smoothstep(.02,.24,s)),0.,8.,facing(Vector3.BACK),2.)
		disc(0,hit,.3+3.*s,tint[0],1.2*(1.-smoothstep(.08,.4,s)),0.,.4,facing(Vector3.BACK))
		debris("chip",hit,s,18,.17,2.2,2.8,.82)
		spray(hit,s/.6,26,1.3,.05,.9)

func power(p: float, s: float, ground: Vector3) -> void:
	var hold := smoothstep(.5,1.,p)*(1.-smoothstep(.58,.86,s))
	place((strike.length_m-1.75)*hold)
	var hit := ground+Vector3.UP*.85
	var charge := smoothstep(.05,.42,p)
	disc(7,Vector3(0,.06,0),1.3*charge,tint[0],charge*(1.-smoothstep(.5,.7,p)),clock*1.4,4.)
	gather(Vector3(0,1.2,.4),charge*(1.-smoothstep(.5,.7,p)),22,1.5,4.)
	disc(1,ground+Vector3.UP*.06,1.4*charge,tint[0],charge*(1.-smoothstep(.55,.85,s)),clock*(1.+5.*float(s > 0.)),6.)
	var go := smoothstep(.55,1.,p)
	if s <= 0.:
		for i in 3:
			ribbon([Vector3((i-1)*.35,1.,lerpf(.6,ground.z-.4,go)),Vector3((i-1)*.4,1.1,lerpf(.4,ground.z-1.4,go)),Vector3((i-1)*.45,.9,0)],.13,tint[i],go,1,2)
	var spin := smoothstep(0.,.08,s)*(1.-smoothstep(.5,.74,s))
	shine(hit,2.*go*float(s <= 0.)+4.*spin)
	if s > 0.:
		# Everything turns about the line between them, the way he does.
		var turn := s*22.
		for i in 4:
			var r := .85+.2*i
			var z := -.75+.42*i
			var a := turn+i*1.7
			ribbon(arc(hit+Vector3(0,0,z),Vector3(r,0,0),Vector3(0,r*.92,0),a,a-3.6,20),.24-.03*i,tint[i%3],1.3*spin,1 if i%2 else 0,2)
		for i in 34:
			var a := turn*(.8+.4*_chance(i,1.))+i*2.39996
			var r := (.55+.85*_chance(i,2.))*(1.+1.2*smoothstep(.45,.8,s))
			var at := hit+Vector3(cos(a)*r,sin(a)*r*.92,(_chance(i,3.)-.5)*1.9)
			at.y = maxf(.08,at.y)
			put("chip",at,Basis(Vector3(.3,.8,.5).normalized(),a*2.),(.12+.2*_chance(i,4.))*smoothstep(0.,.1,s)*(1.-smoothstep(.5,.82,s)),tint[i%3])
		disc(3,hit,2.,tint[1],1.3*(1.-smoothstep(.02,.26,s)),0.,10.,facing(Vector3.BACK),3.)
		disc(0,ground+Vector3.UP*.07,.5+3.6*s,tint[0],1.2*(1.-smoothstep(.1,.5,s)),0.,.6)
		dust_ring(ground,fposmod(s*3.,1.),1.6,Color("5a5048"),10,.6*spin)
		spray(hit,fposmod(s*3.2,1.),30,1.6,.05,.6,.4)
