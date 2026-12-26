extends "res://tests/test_online_boss.gd"
## CityFixture town --party, one graphical leader and four headless members.
var failures := 0

func check(ok: bool, message: String) -> void:
	if not ok:
		failures += 1
		push_error(message)

func run() -> void:
	var role := 0
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--role="): role = int(arg.trim_prefix("--role="))
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.8).timeout
	first = game.player.network
	if not await login(first,"town"+str(role)): return fail("Login")
	var chat = first.chat
	var dialog = chat.social
	if role:
		for i in 1800:
			if dialog.visible and dialog.mode=="invite": dialog.choose(0)
			if chat.history.any(func(m): return m.channel=="party" and "complete" in m.text): break
			await physics_frame
		check(chat.history.any(func(m): return m.channel=="party" and "complete" in m.text),"No completion")
	else:
		for i in 1200:
			if first.peers.size()==4: break
			await physics_frame
		if first.peers.size()!=4: return fail("Need four peers")
		await create_timer(.8).timeout
		for member in first.peers.values():
			var count = dialog.party.size()
			dialog.context(member)
			dialog.choose(4)
			for i in 300:
				if dialog.party.size()>count: break
				await physics_frame
			if dialog.party.size()<=count: return fail("Invite "+str(chat.history))
		check(dialog.party.size()==5,"Full party")
		chat._submit("/party Ready for the next encounter? Let's meet by the fountain before heading out.")
		await create_timer(.5).timeout
		check(chat.history.any(func(m): return m.channel=="party"),"Missing chat")
		var actor = first.peers.values()[0]
		game.combat.inspect_node(actor,actor.get_meta("inspect_name"),-actor.get_meta("peer_id"))
		await matrix(actor,chat,dialog)
		chat._submit("/party complete")
		await create_timer(.6).timeout
	first.socket.close()
	unload_current_scene()
	await create_timer(.4).timeout
	print("PARTY_UI ",role," failures=",failures)
	quit(int(failures>0))

func populate_effects() -> void:
	var skills = game.combat.skills
	for key in skills.definitions:
		if skills.buffs.size()>=12: break
		var row: Dictionary = skills.definitions[key]
		if not row.has("icon") or not row.has("target") or row.has("cooldown_ms"): continue
		var state := {"count":2,"tier":1,"time":15.0,"absorbed":0}
		skills.buffs[key] = state
		skills.debuffs[key] = state

func matrix(actor,chat,dialog) -> void:
	var hud = game.combat.hud
	var controls = root.get_node("Controls")
	root.mode = Window.MODE_WINDOWED
	await create_timer(.4).timeout
	# Wait for the shared portrait viewport to photograph the entire party.
	for i in 120:
		if not hud.portraits.busy and hud.portraits.photos.has_all(dialog.party):
			break
		await process_frame
	var members = first.peers.values()
	members.append(game.player)
	for member in members:
		var title = member.get_meta("inspect_name","")
		var photo = hud.portraits.photos.get(title,{})
		check(photo.get("look")==member.look and photo.get("gear")==member.equipment,"Wrong portrait "+title)
		check(photo.get("texture") is ImageTexture,"Missing portrait "+title)
	process_frame.connect(populate_effects)
	for resolution in [Vector2i(1024,600),Vector2i(1280,720),Vector2i(1366,768),Vector2i(1440,900)]:
		root.size = resolution
		await process_frame
		await process_frame
		check(root.size==resolution,"Resolution "+str(root.size))
		for percent in range(65,126,5):
			controls.set_ui_scale(percent)
			await process_frame
			await process_frame
			await RenderingServer.frame_post_draw
			var screen := root.get_visible_rect()
			var tag := "%s %d%% " % [resolution,percent]
			check(game.combat.selection()==actor and dialog.party.size()==5,tag+"party target")
			check(hud.occupied.size()>=31,tag+"missing frames or effects "+str(hud.occupied.size()))
			for label in game.town_services.labels.values():
				if label.visible:
					for area in game.town_services._hud_regions():
						check(not label.get_global_rect().intersects(area),tag+"label overlaps "+label.text)
			var boxes: Array[Rect2] = hud.occupied.duplicate()
			for widget in [chat.panel,chat.collapse,hud.get_node("Minimap"),game.equipment_panel.dock]:
				boxes.append(widget.get_global_rect())
			for i in boxes.size():
				check(screen.encloses(boxes[i]),tag+"clipped "+str(boxes[i]))
				for j in i:
					check(not boxes[i].intersects(boxes[j]),tag+"overlap %s %s"%[boxes[i],boxes[j]])
			if resolution.x==1024 and percent==125: root.get_texture().get_image().save_png("/tmp/party-hud.png")
		dialog.context(actor,hud.target_frame().get_center())
		dialog.choose(0)
		for i in 180:
			if dialog.visible and dialog.mode=="inspect": break
			await physics_frame
		if not dialog.visible: return fail("Inspect")
		var drawer = dialog.stack.find_child("StatsDrawer",true,false)
		var tab = dialog.stack.find_child("StatsTab",true,false)
		check(drawer.visible and drawer.position.x == -292,"Left stats drawer")
		tab.pressed.emit()
		check(not drawer.visible,"Collapse stats")
		tab.pressed.emit()
		for percent in range(125,64,-5):
			controls.set_ui_scale(percent)
			await process_frame
			await process_frame
			await process_frame
			await RenderingServer.frame_post_draw
			var tag := "%s %d%% " % [resolution,percent]
			check(root.get_visible_rect().encloses(dialog.window.get_global_rect()),tag+"inspect bounds")
			check(dialog.scroll.get_global_rect().grow(1).encloses(drawer.get_global_rect()),tag+"stats clipped")
			for cell in dialog.stack.find_children("*","Button",true,false):
				check(dialog.scroll.get_global_rect().grow(1).encloses(cell.get_global_rect()),tag+"gear clipped")
			if resolution.x==1024 and percent==125: root.get_texture().get_image().save_png("/tmp/party-profile.png")
		dialog.cancel()
		print("CHECKED ",resolution)
	process_frame.disconnect(populate_effects)
