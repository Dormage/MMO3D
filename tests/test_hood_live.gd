extends "res://tests/test_inspect_live.gd"
## Run via tests/hood_live.py. Files are only barriers between steps. All gear
## changes go through the inventory UI and both clients must see them live.
const HOOD := preload("res://assets/models/player/leather_hood.res")
const ICON := preload("res://assets/ui/equipment/leather_helmet.png")
const Catalog := preload("res://scripts/item_catalog.gd")
const STEPS := [0,1,2,3,4,5,6,0,6,1,0]
var folder := OS.get_environment("HOOD_TEST")
var observer := "--observer" in OS.get_cmdline_user_args()


func until(ready: Callable) -> bool:
	var deadline := Time.get_ticks_msec()+22000
	while not ready.call():
		if Time.get_ticks_msec()>deadline: return false
		await process_frame
	return true


func model_error(actor, tier: int) -> String:
	var expected := ["leather_helmet",tier] if tier else []
	if actor.equipment.get("helmet",[]) != expected: return "loadout"
	# The default hairstyle shares the original body mesh until first wear.
	if actor._sk.get_node("Body").has_meta("original") or tier:
		var hair = actor._sk.get_node_or_null("Hair")
		if not hair or hair.visible != (tier==0): return "hair"
	var parts: Array = actor._sk.get_children().filter(func(n): return n.get_meta("gear_slot","")=="helmet")
	if parts.size()!=int(tier>0): return "attachment count"
	if not tier: return ""
	if parts[0].bone_name!="Head": return "joint"
	var part: MeshInstance3D = parts[0].get_child(0)
	if part.mesh.get_surface_count()!=HOOD.get_surface_count(): return "surfaces"
	for i in HOOD.get_surface_count():
		if part.mesh.surface_get_arrays(i)[Mesh.ARRAY_VERTEX]!=HOOD.surface_get_arrays(i)[Mesh.ARRAY_VERTEX]:
			return "geometry"
	var color: Color = Catalog.COLORS[tier-1]
	if part.mesh.surface_get_material(3).emission!=color: return "clasp"
	var overlay := part.material_overlay as ShaderMaterial
	if (overlay!=null)!=(tier>=2): return "aura"
	if overlay and (overlay.get_shader_parameter("tint")!=color or overlay.get_shader_parameter("tier")!=tier):
		return "aura tier"
	if part.has_node("Aureole")!=(tier>=4): return "halo"
	if part.has_node("Stardust")!=(tier>=5): return "sparks"
	return ""


func icon_ok(view, tier: int) -> bool:
	if not tier: return not view.art.visible and view.art.texture==null and view.rim.get_shader_parameter("state")==0
	var color: Color = Catalog.COLORS[tier-1]
	return (view.art.is_visible_in_tree() and view.art.texture==ICON and view.frame.texture==view.FRAMES[tier-1]
			and view.shine.get_shader_parameter("tier")==tier and view.shine.get_shader_parameter("tint")==color
			and view.rim.get_shader_parameter("tint")==color)


func run() -> void:
	if folder.is_empty(): return fail("Use tests/hood_live.py")
	if DisplayServer.get_name()!="headless":
		root.mode=Window.MODE_WINDOWED
		await process_frame
		root.size=Vector2i(1280,720)
		root.position=Vector2i(20+int(observer)*1320,100)
		await process_frame
	game=load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene=game
	await create_timer(.8).timeout
	first=game.player.network
	if not await login(first,"HoodScout"+str(int(observer))): return fail("Login")
	if not await until(func(): return first.peers.size()==1): return fail("Missing peer")
	var actor=first.peers.values()[0] if observer else game.player
	var dialog=first.chat.social
	var panel=game.equipment_panel
	# Headless games omit the owner UI. Mount the same panel and use its
	# normal inventory signals so CI exercises the same equip path.
	if not observer and DisplayServer.get_name()=="headless":
		panel=load("res://scripts/inventory_panel.gd").new()
		panel.player=game.player
		game.add_child(panel)
	var bag=first.state.inventory
	if observer:
		dialog.context(actor)
		dialog.choose(0)
		if not await until(func(): return dialog.profile_id!=0): return fail("Inspect")
	else:
		if not await until(func(): return bag.snapshot.slots.has("6")): return fail("Missing items")
		panel._toggle()
	var cell=dialog.profile_cells.helmet if observer else panel.cells.helmet
	var portrait=dialog.profile_portrait if observer else panel.portrait
	var figures=dialog.profile_figures if observer else panel.figures
	var base_attack := int(figures["Attack power"].text)
	var role := "observer" if observer else "owner"
	var graphical := DisplayServer.get_name()!="headless"
	var tip=root.get_node("ItemInspector")
	await create_timer(.5).timeout
	if graphical and observer and "--hover" in OS.get_cmdline_user_args():
		root.grab_focus()
		await process_frame
		hover(cell)
	for index in STEPS.size():
		var tier: int=STEPS[index]
		if not observer and index:
			if not await until(func(): return FileAccess.file_exists(folder.path_join("seen%d"%(index-1)))):
				return fail("Inspector did not acknowledge step %d"%index)
			var slot: String="helmet"
			if tier:
				for id in bag.snapshot.slots:
					var item: Dictionary=bag.snapshot.slots[id]
					if item.key=="leather_helmet" and item.tier==tier: slot=id
				if slot=="helmet": return fail("Missing hood tier %d"%tier)
			panel.activate(slot)
		if not await until(func(): return cell.item.get("tier",0)==tier and actor.equipment.get("helmet",["",0])[1]==tier):
			return fail("Step %d timeout: %s %s"%[index,cell.item,actor.equipment])
		if not cell.is_visible_in_tree() or not portrait.is_visible_in_tree(): return fail("Window closed")
		if not icon_ok(cell.view,tier): return fail("Wrong icon or frame T%d"%tier)
		if tier and not bag.catalog.title(cell.item).ends_with("Leather Hood"): return fail("Title")
		var bonus := int(bag.catalog.row(cell.item).stats.attack_power) if tier else 0
		if int(figures["Attack power"].text)!=base_attack+bonus: return fail("Stale attack power")
		if not observer:
			var in_bag := 0
			for id in panel.cells:
				var entry=panel.cells[id]
				if id.is_valid_int() and entry.item.get("key")=="leather_helmet":
					if entry.item.tier==tier or not icon_ok(entry.view,entry.item.tier):
						return fail("Stale bag slot "+id)
					in_bag+=1
			if in_bag!=6-int(tier>0): return fail("Wrong bag count")
		for model in [actor,portrait.mannequin]:
			var issue := model_error(model,tier)
			if issue: return fail("%s T%d: %s on %s"%[role,tier,issue,model])
		if cell.get_meta("inspect_item")!=cell.item: return fail("Stale hover data")
		await create_timer(.55).timeout
		if graphical:
			if observer and "--hover" in OS.get_cmdline_user_args():
				# The desktop can move focus to the wearer during startup.
				# Require a focused, stationary hover before accepting a result.
				for attempt in 5:
					if not root.has_focus(): root.grab_focus()
					if root.gui_get_hovered_control()!=cell: hover(cell)
					await create_timer(.7).timeout
					if root.has_focus() and root.gui_get_hovered_control()==cell: break
				if not root.has_focus() or root.gui_get_hovered_control()!=cell:
					return fail("Could not focus the inspection slot")
				if tip.panel.visible!=(tier>0) or tip.item.get("tier",0)!=tier:
					return fail("Stationary hover T%d: %s"%[tier,tip.item])
				if tier and not icon_ok(tip.badge,tier): return fail("Tooltip badge")
				print("HOOD hover OK ",tier)
			elif not observer:
				var photos=game.combat.hud.portraits.photos
				if not await until(func(): return photos.get("Amber",{}).get("gear",{})==actor.equipment):
					return fail("Stale HUD portrait: "+str(photos))
			else:
				hover(portrait)
				await process_frame
			await RenderingServer.frame_post_draw
			var path := folder.path_join("%s-%02d-t%d.png"%[role,index,tier])
			if root.get_texture().get_image().save_png(path)!=OK: return fail("Screenshot")
		print("HOOD ",role," step ",index," tier ",tier," OK")
		if observer:
			FileAccess.open(folder.path_join("seen%d"%index),FileAccess.WRITE).close()
	if not observer and not await until(func(): return FileAccess.file_exists(folder.path_join("seen%d"%(STEPS.size()-1)))):
		return fail("Missing final acknowledgement")
	first.socket.close()
	unload_current_scene()
	await create_timer(.4).timeout
	print("HOOD PASS ",role)
	quit()
