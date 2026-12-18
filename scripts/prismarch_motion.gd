extends RefCounted
## Bake local tracks once per rig. Contact is at 1.2s in both clips.
static func install(player:AnimationPlayer,rig:Skeleton3D) -> void:
	var library := AnimationLibrary.new()
	var path := player.get_node(player.root_node).get_path_to(rig)
	for big in [false,true]:
		var clip := Animation.new()
		clip.length = 1.8
		var tracks := {}
		for i in rig.get_bone_count():
			var bone := String(rig.get_bone_name(i))
			var track := clip.add_track(Animation.TYPE_ROTATION_3D)
			clip.track_set_path(track,NodePath(str(path)+":"+bone))
			tracks[bone] = track
		var root := clip.add_track(Animation.TYPE_POSITION_3D)
		clip.track_set_path(root,NodePath(str(path)+":Pelvis"))
		for frame in 109:
			var t := frame/60.
			var pose := _pose(t,big)
			clip.position_track_insert_key(root,t,rig.get_bone_rest(rig.find_bone("Pelvis")).origin+pose.offset)
			for bone in tracks:
				var angles:Vector3 = pose.get(bone,Vector3.ZERO)
				clip.rotation_track_insert_key(tracks[bone],t,Quaternion.from_euler(angles*PI/180.))
		library.add_animation("Slam" if big else "Cross",clip)
	player.add_animation_library("Prism",library)

static func _pose(t:float,big:bool) -> Dictionary:
	# Press down before lifting the arms. The hips start the downswing
	# ahead of the elbow and the wrists stay loaded until just before contact.
	var crouch := smoothstep(0.,.26,t)*(1.-smoothstep(.26,.64,t))
	var load_up := smoothstep(.16,.76,t)*(1.-smoothstep(.89,1.19,t))
	var drive := pow(smoothstep(.87,1.2,t),2.)*(1.-smoothstep(1.30,1.8,t))
	var recoil := sin(clampf((t-1.2)/.26,0.,1.)*PI)
	var spring := sin(clampf((t-1.36)/.44,0.,1.)*TAU)*(1.-smoothstep(1.36,1.8,t))
	var bend := 16.*crouch+(3. if big else 14.)*load_up+(34. if big else 24.)*drive-4.*recoil+2.*spring
	var thigh := Basis(Vector3.RIGHT,deg_to_rad(-bend))
	var shin := Basis(Vector3.RIGHT,deg_to_rad(bend*1.22))
	# Both legs have identical Y/Z lengths. Offset the pelvis by the change
	# in the hip-to-ankle vector and counter-rotate each foot.
	var upper := Vector3(0,-.56,.06)
	var lower := Vector3(0,-.46,-.06)
	var pose := {"offset":upper+lower-thigh*upper-shin*lower}
	var twist := -5.*load_up if big else -36.*load_up+32.*drive+4.*recoil
	pose.Mantle = Vector3(8.*crouch+(31. if big else 24.)*drive-13.*load_up-4.*recoil+2.*spring,
			twist,0. if big else 7.*load_up-7.*drive)
	pose.Crown = Vector3(-10.*drive+8.*load_up+3.*recoil,-.81*twist,-.12*twist)
	for side in [-1,1]:
		var suffix := ".R" if side<0 else ".L"
		pose["Thigh"+suffix] = Vector3(-bend,0,0)
		pose["Shin"+suffix] = Vector3(2.22*bend,0,0)
		pose["Sole"+suffix] = Vector3(-1.22*bend,0,0)
		var wind := smoothstep(.18+.05*side,.80+.055*side,t)*(1.-pow(smoothstep(.89,1.2,t),2.3))
		var follow := smoothstep(1.06,1.2,t)*(1.-smoothstep(1.36,1.8,t))
		var counter := smoothstep(.035,.24,t)*(1.-smoothstep(.25,.51,t))
		if big:
			pose["Shoulder"+suffix] = Vector3(16.*counter-136.*wind-34.*drive-8.*recoil,side*6.*wind,side*(15.*wind-12.*drive))
			pose["Bracer"+suffix] = Vector3(-29.*wind-8.*follow-6.*spring,0,0)
		else:
			var lead: bool = side<0
			pose["Shoulder"+suffix] = Vector3((15. if lead else -29.)*wind-(57. if lead else -14.)*drive,
					-side*19.*drive,side*((36. if lead else 9.)*wind+4.*counter))
			pose["Bracer"+suffix] = Vector3(-52.*wind-(6. if lead else 43.)*follow-7.*recoil,0,0)
		pose["Fist"+suffix] = Vector3(14.*wind-12.*follow+12.*recoil+6.*spring,side*6.*wind,0)
	return pose

# Sample the authored chain, not the last rendered frame. The same arc is
# visible after a network correction, a late join or a single long frame.
static func sweep(rig: Skeleton3D, big: bool) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for side in ([-1,1] if big else [-1]):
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
