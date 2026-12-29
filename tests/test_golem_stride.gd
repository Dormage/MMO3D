extends SceneTree
## --headless --script tests/test_golem_stride.gd
## Planted feet must not slide, whatever speed the golem moves at: slowed, normal or sped up.
var failures := 0
func _initialize() -> void: run.call_deferred()
func run() -> void:
	for row in JSON.parse_string(FileAccess.get_file_as_string("res://data/island_monsters.json")).actors:
		if not row.key.begins_with("golem"): continue
		var a := PopulationActor.new()
		a.configure(row); a.add_to_group("server_monsters"); root.add_child(a)
		a.set_physics_process(false)
		var rig: Skeleton3D = a._model.find_children("*","Skeleton3D",true,false)[0]
		for speed in [.6,1.3,1.5,2.08,3.]:
			a.position = Vector3.ZERO
			var last := {}; var slide := 0.; var planted := 0; var worst := 0.; var sink := 0.; var air := 0
			for i in 360:
				a.display_motion(a.position+Vector3.BACK*speed/60.,0,1./60.)
				a._player.advance(1./60.)
				rig.force_update_all_bone_transforms()
				if i<120: continue
				var any := false
				for side in [".L",".R"]:
					var pose := rig.global_transform*rig.get_bone_global_pose(rig.find_bone("Boot"+side))
					var rest := rig.global_transform*rig.get_bone_global_rest(rig.find_bone("Boot"+side))
					var now := {}
					for z in [.57*.7,-.3*.7]:
						now[z] = pose*(rest.affine_inverse()*(rest.origin+Vector3(0,-.253*.7,z)))
					for z in now:
						sink = minf(sink,now[z].y)
						if now[z].y<.02:
							any = true
							if last.has(side) and last[side][z].y<.02:
								var d: float = Vector2(now[z].x-last[side][z].x,now[z].z-last[side][z].z).length()*60.
								slide += d; planted += 1; worst = maxf(worst,d)
					last[side] = now
				if not any: air += 1
			print(row.key," %.2f m/s %s rate %.2f slide avg %.2f worst %.2f m/s, below ground %.3f, airborne %d%%"%[speed,a._player.current_animation,a._player.speed_scale,slide/maxi(planted,1),worst,sink,air*100/240])
			if slide/maxi(planted,1) > .1 or sink < -.02 or planted < 60:
				failures += 1
				push_error("Feet slide: "+row.key)
		a.free()
	print("GOLEM_STRIDE failures=",failures)
	quit(1 if failures else 0)
