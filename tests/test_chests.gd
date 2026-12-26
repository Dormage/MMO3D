extends SceneTree
## Treasure chest data, clips, states and loot reveal, without a server.
##   godot --headless --path . --script tests/test_chests.gd
const Chest := preload("res://scripts/treasure_chest.gd")
var failures := 0


func _initialize() -> void:
	run.call_deferred()


func check(ok: bool, what: String) -> void:
	if not ok:
		failures += 1
		push_error(what)


func run() -> void:
	var world := Node3D.new()
	root.add_child(world)
	var stream = load("res://scripts/monster_stream.gd").new()
	var entries := {}
	for i in 6:
		entries[i+1] = {"species":"chest_t%d" % (i+1),"point":Vector3(i*6,0,0),"target":0}
	stream.frames.append({"tick":0,"entries":entries})
	stream.render(world,5.,.01)
	check(stream.actors.size()==6,"All six tiers stream in")
	var combat: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/combat/monsters.json"))
	for tier in range(1,7):
		var actor: PopulationActor = stream.actors[tier]
		var chest: Node3D = actor.chest
		var title := "Chest tier %d" % tier
		check(actor.display_name==title and combat[actor.species].name==title,title+" is named alike everywhere")
		check(combat[actor.species].radius==actor.body_radius,title+" has one radius")
		for folder in ["res://assets/ui/portraits/","res://backend_v2/admin/monsters/"]:
			check(FileAccess.file_exists(folder+actor.species+".webp"),title+" portrait")
		check(FileAccess.file_exists("res://art/chests/%s.blend" % actor.species),title+" source")
		check(actor._player.current_animation=="Idle" and actor.targetable(),title+" starts closed")
		actor.display_motion(actor.position,1,.1)
		check(actor._player.current_animation=="Idle",title+" stands still")
		# The effects and the baked clip must agree on the moment the lid flies.
		var skeleton: Skeleton3D = actor._model.find_children("*","Skeleton3D",true,false)[0]
		var lid := skeleton.find_bone("Lid")
		var shut := skeleton.get_bone_global_pose(lid).basis.y
		actor.kill()
		chest.set_process(false)
		check(chest.opening and not actor.targetable(),title+" opens once")
		var swing := func(time: float) -> float:
			chest.sample(time)
			skeleton.force_update_all_bone_transforms()
			return rad_to_deg(skeleton.get_bone_global_pose(lid).basis.y.angle_to(shut))
		check(swing.call(chest.burst_at()-.02)<16.,title+" holds until the burst")
		check(swing.call(chest.burst_at()+.2)>90.,title+" flies open on the burst")
		check(absf(swing.call(chest.burst_at()+3.)-106.)<6. and actor._player.current_animation=="Opened",title+" rests open")
		check((chest.sheen!=null)==(tier>1) and (chest.sigil!=null)==(tier>2),title+" tier dressing")
	# Loot stays hidden until the lid is up, then lands clear of the chest.
	var actor: PopulationActor = stream.actors[4]
	actor.chest.age = 0.
	actor.chest.burst_done = false
	actor.chest.set_process(true)
	var marker := StaticBody3D.new()
	world.add_child(marker)
	marker.global_position = actor.global_position
	Chest.present(marker)
	check(not marker.visible and marker.collision_layer==0,"Loot waits for the lid")
	while actor.chest.age<actor.chest.burst_at()+1.:
		await process_frame
	check(marker.visible and marker.collision_layer==1<<19,"Loot is shown after the burst")
	check(marker.global_position.distance_to(actor.global_position)>.6,"Loot lands beside the chest")
	# A late snapshot joins part way through; the chest then folds away.
	var late: PopulationActor = stream.actors[6]
	late.chest.age = late.chest.burst_at()+Chest.REST-.05
	late.chest.set_process(true)
	await create_timer(.4).timeout
	check(not is_instance_valid(late),"An opened chest leaves the world")
	# Loot that belongs to no chest is untouched.
	var other := StaticBody3D.new()
	world.add_child(other)
	other.global_position = Vector3(500,0,0)
	Chest.present(other)
	check(other.visible,"Ordinary loot appears at once")
	print("CHESTS_OK" if failures==0 else "CHESTS_FAILED %d" % failures)
	quit(mini(failures,1))
