extends SceneTree
## godot --headless --path . --fixed-fps 60 --script tests/test_back_carry.gd -- --temporary-bag
class Network extends Node:
	var arena := {"active":false}
	var peers := {}
	var safe_zones := {
		"region":"town", "radius":3., "rings":[Vector2(12.,0.)],
		"zones":[PackedVector2Array([Vector2(-2,-2),Vector2(2,-2),Vector2(2,2),Vector2(-2,2)])]
	}

var failures := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	if not ok:
		failures += 1
		push_error(message)

func hero() -> CharacterBody3D:
	var actor = load("res://player.tscn").instantiate()
	actor.preview_only = true
	root.add_child(actor)
	return actor

# Only read the animated bones inside skeleton_updated. Godot restores
# the unmodified pose before the next process frame.
func verify_mounts(peer: CharacterBody3D) -> void:
	var sk: Skeleton3D = peer._sk
	var chest := sk.global_transform * sk.get_bone_global_pose(sk.find_bone("Spine2"))
	var holder: Node3D = peer._bow_holder if peer._is_bow else peer._holder
	for item: Node3D in [holder,peer._shield_holder]:
		if item.visible:
			var local := chest.affine_inverse() * item.global_transform
			check(local.is_equal_approx(item._mount) and local.origin.z < -.15,item.design+" detached from spine")
			check(item.get_child_count()==1,item.design+" duplicate item")
			if item == peer._shield_holder:
				check(is_zero_approx(local.origin.x),item.design+" off the spine centerline")
				check(is_zero_approx(local.basis.y.x),item.design+" tilted sideways")

func run() -> void:
	var net := Network.new()
	net.safe_zones.region = root.get_node("RegionState").current_id()
	var combat = load("res://scripts/online_combat.gd").new()
	var me := hero()
	var peer := hero()
	net.peers[7] = peer
	combat.player = me
	root.add_child(combat.challenge)
	var frame := {"duel":false,"opponent":7}
	combat.pvp = true
	combat._sync_stances(net,frame)
	await process_frame
	await process_frame
	check(me.carry.progress == 0. and peer.carry.progress == 1.,"Peer in town must use their own zone")
	var count := 0
	var shields := ["round_shield","aspis","kite_shield","tower_shield"]
	for row in peer.LOADOUTS:
		var key: String = row.weapon.trim_prefix("weapon_")
		if row.id == "sword_shield":
			continue
		var gear := {}
		if key:
			gear.main_hand = [key,6]
		if peer.Gear.can_shield(key):
			gear.off_hand = [shields[count%4],5]
		for back in ["cape","relic_black_dragon",""]:
			if back:
				gear.back = [back,6]
			else:
				gear.erase("back")
			peer.apply_inventory(gear)
			peer._pivot.rotation.y += .37
			peer._sk.skeleton_updated.connect(verify_mounts.bind(peer),CONNECT_ONE_SHOT)
			await peer._sk.skeleton_updated
			if key:
				check(peer._weapon.has_meta("aura_ends"),key+" missing glow")
			check(peer.carry.progress == 1.,key+" stow lost on equip")
		count += 1
	peer.apply_inventory({"main_hand":["scythe",6],"off_hand":["round_shield",5],"back":["relic_black_dragon",6]})
	var weapon: Node3D = peer._weapon
	peer._ap.play("Walk",0.)
	peer.position.x = 14.99
	combat._sync_stances(net,frame)
	check(peer.carry.safe,"Portal ring boundary")
	peer.position.x = 15.01
	combat._sync_stances(net,frame)
	for i in 12: await process_frame
	var during: float = peer.carry.progress
	check(during > 0. and during < 1.,"Draw should take several frames")
	peer.position.x = 0.
	combat.pvp = false
	combat._sync_stances(net,frame)
	for i in 3: await process_frame
	check(peer.carry.progress > during and peer.carry.progress < 1.,"Reversal snapped")
	for i in 50: await process_frame
	check(me.carry.weapon == 1. and peer.carry.shield == 1.,"Safe zone recovery")
	frame.duel = true
	combat._sync_stances(net,frame)
	for i in 8: await process_frame
	peer.play_attack("",0.,true)
	await process_frame
	check(peer.carry.progress == 0. and peer._attacking,"Attack delayed by draw")
	check(weapon == peer._weapon,"Equipment recreated by draw")
	for i in 35: await process_frame
	check(me.carry.progress == 0.,"Duel should draw both players")
	frame.duel = false
	net.arena.active = true
	combat._sync_stances(net,frame)
	check(not peer.carry.safe and not me.carry.safe,"Arena stowed weapons")
	combat.challenge.free()
	combat.duel_label.free()
	combat.gathering.sparks.free()
	combat.gathering.free()
	combat.free()
	net.free()
	print("BACK_CARRY loadouts=",count," failures=",failures)
	quit(int(failures > 0))
