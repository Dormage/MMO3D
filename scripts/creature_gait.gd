extends RefCounted
## Planted steps for monsters that walk. Replaces the leg tracks of a walk or run
## clip so that every foot on the ground moves back exactly as fast as the body
## moves forward. Step length and rhythm follow from the length of the legs, the
## body keeps its authored motion. creature_motion.gd bakes this once per species.
##
## Legs are [upper, lower or "", foot or "", when it reaches furthest forward in
## the authored cycle, 0 to 1]. "run" shifts those times for the run clip; without
## it the walk's body motion is used there too, because the run gallops in place.
const NORMAL := 2. # Ground speed of nearly every monster, in m/s.
const FAST := {"gloomfang":4.}

const PAWS := [["LegBL","ShinBL","PawBL",.75],["LegBR","ShinBR","PawBR",.25],["LegFL","ShinFL","PawFL",.25],["LegFR","ShinFR","PawFR",.75]]
const HOOVES := [["LegBL","ShinBL","HoofBL",.75],["LegBR","ShinBR","HoofBR",.25],["LegFL","ShinFL","HoofFL",.25],["LegFR","ShinFR","HoofFR",.75]]
const AMBLE := [["LegBL","ShinBL","PawBL",.25],["LegBR","ShinBR","PawBR",.75],["LegFL","ShinFL","PawFL",.5],["LegFR","ShinFR","PawFR",0.]]
const BIRD := [["LegL","","FootL",.25],["LegR","","FootR",.75]]
const OUTLAW := [["Leg1","Boot1","",.52],["Leg-1","Boot-1","",.02]]
const SIX := [["Leg10","","",0.],["Leg11","","",.5],["Leg12","","",0.],["Leg-10","","",.5],["Leg-11","","",0.],["Leg-12","","",.5]]
const LEGS := {
	"bear":{"legs":PAWS},"bear_cub":{"legs":PAWS},"wolf":{"legs":PAWS},"mole":{"legs":PAWS},
	"piglet":{"legs":HOOVES},"lamb":{"legs":HOOVES},"deer":{"legs":HOOVES},
	"elephant_calf":{"legs":AMBLE,"run":0.},"mama_elephant":{"legs":AMBLE,"run":0.},"papa_elephant":{"legs":AMBLE,"run":0.},
	"duck":{"legs":BIRD,"run":0.},"peacock":{"legs":BIRD,"run":0.},
	"road_breaker":{"legs":OUTLAW,"run":-.17},"road_warden":{"legs":OUTLAW,"run":-.17},"road_bowyer":{"legs":OUTLAW,"run":-.15},
	"road_hexer":{"legs":OUTLAW,"run":-.15},"road_knife":{"legs":OUTLAW,"run":-.13},
	"tideclaw":{"legs":SIX,"run":0.},"sun_scarab":{"legs":SIX,"run":0.},
	"glass_stinger":{"legs":[["Leg10","","",.06],["Leg11","","",.52],["Leg12","","",.98],["Leg13","","",.43],
		["Leg-10","","",.58],["Leg-11","","",.01],["Leg-12","","",.47],["Leg-13","","",.95]],"run":0.},
	"spire_drake":{"legs":[["Leg1-1","","",.06],["Leg11","","",.48],["Leg-1-1","","",.56],["Leg-11","","",.98]],"run":-.08},
	"slagback":{"legs":[["Leg0L","","",.56],["Leg0R","","",.06],["Leg1L","","",.06],["Leg1R","","",.56],["Leg2L","","",.56],["Leg2R","","",.06]],"run":-.06},
	"cloudhart":{"legs":[["Leg1-1","Shin1-1","",.34],["Leg11","Shin11","",.84],["Leg-1-1","Shin-1-1","",.84],["Leg-11","Shin-11","",.34]],"run":-.01},
	"gloomfang":{"legs":[["Thigh1_0","Shin1_0","",.58],["Thigh1_1","Shin1_1","",.27],["Thigh-1_0","Shin-1_0","",.08],["Thigh-1_1","Shin-1_1","",.77]]},
	"crystal_crocodile":{"legs":[["Thigh.L","Shin.L","Foot.L",.55],["Thigh.R","Shin.R","Foot.R",.05]],"run":-.13},
}

## Ground speed of the walk and run clips, and where the gait changes going up and down.
static func pace(species: String) -> Array:
	var speed: float = FAST.get(species,NORMAL)
	return [speed*.55,speed,speed*.8,speed*.7]

static func bake(species: String, model: Node3D, player: AnimationPlayer, clip: Animation, role: String) -> Animation:
	var rig: Skeleton3D = model.find_children("*","Skeleton3D",true,false)[0]
	var place := Transform3D()
	var node: Node3D = rig
	while node != model.get_parent():
		place = node.transform*place
		node = node.get_parent()
	var speed: float = pace(species)[1 if role=="run" else 0]
	var info: Dictionary = LEGS[species]
	var legs := []
	var tall := 0.
	var soles := _soles(model,rig,place,info.legs)
	for i in info.legs.size():
		var row: Array = info.legs[i]
		var upper := rig.find_bone(row[0])
		var last := rig.find_bone(row[2] if row[2] else row[1] if row[1] else row[0])
		var leg := {"upper":upper,"lower":rig.find_bone(row[1]) if row[1] else -1,"foot":rig.find_bone(row[2]) if row[2] else -1,
			"at":fposmod(row[3]+(info.get("run",0.) if role=="run" else 0.),1.),"last":last}
		leg.heavy = info.legs == AMBLE
		leg.hip = (place*rig.get_bone_global_rest(upper)).origin
		var points: Array = soles[i]
		var middle := Vector3.ZERO
		for p in points: middle += p/points.size()
		leg.end = (place*rig.get_bone_global_rest(leg.foot)).origin if leg.foot >= 0 else middle
		if leg.lower >= 0:
			leg.knee = (place*rig.get_bone_global_rest(leg.lower)).origin
		leg.points = points
		tall = maxf(tall,leg.hip.y-middle.y)
		legs.append(leg)
	# Short legs at the same speed take quicker, relatively longer and springier steps.
	var froude := speed/sqrt(9.8*tall)
	var duty := clampf(.7-.23*froude,.36,.62)
	var length := tall*clampf(.6+.45*froude,.7,1.2)
	var seconds := length/speed/duty
	var frames := maxi(10,ceili(seconds*(72. if info.legs == AMBLE else 40.)))
	var out := _retime(clip,seconds)
	var chain := {}
	for leg in legs:
		var bone: int = rig.get_bone_parent(leg.upper)
		while bone >= 0:
			if not chain.has(bone): chain[bone] = _tracks(out,player,rig,bone)
			bone = rig.get_bone_parent(bone)
	var path := str(player.get_node(player.root_node).get_path_to(rig))+":"
	for leg in legs:
		for part in ["upper","lower","foot"]:
			if leg[part] < 0: continue
			for kind in [Animation.TYPE_ROTATION_3D,Animation.TYPE_POSITION_3D]:
				var old := out.find_track(NodePath(path+rig.get_bone_name(leg[part])),kind)
				if old >= 0: out.remove_track(old)
	# Removing tracks renumbers the ones the body is read from.
	for bone in chain: chain[bone] = _tracks(out,player,rig,bone)
	for leg in legs:
		var keys := {}
		for part in ["upper","lower","foot"]:
			if leg[part] < 0: continue
			var name := NodePath(path+rig.get_bone_name(leg[part]))
			keys[part] = out.add_track(Animation.TYPE_ROTATION_3D)
			out.track_set_path(keys[part],name)
			if part == "upper":
				keys.shift = out.add_track(Animation.TYPE_POSITION_3D)
				out.track_set_path(keys.shift,name)
		for i in frames+1:
			var f := float(i)/frames
			var base := place*_global(out,rig,chain,rig.get_bone_parent(leg.upper),f*seconds)
			_solve(leg,rig,place,base,fposmod(f-leg.at,1.),duty,length,tall,func(part: String, local: Transform3D) -> void:
				out.rotation_track_insert_key(keys[part],f*seconds,local.basis.get_rotation_quaternion())
				if part == "upper": out.position_track_insert_key(keys.shift,f*seconds,local.origin))
	return out

## Where the foot is within its step: distance along the ground, height and pitch in degrees.
static func _step(p: float, duty: float, length: float, lift: float) -> Vector3:
	if p < duty:
		var u := p/duty
		return Vector3(length*(.5-u),0.,24.*smoothstep(.65,1.,u))
	var u := (p-duty)/(1.-duty)
	var slope := -length/duty*(1.-duty) # Leaves and meets the ground at its own speed.
	var z := (2*u*u*u-3*u*u+1)*-.5*length+(u*u*u-2*u*u+u)*slope+(3*u*u-2*u*u*u)*.5*length+(u*u*u-u*u)*slope
	return Vector3(z,lift*pow(sin(PI*u),1.2),(24.+14.*sin(PI*minf(1.,u*1.8)))*(1.-smoothstep(.15,.85,u)))

static func _solve(leg: Dictionary, rig: Skeleton3D, place: Transform3D, base: Transform3D, p: float, duty: float, length: float, tall: float, key: Callable) -> void:
	# A broad elephant pad rolls only slightly before the leg swings forward.
	var step := _step(p,duty,length,tall*(.095 if leg.heavy else .2))
	if leg.heavy:
		step.z *= .44
	var hip := base*rig.get_bone_rest(leg.upper).origin
	var goal: Vector3 = leg.end+Vector3(0,step.y,step.x)
	var foot := Quaternion(Vector3.RIGHT,deg_to_rad(step.z)) if leg.foot >= 0 else Quaternion.IDENTITY
	var end := goal
	var first := Quaternion.IDENTITY
	var second := Quaternion.IDENTITY
	for round in 4:
		# Roll over whichever edge of the sole is lowest.
		var last := foot if leg.foot >= 0 else second if leg.lower >= 0 else first
		var low := INF
		for point: Vector3 in leg.points:
			var arm: Vector3 = last*(point-leg.end)
			if arm.y < low:
				low = arm.y
				end = goal+(point-leg.end)-arm
		if leg.lower < 0:
			first = Quaternion((leg.end-leg.hip).normalized(),(end-hip).normalized())
			continue
		var a: Vector3 = leg.knee-leg.hip
		var b: Vector3 = leg.end-leg.knee
		var way := end-hip
		var far := clampf(way.length(),absf(a.length()-b.length())+.01,(a.length()+b.length())*.995)
		way = way.normalized()
		var rest: Vector3 = (leg.end-leg.hip).normalized()
		var bend := (a-rest*a.dot(rest)).normalized() # The knee keeps bending the way it does at rest.
		bend = Quaternion(rest,way)*bend
		var along := (a.length_squared()+far*far-b.length_squared())/(2.*far)
		var knee := way*along+bend*sqrt(maxf(0.,a.length_squared()-along*along))
		first = Quaternion(a.normalized(),knee.normalized())
		second = Quaternion(b.normalized(),(way*far-knee).normalized())
	# A leg that is a little too short or too long slides in its socket, not on the ground.
	if leg.lower < 0:
		hip = end-first*(leg.end-leg.hip)
	else:
		hip = end-second*(leg.end-leg.knee)-first*(leg.knee-leg.hip)
	var parent := base
	for part in ["upper","lower","foot"]:
		var bone: int = leg[part]
		if bone < 0: continue
		var turn: Quaternion = {"upper":first,"lower":second,"foot":foot}[part]
		var rest := place*rig.get_bone_global_rest(bone)
		var world := Transform3D(Basis(turn)*rest.basis,hip if part == "upper" else parent*rig.get_bone_rest(bone).origin)
		var local := parent.affine_inverse()*world
		key.call(part,Transform3D(local.basis.orthonormalized(),local.origin))
		parent = world

static func _retime(source: Animation, seconds: float) -> Animation:
	var clip := source.duplicate() as Animation
	var rate := seconds/source.length
	for track in clip.get_track_count():
		var order := range(clip.track_get_key_count(track))
		if rate > 1.: order.reverse()
		for key in order: clip.track_set_key_time(track,key,source.track_get_key_time(track,key)*rate)
	clip.length = seconds
	clip.loop_mode = Animation.LOOP_LINEAR
	return clip

static func _tracks(clip: Animation, player: AnimationPlayer, rig: Skeleton3D, bone: int) -> Array:
	var name := NodePath(str(player.get_node(player.root_node).get_path_to(rig))+":"+rig.get_bone_name(bone))
	return [clip.find_track(name,Animation.TYPE_POSITION_3D),clip.find_track(name,Animation.TYPE_ROTATION_3D)]

static func _global(clip: Animation, rig: Skeleton3D, chain: Dictionary, bone: int, time: float) -> Transform3D:
	if bone < 0: return Transform3D()
	var local := rig.get_bone_rest(bone)
	var tracks: Array = chain[bone]
	if tracks[1] >= 0: local.basis = Basis(clip.rotation_track_interpolate(tracks[1],time))
	if tracks[0] >= 0: local.origin = clip.position_track_interpolate(tracks[0],time)
	return _global(clip,rig,chain,rig.get_bone_parent(bone),time)*local

## The lowest points of each leg's mesh at rest: foremost, rearmost and lowest.
static func _soles(model: Node3D, rig: Skeleton3D, place: Transform3D, legs: Array) -> Array:
	var owner := {}
	for i in legs.size():
		for name in legs[i].slice(0,3):
			if name: owner[rig.find_bone(name)] = i
	for bone in rig.get_bone_count(): # Toes and the like belong to the leg above them.
		var up := rig.get_bone_parent(bone)
		if not owner.has(bone) and owner.has(up): owner[bone] = owner[up]
	var found := []
	for leg in legs: found.append(PackedVector3Array())
	for part: MeshInstance3D in model.find_children("*","MeshInstance3D",true,false):
		if not part.skin or not part.mesh: continue
		var binds := []
		for i in part.skin.get_bind_count():
			var bone := part.skin.get_bind_bone(i)
			if bone < 0: bone = rig.find_bone(part.skin.get_bind_name(i))
			binds.append([owner.get(bone,-1),place*rig.get_bone_global_rest(bone)*part.skin.get_bind_pose(i)])
		for surface in part.mesh.get_surface_count():
			var arrays := part.mesh.surface_get_arrays(surface)
			var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			var bones: PackedInt32Array = arrays[Mesh.ARRAY_BONES]
			var weights: PackedFloat32Array = arrays[Mesh.ARRAY_WEIGHTS]
			var each := bones.size()/maxi(1,points.size())
			for i in points.size():
				var bind: Array = binds[bones[i*each]]
				if bind[0] >= 0 and weights[i*each] > .5: found[bind[0]].append(bind[1]*points[i])
	var soles := []
	for points: PackedVector3Array in found:
		var low := Vector3(0,INF,0)
		var top := -INF
		for p in points:
			if p.y < low.y: low = p
			top = maxf(top,p.y)
		var front := low
		var back := low
		for p in points:
			if p.y > low.y+(top-low.y)*.06: continue
			if p.z > front.z: front = p
			if p.z < back.z: back = p
		soles.append([front,back,low])
	return soles
