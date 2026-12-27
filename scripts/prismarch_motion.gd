extends RefCounted
## Bake local tracks once per rig. Contact is at 1.2s in both clips.
static func install(player:AnimationPlayer,rig:Skeleton3D) -> void:
	var library := AnimationLibrary.new()
	var path := player.get_node(player.root_node).get_path_to(rig)
	for take in ["Cross","Slam","Walk","Run"]:
		var moving: bool = take in ["Walk","Run"]
		var clip := Animation.new()
		clip.length = (1.4 if take=="Walk" else .8) if moving else 1.8
		var tracks := {}
		for i in rig.get_bone_count():
			var bone := String(rig.get_bone_name(i))
			var track := clip.add_track(Animation.TYPE_ROTATION_3D)
			clip.track_set_path(track,NodePath(str(path)+":"+bone))
			tracks[bone] = track
		var root := clip.add_track(Animation.TYPE_POSITION_3D)
		clip.track_set_path(root,NodePath(str(path)+":Pelvis"))
		for frame in range(roundi(clip.length*60.)+1):
			var t := frame/60.
			var pose := _stride(t/clip.length,take=="Run") if moving else _pose(t,take=="Slam")
			clip.position_track_insert_key(root,t,rig.get_bone_rest(rig.find_bone("Pelvis")).origin+pose.offset)
			for bone in tracks:
				var angles:Vector3 = pose.get(bone,Vector3.ZERO)
				clip.rotation_track_insert_key(tracks[bone],t,Quaternion.from_euler(angles*PI/180.))
		library.add_animation(take,clip)
	player.add_animation_library("Prism",library)

# Hold the supporting foot at constant ground speed. The other one peels
# off slowly, then overtakes the hip before dropping hard onto the ground.
static func _stride(cycle: float, run: bool) -> Dictionary:
	var step := fposmod(cycle*2.,1.)
	var swing := sin(TAU*cycle)
	var reach := .56 if run else .385
	var dip := smoothstep(.72,1.,step) + 1.-smoothstep(.0,.45,step)
	var bob := -(.21 if run else .099)-.075*dip
	var pose := {"offset":Vector3.UP*bob}
	pose.Mantle = Vector3((13. if run else 6.)+5.*dip,-12.*swing,8.*cos(TAU*cycle))
	pose.Crown = Vector3(-5.-3.*dip,9.*swing,-6.*cos(TAU*cycle))
	for side in [-1,1]:
		var suffix := ".R" if side<0 else ".L"
		var u := fposmod(cycle*2.+(1. if side<0 else 0.),2.)
		var airborne := u<1.
		var advance := smoothstep(.14,1.,pow(u,1.58)) if airborne else 2.-u
		var forward := reach*(2.*advance-1.)
		var lift := (.34 if run else .23)*smoothstep(0.,.61,u)*(1.-smoothstep(.67,1.,u))
		var h := 1.02+bob-lift
		var a := Vector2(.56,.06).length()
		var b := Vector2(.46,.06).length()
		var knee := acos(clampf((h*h+forward*forward-a*a-b*b)/(2.*a*b),-1.,1.))
		var hip := atan2(forward,h)+atan2(b*sin(knee),a+b*cos(knee))
		var thigh := rad_to_deg(atan2(.06,.56)-hip)
		var shin := rad_to_deg(knee-atan2(.06,.56)-atan2(.06,.46))
		pose["Thigh"+suffix] = Vector3(thigh,0,0)
		pose["Shin"+suffix] = Vector3(shin,0,0)
		pose["Sole"+suffix] = Vector3(-thigh-shin-84.*lift*(advance-.5),0,0)
		pose["Shoulder"+suffix] = Vector3((advance-.5)*(62. if run else 44.),0,side*(7.+4.*dip))
		pose["Bracer"+suffix] = Vector3(-16.+9.*sin(u*PI-.7),0,0)
		pose["Fist"+suffix] = Vector3(11.*sin(u*PI-1.1),side*5.,0)
	return pose

static func _pose(t:float,big:bool) -> Dictionary:
	var crouch := smoothstep(0.,.25,t)*(1.-smoothstep(.26,.64,t))
	var recover := 1.-smoothstep(1.30,1.8,t)
	# Hips go first. Shoulders hang at the top then fall through the
	# last third of the swing in a few frames. Both fists meet at 1.2.
	var drive := pow(clampf((t-.74)/.46,0.,1.),2.3)*recover
	var wind := smoothstep(.10,.82,t)*(recover-drive)
	var recoil := sin(clampf((t-1.2)/.23,0.,1.)*PI)
	var spring := sin(clampf((t-1.34)/.46,0.,1.)*TAU)*(1.-smoothstep(1.34,1.8,t))
	var bend := 18.*crouch+(5. if big else 14.)*wind+(36. if big else 25.)*drive-4.*recoil+2.*spring
	var thigh := Basis(Vector3.RIGHT,deg_to_rad(-bend))
	var shin := Basis(Vector3.RIGHT,deg_to_rad(bend*1.22))
	var upper := Vector3(0,-.56,.06)
	var lower := Vector3(0,-.46,-.06)
	var pose := {"offset":upper+lower-thigh*upper-shin*lower}
	var twist := (-7. if big else -19.)*wind+4.*recoil
	pose.Mantle = Vector3(9.*crouch+(41. if big else 25.)*drive-16.*wind-6.*recoil+2.*spring,
			twist,4.*wind-2.*spring)
	pose.Crown = Vector3(-17.*drive+11.*wind+6.*recoil,-.81*twist,-.12*twist)
	for side in [-1,1]:
		var suffix := ".R" if side<0 else ".L"
		pose["Thigh"+suffix] = Vector3(-bend,0,0)
		pose["Shin"+suffix] = Vector3(2.22*bend,0,0)
		pose["Sole"+suffix] = Vector3(-1.22*bend,0,0)
		var start:float = (.81 if big else .85)+.025*side
		var slam := pow(clampf((t-start)/(1.2-start),0.,1.),2.68)
		var load_up := smoothstep(.17+.05*side,.81+.05*side,t)*(1.-slam)*recover
		var follow := slam*recover
		if big:
			pose["Shoulder"+suffix] = Vector3(16.*crouch-163.*load_up-49.*follow-9.*recoil,side*6.*load_up,side*(7.*load_up-13.*follow))
			pose["Bracer"+suffix] = Vector3(-16.*load_up-5.*follow-6.*spring,0,0)
		else:
			# Wide hammer fists close like pincers in front of the breastplate.
			pose["Shoulder"+suffix] = Vector3(24.*load_up-63.*follow-8.*recoil,
					-side*31.*follow,side*(46.*load_up-8.*follow+6.*crouch))
			pose["Bracer"+suffix] = Vector3(-67.*load_up-12.*follow-8.*recoil,0,0)
		pose["Fist"+suffix] = Vector3(14.*load_up-12.*follow+12.*recoil+6.*spring,side*6.*load_up,0)
	return pose

# Sample the authored chain, not the last rendered frame. The same arc is
# visible after a network correction, a late join or a single long frame.
static func sweep(rig: Skeleton3D, big: bool) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for side in [-1,1]:
		var suffix := ".R" if side<0 else ".L"
		var previous: Array[Vector3] = []
		var normal := Vector3.RIGHT if big else Vector3.UP
		for i in range(50,73):
			var pose := _pose(i/60.,big)
			var joint := Transform3D(Basis.IDENTITY,pose.offset)
			for bone in ["Pelvis","Mantle","Shoulder"+suffix,"Bracer"+suffix,"Fist"+suffix]:
				var rest := rig.get_bone_rest(rig.find_bone(bone))
				var angles: Vector3 = pose.get(bone,Vector3.ZERO)
				joint *= Transform3D(Basis.from_euler(angles*PI/180.),rest.origin)
			var center := joint * Vector3(0,-.37,.28)
			var current: Array[Vector3] = [center-.58*normal,center+.58*normal]
			if i>50:
				for k in [0,1,2,2,1,3]:
					st.set_uv(Vector2((i-1+k/2)/72.,k%2))
					st.add_vertex(previous[k%2] if k<2 else current[k%2])
			previous = current
	return st.commit()
