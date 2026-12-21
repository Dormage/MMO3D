extends "res://tests/test_online_boss.gd"
## Two accounts from CityFixture town. Only run with a disposable store.
func run() -> void:
	var observer := "--observer" in OS.get_cmdline_user_args()
	game=load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene=game
	await create_timer(.8).timeout
	first=game.player.network
	if not await login(first,"town"+str(int(observer))): return fail("Login")
	for i in 900:
		if first.peers.size()==1: break
		await physics_frame
	if first.peers.size()!=1: return fail("Missing peer")
	var actor=first.peers.values()[0]
	var chat=first.chat
	var dialog=chat.social
	var bag=first.state.inventory
	await create_timer(1).timeout
	if observer:
		for step in ["scythe","helmet","remove","restore"]:
			for i in 900:
				if chat.history.any(func(m): return m.text==step): break
				await physics_frame
			if not chat.history.any(func(m): return m.text==step): return fail("Missing "+step)
			var rev = bag.snapshot.rev
			if step=="remove": bag.unequip(bag.item_intent("helmet"))
			else: bag.equip(bag.item_intent("7" if step=="helmet" else "2"))
			for i in 180:
				if bag.snapshot.rev>rev: break
				await physics_frame
			if bag.snapshot.rev<=rev: return fail("Equip failed "+step+str(chat.history))
		await create_timer(2).timeout
	else:
		dialog.context(actor)
		dialog.choose(0)
		await create_timer(.8).timeout
		if not dialog.profile_id: return fail("Inspect")
		var portrait = dialog.profile_portrait
		var model = portrait.mannequin
		var weapon = dialog.profile_cells.main_hand
		var helmet = dialog.profile_cells.helmet
		var tip = root.get_node("ItemInspector")
		var attack = dialog.profile_figures["Attack power"].text
		root.grab_focus()
		await process_frame
		hover(weapon)
		await create_timer(.8).timeout
		if not tip.panel.visible or tip.item.key!="arming_sword": return fail("Initial hover "+str(tip.item))
		chat._submit("scythe")
		await create_timer(.8).timeout
		if not tip.panel.visible or tip.item.key!="scythe" or tip.item.tier!=5: return fail("Scythe tooltip "+str(tip.item))
		if model._weapon.name!="Weapon_scythe" or dialog.profile_figures["Attack power"].text==attack: return fail("Weapon model/stats")
		var baseline = dialog.profile_figures.values().map(func(label): return label.text)
		print("SCYTHE ",baseline)
		hover(helmet)
		chat._submit("helmet")
		await create_timer(1).timeout
		if not tip.panel.visible or tip.item.key!="leather_helmet" or not model.equipment.has("helmet") or dialog.profile_figures["Attack power"].text==baseline[1]: return fail("Helmet "+str(tip.item))
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("/tmp/profile-live.png")
		chat._submit("remove")
		await create_timer(.8).timeout
		if tip.panel.visible or not helmet.item.is_empty() or model.equipment.has("helmet") or dialog.profile_figures.values().map(func(label): return label.text)!=baseline: return fail("Unequip "+str([tip.item,helmet.item,model.equipment,dialog.profile_figures.values().map(func(label): return label.text)]))
		chat._submit("restore")
		await create_timer(.8).timeout
		if dialog.profile_portrait!=portrait or model._weapon.name!="Weapon_sword" or dialog.profile_figures["Attack power"].text!=attack: return fail("Restore")
		dialog.equipment_changed(dialog.profile_id)
		dialog.cancel()
		await create_timer(.5).timeout
		if dialog.visible or dialog.profile_id: return fail("Reopened")
	print("PASS live inspect ",observer)
	first.socket.close()
	unload_current_scene()
	await create_timer(.4).timeout
	quit()

func hover(cell: Control) -> void:
	var motion := InputEventMouseMotion.new()
	motion.position = cell.get_global_rect().get_center()
	motion.global_position = motion.position
	root.push_input(motion,true)
