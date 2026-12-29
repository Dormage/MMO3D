extends SceneTree
## --headless --script tests/test_creature_stride.gd
## The feet of every walking monster keep still on the ground at its own speed.
const Gait := preload("res://scripts/creature_gait.gd")
var failures := 0
func _initialize() -> void: run.call_deferred()
func run() -> void:
	var rows := {}
	for region in ["cave2","town","island","desert","graveyard","wetlands","ruins2","sobioor"]:
		var data = JSON.parse_string(FileAccess.get_file_as_string("res://data/%s_monsters.json"%region))
		for row in (data.actors if data is Dictionary else data): rows[row.key]=row
	for species in Gait.LEGS:
		if not rows.has(species): failures+=1; push_error("No monster called "+species); continue
		var a := PopulationActor.new(); a.configure(rows[species]); a.add_to_group("server_monsters")
		var t := Time.get_ticks_usec(); root.add_child(a); var load_ms := (Time.get_ticks_usec()-t)/1000.
		a.set_physics_process(false)
		var rig: Skeleton3D = a._model.find_children("*","Skeleton3D",true,false)[0]
		var inv := a.global_transform.affine_inverse()
		var place := inv*rig.global_transform
		t = Time.get_ticks_usec(); var soles: Array = Gait._soles(a._model,rig,place,Gait.LEGS[species].legs); var ms := (Time.get_ticks_usec()-t)/1000.
		var line := "%-18s load %4.0fms soles %3.0fms"%[species,load_ms,ms]
		for speed in [Gait.pace(species)[0],Gait.pace(species)[1]]:
			a.position=Vector3.ZERO
			var last := []; var slide := 0.; var n := 0; var worst := 0.; var sink := 0.; var shift := 0.
			for i in 300:
				a.display_motion(a.position+Vector3.BACK*speed/60.,0,1./60.); a._player.advance(1./60.); rig.force_update_all_bone_transforms()
				var now := []
				for k in soles.size():
					var row: Array = Gait.LEGS[species].legs[k]
					var b := rig.find_bone(row[2] if row[2] else row[1] if row[1] else row[0])
					var m := rig.global_transform*rig.get_bone_global_pose(b)*(place*rig.get_bone_global_rest(b)).affine_inverse()
					var up := rig.find_bone(row[0])
					if i>90: shift=maxf(shift,(rig.global_transform.basis*(rig.get_bone_pose_position(up)-rig.get_bone_rest(up).origin)).length())
					for q in soles[k]: now.append([m*q,q.y])
				if i>90:
					for k in now.size():
						sink=minf(sink,now[k][0].y-now[k][1])
						if now[k][0].y<now[k][1]+.01 and last[k][0].y<last[k][1]+.01:
							var d: float=Vector2(now[k][0].x-last[k][0].x,now[k][0].z-last[k][0].z).length()*60.
							slide+=d; n+=1; worst=maxf(worst,d)
				last=now
			if n<60 or slide/maxi(n,1)>speed*.25 or sink < -.04*float(rows[species].height) or absf(a._player.speed_scale-1.)>.05:
				failures+=1
				push_error("Feet slide: %s at %.1f m/s"%[species,speed])
			line+=" | %s v%.1f T%.2f slide %.2f/%.2f sink %.3f socket %.2f"%[a._player.current_animation.get_file(),speed,a._player.current_animation_length,slide/maxi(n,1),worst,sink,shift]
		print(line)
		a.free()
	print("CREATURE_STRIDE failures=",failures)
	quit(1 if failures else 0)
