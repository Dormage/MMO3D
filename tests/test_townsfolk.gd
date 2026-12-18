extends SceneTree
const Cast = preload("res://scripts/townsfolk.gd")
func _initialize():
	run.call_deferred()

func run():
	var roster = JSON.parse_string(FileAccess.get_file_as_string(Cast.ROSTER))
	for key in roster:
		var actor := Cast.create(key)
		root.add_child(actor)
		var player: AnimationPlayer = actor.find_child("AnimationPlayer",true,false)
		var arm: Node3D = actor.find_child("Greeting*",true,false)
		if key == "fenn":
			var wings := actor.find_children("DewWing*", "Node3D", true, false)
			var body := actor.find_child("Doublet*", true, false) as Node3D
			player.advance(.01)
			var height := body.position.y
			for wing in wings:
				var first: Quaternion = wing.quaternion
				player.advance(.125)
				if first.angle_to(wing.quaternion)<.1:
					fail_flight()
					return
			if wings.size()!=2 or absf(height-body.position.y)<.02:
				fail_flight()
				return
			player.stop()
		for clip in ["Idle","Wave","Talk"]:
			Cast.gesture(actor,clip)
			player.advance(.05)
			var start := arm.quaternion
			player.advance(player.current_animation_length*.33)
			if start.angle_to(arm.quaternion)<.015:
				push_error(key+" static "+clip)
				quit(1)
				return
			player.advance(player.current_animation_length)
			player.advance(.05)
			if player.current_animation!="Idle":
				push_error(key+" failed to resume idle")
				quit(1)
				return
		print(key," OK")
		actor.free()
	quit()

func fail_flight() -> void:
	push_error("Missing fairy wing motion or hover")
	quit(1)
