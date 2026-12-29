extends "res://tests/test_player_menu_live.gd"
## Two independent clients. Only the walker sends movement. Neither test
## client sets the stance or injects positions or combat frames.
func equipped(actor: CharacterBody3D) -> bool:
	return actor.weapon_key() == "trident" and actor.equipment.has("off_hand")

func attached(actor: CharacterBody3D, safe: bool) -> bool:
	var sk: Skeleton3D = actor._sk
	var spine := sk.global_transform * sk.get_bone_global_pose(sk.find_bone("Spine2"))
	for holder in [actor._holder,actor._shield_holder]:
		if not holder.visible: return false
		if safe:
			if not holder.global_transform.is_equal_approx(spine*holder._mount): return false
		else:
			var hand: Vector3 = holder.bone_world_transform()*holder.PALM
			var grip: Vector3 = holder.global_position
			if holder == actor._shield_holder: grip += holder.global_basis.z*.065
			if hand.distance_to(grip) > .001: return false
	return true

func run() -> void:
	folder = option("folder")
	if not await enter(): return fail("Could not enter")
	if not await until(func(): return net.peers.size()==1 and not net.safe_zones.is_empty(),900):
		return fail("Missing peer or safe layout")
	var walker := option("hero") == "Walker"
	var peer: CharacterBody3D = net.peers.values()[0]
	var moving: CharacterBody3D = game.player if walker else peer
	var waiting: CharacterBody3D = peer if walker else game.player
	if walker:
		var bag: Node = root.get_node("RegionState").inventory
		tell("ready",str(net.self_id))
		if not await until(func(): return bag.snapshot.slots.values().any(func(it): return it.key=="round_shield")):
			return fail("Missing equipment")
		for key in ["trident","round_shield"]:
			for slot in bag.snapshot.slots.keys():
				if bag.snapshot.slots[slot].key == key:
					bag.equip(bag.item_intent(slot))
					if await bag.remote.completed != "": return fail("Equip failed "+key)
					break
	if not await until(func(): return equipped(moving)): return fail("Loadout did not replicate")
	var initial := moving.global_position
	print("START ",initial," ",net.safe_zones)
	for step in 3:
		var safe := step != 1
		var goal := initial if safe else Vector3(4.25,initial.y,6.25)
		if walker and step:
			net.move_to(goal)
		var animated := false
		var arrived := false
		for i in 600:
			await physics_frame
			if not is_instance_valid(peer): return fail("Peer left during crossing")
			var phase: float = moving.carry.progress
			if phase > 0. and phase < 1.: animated = true
			if waiting.carry.initialized and not waiting.carry.safe:
				return fail("Idle player drew the walker's weapon")
			if moving.global_position.distance_to(goal) < .55 and moving.carry.initialized and phase == float(safe) and waiting.carry.progress == 1.:
				arrived = true
				break
		print("STANCE ",step," pos=",moving.global_position," animated=",animated," progress=",moving.carry.progress," pvp=",game.combat.pvp)
		if not arrived or (step and not animated) or game.combat.pvp != (walker and not safe):
			return fail("Incorrect stance or zone at step "+str(step))
		await moving._sk.skeleton_updated
		if not attached(moving,safe): return fail("Wrong attachment at step "+str(step))
		var latch := str(step)+option("hero")
		tell(latch)
		var other := str(step)+("Watcher" if walker else "Walker")
		if not await until(func(): return told(other)): return fail("Missing "+other)
	print("STANCE PASS ",option("hero"))
	net.set_physics_process(false)
	net.socket.close()
	root.get_node("GameAudio").shutdown()
	quit()
