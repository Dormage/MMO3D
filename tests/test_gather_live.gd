extends "res://tests/test_online_boss.gd"
## Two clients against RoadEncounter --gather. Second client uses --observer.
func run() -> void:
	var state := root.get_node("RegionState")
	state.select_by_id("island")
	game=load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene=game
	await create_timer(.8).timeout
	first=game.player.network
	var slot := int(OS.get_cmdline_user_args().has("--observer"))
	if not await login(first,"road_player"+str(slot)):
		return fail("Login")
	var kind := "ore" if slot else "wood"
	var tool := "pickaxe" if slot else "woodcutting_axe"
	var field = game.combat.gathering
	var bag = state.inventory
	var chosen := 0
	var sent := false
	var attempted := false
	var removed := false
	var hp := {}
	var visits := {}
	var swings := {}
	var claimed := false
	for i in 4200:
		await physics_frame
		if (not attempted and first.peers.is_empty()) or bag.snapshot.is_empty():
			continue
		if not sent and field.active.size()==20:
			for id in bag.snapshot.slots:
				if bag.snapshot.slots[id].key==tool:
					bag.equip(bag.item_intent(id))
					sent=true
					break
		if sent and not attempted and game.player.equipment.get("main_hand",[""])[0]==tool:
			var best := INF
			for n in field.active.values():
				var d: float = game.player.global_position.distance_to(n.model.global_position)
				if n.kind==kind and d<best:
					best=d
					chosen=n.id
			if chosen:
				print("GATHER start ",kind," ",chosen," ",best)
				first.gather(chosen)
				attempted=true
		for n in field.active.values():
			if n.worker:
				visits[n.kind]=true
				var actor = game.combat._hero(first,n.worker)
				if actor and actor._attacking and actor.get_anim_name()==("MineOre" if n.kind=="ore" else "ChopWood"):
					swings[n.kind]=true
			if hp.get(n.id,10)!=n.hp:
				if hp.get(n.id,10)!=n.hp+1:
					return fail("Unexpected HP loss")
				print("GATHER hit ",n.id," ",n.hp)
			hp[n.id]=n.hp
		if chosen and not field.active.has(chosen):
			removed=true
			if not claimed and not bag.nearby.is_empty():
				bag.collect()
				claimed=true
		if removed and claimed and visits.size()==2 and swings.size()==2 and field.active.size()==20:
			for item in bag.snapshot.slots.values():
				if item.key==("ore" if slot else "wood_log"):
					print("GATHER_OK ",item," ",swings)
					first.socket.close()
					unload_current_scene()
					await create_timer(.4).timeout
					quit()
					return
	fail("Gather timeout "+str([chosen,removed,claimed,swings,visits,field.active.size()]))
