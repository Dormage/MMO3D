extends SceneTree
## Exercise every network rig, then use the real local encounter and pack AI.
func _initialize() -> void:
	run.call_deferred()

var failures := 0

func check(ok: bool, message: String) -> void:
	if not ok:
		failures += 1
		push_error(message)

func run() -> void:
	var total := 0
	for region in ["ruins2","wetlands","desert","island","graveyard","sobioor"]:
		var data = JSON.parse_string(FileAccess.get_file_as_string("res://data/%s_monsters.json"%region))
		for row in (data.actors if data is Dictionary else data):
			var actor := PopulationActor.new()
			actor.configure(row)
			actor.add_to_group("island_enemies")
			root.add_child(actor)
			actor.set_physics_process(false)
			var animation := actor._player
			actor.display_motion(Vector3.RIGHT*.032,1,.016)
			var stride := animation.current_animation
			animation.advance(.18)
			var phase := animation.current_animation_position
			for i in 6:
				actor.display_motion(Vector3.RIGHT*.032,1,.016)
			actor.display_motion(Vector3.RIGHT*.032+Vector3.FORWARD*.032,1,.016)
			check(stride in [actor._clips.walk,actor._clips.run] and animation.current_animation==stride and phase>0 and animation.current_animation_position>=phase,"Stride restarted "+row.key)
			actor.display_motion(actor.position,0,.2)
			check(animation.current_animation==actor._clips.idle,"Failed to stop "+row.key)
			actor.free()
			total+=1
	print("STRIDE rigs=",total," failures=",failures)
	root.get_node("RegionState").select_by_id("ruins2")
	var game=load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene=game
	for i in 120: await physics_frame
	var fight = game.combat
	var hound: PopulationActor = get_nodes_in_group("island_enemies").filter(func(a):return a.species=="gloomfang").front()
	game.debug_teleport(hound.global_position+Vector3(5,0,0))
	fight.target=hound
	fight._ambushed=true
	fight._enemy_turn(.016,5,false)
	fight._pack_turn(.016,game.player.global_position)
	var pack=fight._pack.duplicate()
	check(pack.size()==3,"Missing pack")
	var before := hound.velocity
	var timer: float=fight._retaliation
	for i in 20:
		fight.move_requested()
	check(hound.engaged and hound.velocity==before and before.length()>0 and fight.target==hound,"Click stopped lead hound")
	check(fight._pack==pack and fight._retaliation==timer,"Pack or cooldown reset")
	fight._windup=.38
	fight.move_requested()
	check(fight._windup==.38,"Click broke enemy cast")
	fight.cancel()
	check(not hound.engaged and fight._pack.is_empty(),"Full disengage failed")
	for audio in root.find_children("*","AudioStreamPlayer",true,false):
		audio.stop()
	unload_current_scene()
	# Fixed-fps tests can outrun the audio mixer on teardown.
	var until := Time.get_ticks_msec()+350
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	print("PURSUIT failures=",failures)
	quit(1 if failures else 0)
