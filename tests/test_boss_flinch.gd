extends SceneTree
## --headless --fixed-fps 60 --script tests/test_boss_flinch.gd
class Network extends Node:
	var self_id := 1
	var peers := {}
	var monsters := {"actors":{}}

class Numbers extends Control:
	func number(_p:Vector3, _amount:int, _own:bool, _style := {}) -> void:
		pass

var failures := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	if not ok:
		push_error(message)
		failures += 1

func run() -> void:
	var net := Network.new()
	var combat = load("res://scripts/online_combat.gd").new()
	combat.hud = Numbers.new()
	combat.player = CharacterBody3D.new()
	root.add_child(combat.player)
	root.add_child(combat.challenge)
	combat.camera = Camera3D.new()
	root.add_child(combat.camera)
	for species in ["azure_dragon","rimefang","orivane","kharoz","ossivar","veyl","vorrakh","prismarch"]:
		var boss := PopulationActor.new()
		boss.configure({"key":species,"glb":"res://assets/models/monsters/"+species+".glb"})
		boss.add_to_group("server_monsters")
		root.add_child(boss)
		boss.set_physics_process(false)
		net.monsters.actors[3] = boss
		combat.target = boss
		combat._windup = .8
		boss.combat_pose("nova",2.,true)
		boss._player.advance(.15)
		boss._player.seek(.55,true)
		var rig := boss.flinch.get_skeleton()
		var marker := rig.find_bone({"orivane":"Sickle1","kharoz":"Muzzle","ossivar":"Mask","veyl":"Head","vorrakh":"Cranium","prismarch":"Crown"}.get(species,"Breath"))
		var points: Array[Vector3] = []
		rig.skeleton_updated.connect(func(): points.append(rig.get_bone_global_pose(marker).origin))
		await process_frame
		var rest := rig.get_bone_global_pose(marker).origin
		combat._event(net,["hit",2,3,"sword",0])
		check(not boss.flinch.active,"Blocked hit triggered flinch")
		combat._event(net,["hit",2,3,"sword",8])
		var flare := 0.
		if species=="ossivar":
			check(boss.flinch.eyes.size()==2,"Missing eye material or aura")
			for mat in boss.flinch.eyes:
				check(mat.get_shader_parameter("blink")==-1.,"No blink on damage")
		for i in 28:
			await process_frame
			for mat in boss.flinch.eyes:
				flare = maxf(flare,mat.get_shader_parameter("blink"))
		if species=="ossivar":
			check(flare>.8,"No eye flash")
			for mat in boss.flinch.eyes:
				check(mat.get_shader_parameter("blink")==0.,"Eyes stayed lit after recoil")
		var peak := 0.
		for point in points:
			peak = maxf(peak,point.distance_to(rest))
		print("FLINCH ",species," movement=",peak," samples=",points.size())
		check(peak>.21 and not boss.flinch.active and points[-1].distance_to(rest)<.001, "Recoil missing or stuck on "+species)
		check(boss._player.current_animation==boss._clips.nova and absf(boss._player.current_animation_position-.55)<.001, "Reaction interrupted cast")
		check(boss.position==Vector3.ZERO, "Reaction displaced actor")
		combat._hit(3)
		check(boss.flinch.active,"Offline attack did not react during windup")
		boss.kill()
		check(not boss.flinch.active, "Death did not cancel reaction")
		boss.free()
	var roster: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/combat/monsters.json"))
	var tested := 0
	for species in roster:
		if species in ["azure_dragon","rimefang","orivane","kharoz","ossivar","veyl","vorrakh","prismarch"]:
			continue
		var mob := PopulationActor.new()
		var entry: Dictionary = roster[species]
		var row := {"key":species,"glb":entry.glb,"height":entry.height,"health":entry.health}
		if entry.element:
			row.element = entry.element
		mob.configure(row)
		mob.add_to_group("server_monsters")
		root.add_child(mob)
		mob.set_physics_process(false)
		if species in PopulationActor.Strike.WILDLIFE or species.begins_with("chest_"):
			# Chests never react. Wildlife keeps its hit clip and only gains the push.
			check((mob.flinch==null)==species.begins_with("chest_"),"Wrong reaction for "+species)
			mob.free()
			continue
		net.monsters.actors[3] = mob
		combat.target = mob
		check(mob.flinch!=null,"Missing reaction for "+species)
		if not mob.flinch:
			mob.free()
			continue
		mob._player.advance(.1)
		mob._player.pause()
		var rig := mob.flinch.get_skeleton()
		var index := mob.flinch.anchors[0]
		var points: Array[Vector3] = []
		rig.skeleton_updated.connect(func(): points.append(rig.get_bone_global_pose(index).origin))
		await process_frame
		var rest := rig.get_bone_global_pose(index).origin
		combat._event(net,["hit",2,3,"sword",0])
		check(not mob.flinch.active,"Blocked hit "+species)
		combat._event(net,["hit",2,3,"sword",8])
		for i in 25:
			await process_frame
		var peak := 0.
		for point in points:
			peak = maxf(peak,point.distance_to(rest))
		check(peak>.001 and not mob.flinch.active and points[-1].distance_to(rest)<.001,"Bad recoil "+species)
		check(mob.position==Vector3.ZERO,"Actor moved "+species)
		combat._hit(1)
		check(mob.flinch.active,"Missing offline recoil "+species)
		print("RECOIL ",species," ",rig.get_bone_name(index)," ",peak)
		tested += 1
		mob.free()
	print("ADDITIONAL_MONSTERS ",tested)
	combat.hud.free()
	combat.challenge.free()
	combat.duel_label.free()
	# This harness never enters the tree with combat, so these normally
	# parented effects never received _ready().
	combat.gathering.sparks.free()
	combat.feel.fx.free()
	combat.feel.clang.free()
	combat.gathering.free()
	combat.free()
	net.free()
	print("BOSS_FLINCH failures=",failures)
	quit(int(failures>0))
