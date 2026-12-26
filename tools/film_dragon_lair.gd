extends SceneTree
## Stage the actual server-driven visuals offline. Run Godot with
## --fixed-fps 30 --resolution 1920x1080 --script tools/film_dragon_lair.gd
## -- --region=dragon_lair --temporary-bag --frames=/path/to/empty/directory
## --proof samples each camera setup. --from-shot=9 resumes at the flight cut.

const DragonRupture := preload("res://scripts/dragon_rupture.gd")
const FPS := 30
const LAIR := "res://data/dragon_lair_monsters.json"
const SPELLS := {
	"call_brood": [175,0.0], "nullfire": [130,13.0], "rend": [70,10.0],
	"wingstorm": [460,13.0], "cataclysm": [175,10.0],
	"breath": [130,5.0], "nova": [175,4.0],
}
# Frame count, focus actor, cast, camera travel and look-at in actor space.
const SHOTS := [
	[90,0,"",Vector3(10,11,30),Vector3(-1,5,21),Vector3(0,5,0)],
	[99,0,"call_brood",Vector3(-10,6.6,15.2),Vector3(2,5,23),Vector3(0,5.25,1)],
	[72,3,"",Vector3(-3.2,1.3,4.6),Vector3(2.6,1.65,5.3),Vector3(0,1.05,0)],
	[87,3,"breath",Vector3(3,5,10.5),Vector3(-3.2,7,10.2),Vector3(0,.84,.9)],
	[94,1,"nova",Vector3(-2,1.35,3.8),Vector3(2.9,4.1,7.3),Vector3(0,1.1,.12)],
	[94,2,"nova",Vector3(2.6,1.4,3.3),Vector3(-3.1,4.1,6.5),Vector3(0,1.04,.28)],
	[94,3,"nova",Vector3(-1.3,1.26,3.75),Vector3(3,4.1,6.85),Vector3(0,1.04,.1)],
	[56,0,"rend",Vector3(-13,6.8,15),Vector3(-12,5.2,14),Vector3(0,5.25,3)],
	[86,0,"nullfire",Vector3(14,7,11),Vector3(6,13,17),Vector3(0,4.1,5)],
	[177,0,"wingstorm",Vector3(-11,5.8,19.5),Vector3(9,12.4,22),Vector3(0,4,0)],
	[99,0,"cataclysm",Vector3(10,7,17),Vector3(-2,18,22),Vector3(0,4.6,0)],
	[44,0,"",Vector3(2,4.9,16),Vector3(-2,5,18),Vector3(0,5.6,3)],
	[228,0,"death",Vector3(-11,6.8,18),Vector3(11,10,18),Vector3(0,3.8,0)],
]
var game
var actors: Array[PopulationActor] = []
var output: String
var proof := false
var first_shot := 0

func _initialize():
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--frames="):
			output = arg.trim_prefix("--frames=")
		if arg.begins_with("--from-shot="):
			first_shot = int(arg.trim_prefix("--from-shot="))
		if arg == "--proof":
			proof = true
	run.call_deferred()

func run():
	if output.is_empty() or DirAccess.make_dir_recursive_absolute(output)!=OK:
		push_error("Specify a writable --frames= directory")
		quit(1)
		return
	seed(1047)
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	while not game.links_ready:
		await process_frame
	var lair = get_first_node_in_group("dragon_lair_scenery")
	game._enter_free_camera()
	game.camera.fov = 49.
	for canvas in root.find_children("*","CanvasLayer",true,false):
		if canvas.layer>0:
			canvas.hide()
	for label in root.find_children("*","Label3D",true,false):
		label.hide()
	game.player.hide()
	lair.dragon_node.hide()
	var marks = [Vector3(0,0,-6),Vector3(-5,0,4),Vector3(5,0,4),Vector3(0,0,5.6)]
	for entry in JSON.parse_string(FileAccess.get_file_as_string(LAIR)).actors:
		var actor = PopulationActor.new()
		actor.configure(entry)
		actor.add_to_group("server_monsters")
		actor.add_to_group("island_enemies")
		actor.position = marks[actors.size()]
		game.add_child(actor)
		actor.set_physics_process(false)
		actor._player.advance(.27*actors.size())
		actors.append(actor)
	var offset := 0
	for k in SHOTS.size():
		var shot: Array = SHOTS[k]
		var count: int = shot[0]
		if k < first_shot:
			offset += count
			continue
		var center: Vector3 = actors[shot[1]].position
		for i in actors.size():
			actors[i].visible = i==0 or k in [2,3] or (k in [4,5,6] and shot[1]==i)
		var spell: String = shot[2]
		for j in count:
			if proof and j not in [0,20,32,40,53,64,77,103,124,141,155,182,count-1]:
				continue
			var u := float(j)/(count-1)
			var time := (j-5)*100./FPS
			if k==11 and j in [5,24]:
				actors[0].flinch.strike(Vector3.RIGHT,1.)
			if spell=="death":
				if j==0:
					actors[0].dragon_fx.begin_death()
				actors[0].dragon_fx.sample_death(u)
			elif not spell.is_empty() and time >= 0:
				if k==3:
					for i in range(1,4):
						cast(i,offset,time,spell,[-.14,.14,0.][i-1])
				else:
					cast(shot[1],offset,time,spell,0.)
			if k == 1 and time >= 175:
				for i in range(1,4):
					actors[i].visible = true
					actors[i].scale = Vector3.ONE*maxf(.001,smoothstep(175.,219.,time))
			var focus: Vector3 = center+shot[5]
			var cam: Vector3 = center+shot[3].lerp(shot[4],u)
			if k==7 and j>=24:
				# Cut across the arena as the tail snaps past the rear camera.
				cam = center+Vector3(-13,6,-14).lerp(Vector3(-5,4,-18),u)
				focus = center+Vector3(-3,2.4,-5)
			if k==9:
				var flying := smoothstep(.08,.38,u)*(1.-smoothstep(.54,.81,u))
				focus.y += 5.85*flying
				cam.y += 1.8*flying
				cam.z += 2.4*flying
			if spell=="death":
				focus.y += 1.65*(1.-smoothstep(.2,.6,u))-1.4*smoothstep(.55,.72,u)
			game.debug_free_pose(cam,focus)
			await RenderingServer.frame_post_draw
			var img := root.get_texture().get_image()
			if img.save_jpg(output.path_join("%04d.jpg"%(offset+j)),.97)!=OK:
				quit(1)
				return
			await process_frame
		for actor in actors:
			actor.dragon_fx.stop_raid()
			if proof:
				for node in actor.dragon_fx.get_children():
					if node is DragonRupture:
						node.queue_free()
			actor.scale = Vector3.ONE
			actor.rotation.y = 0.
		offset += count
		print("SHOT ",k," ",spell," frames ",offset)
	for audio in root.find_children("*","AudioStreamPlayer",true,false):
		audio.stop()
	unload_current_scene()
	await create_timer(.5).timeout
	quit()

func cast(index: int, start: int, time: float, key: String, yaw: float):
	var tick := start*100./FPS
	actors[index].dragon_fx.sample_raid(tick+time, {
		"start":tick,"end":tick+SPELLS[key][0],"key":key,"reach":SPELLS[key][1],"yaw":yaw})
