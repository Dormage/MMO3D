extends SceneTree
## Hover cards for items, skills and effects. Needs a window:
##   godot --path . --script tests/test_effect_cards.gd -- --region=island --temporary-bag
## SHOTS=folder also saves pictures, WINDOW=900x560 tries another size, and
## --texts lists what every skill and effect says.
const AbilityText := preload("res://scripts/ability_text.gd")
var failures := 0
var tip: CanvasLayer

func _initialize() -> void:
	_run.call_deferred()

func _check(ok: bool, label: String) -> void:
	if not ok:
		push_error(label)
		failures += 1

func _shot(label: String) -> void:
	var folder := OS.get_environment("SHOTS")
	if folder:
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(folder+"/"+label+".png")

func _move(at: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.position = at
	event.global_position = at
	root.push_input(event,true)
	for i in 3:
		await process_frame

## Shows an item card as if the pointer had rested on `spot`.
func _inspect(owner: Node, item: Dictionary, spot: Rect2) -> void:
	tip.anchor = spot
	tip._track(owner,item)
	tip.since -= 501
	tip._track(owner,item)

func _run() -> void:
	root.mode = Window.MODE_WINDOWED
	var wanted := OS.get_environment("WINDOW").split_floats("x",false)
	root.size = Vector2i(int(wanted[0]),int(wanted[1])) if wanted.size() == 2 else Vector2i(1280,720)
	root.content_scale_size = root.size
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 300:
		await physics_frame
		if game.equipment_panel:
			break
	for i in 60:
		await physics_frame
	var panel = game.equipment_panel
	var client = panel.client
	var hud = game.combat.hud
	tip = root.get_node("ItemInspector")
	# Without this the real pointer would close the cards again.
	tip.set_process(false)
	var book: Dictionary = game.combat.skills.definitions

	_check(AbilityText.references(["rend_t1"],book)==["guard_cut","torn_guard"],"Rend explains both guards")
	_check("counter_strike" in AbilityText.references(["round_bash_t3"],book),"Shield bash explains Counter Strike")
	_check("extended_reach" in AbilityText.references(["auto_attack_trident_t3"],book),"Trident explains Extended Reach")
	_check("flow" in AbilityText.references(["flurry_t3"],book) and "poison" in AbilityText.format("flurry_t3",book),"Newest description wins")
	_check("wall_slow" in AbilityText.references(["tower_wall_t3"],book),"Names in plain descriptions are found")
	_check("Lowers [color=#ffb787]3 defense" in AbilityText.format("guard_cut",book),"No double negative")
	if "--texts" in OS.get_cmdline_user_args():
		for key in book:
			print("TEXT ",key," | ",AbilityText.format(key,book)," | ",AbilityText.references([key],book))
	for key in book:
		for id in AbilityText.references([key],book):
			var row: Dictionary = book.get(id,AbilityText.EXTRA.get(id,{}))
			_check(row.get("name","")!="" and row.get("description","")!="" and row.get("icon","")!="","%s: %s has a card"%[key,id])

	# The hotbar.
	await _move(hud._hotbar_origin()+Vector2(104,32))
	_check(hud.tooltip.visible and hud.tooltip.get_child_count()==3,"Weapon skill and its two effects")
	_check(hud.tooltip.get_global_rect().end.y<=hud._hotbar_origin().y,"Cards stay above the hotbar")
	await _shot("hotbar")
	var worn: Array = game.combat.skills.actions.duplicate()
	for i in 7:
		game.combat.skills.actions[i] = ["auto_attack_longsword_t3","dstaff_entangling_roots_t3","round_bash_t3",
			"phelmet_iron_will_t3","plate_chestplate_guardian_t3","pants_haste_t3","shoes_blink_t3"][i]
	for i in 7:
		await _move(hud._hotbar_origin()+Vector2(35+70*i,32))
		_check(root.get_visible_rect().encloses(hud.tooltip.get_global_rect()),"Hotbar card %d fits"%i)
		await _shot("hotbar_%d"%i)
	game.combat.skills.actions = worn
	await _move(hud._hotbar_origin()+Vector2(35+70*4,32))
	_check(hud.tooltip.visible and hud.tooltip.get_child_count()==1,"Empty slot says what to equip")
	await _shot("hotbar_empty")
	game.combat.skills.buffs["blood_rush"] = {"time":5.,"count":1,"tick":1.,"tier":1}
	hud.queue_redraw()
	await _move(Vector2(hud.size.x-406+19,18+19 if hud.size.x>=1160 else 271))
	_check(hud.hover_key=="blood_rush" and hud.tooltip.get_child_count()==2,"Active effect and the one it causes")
	await _shot("buff")
	game.combat.skills.buffs.erase("blood_rush")

	# Item cards.
	for id in client.snapshot.slots.keys():
		if "amulet" in client.snapshot.slots[id].key:
			panel.activate(id)
			break
	await _move(Vector2(3,400))
	panel._toggle()
	await process_frame
	var neck = panel.cells.neck
	_inspect(neck,neck.get_meta("inspect_item"),neck.get_global_rect())
	_check(tip.panel.visible,"Amulet card")
	await _shot("amulet")
	for spot in [panel.cells["0"],panel.cells["34"],neck]:
		for id in client.catalog.rows:
			for tier in client.catalog.rows[id].tiers:
				_inspect(spot,{"key":id,"tier":int(tier),"count":1},spot.get_global_rect())
				var screen: Rect2 = root.get_visible_rect()
				var label := "%s T%s"%[id,tier]
				_check(tip.panel.visible and screen.encloses(tip.panel.get_global_rect()),label+" fits")
				if tip.effects.visible:
					_check(screen.encloses(tip.effects.get_global_rect()),label+" effects fit")
					_check(not tip.effects.get_global_rect().intersects(tip.panel.get_global_rect()),label+" cards do not overlap")
				if client.catalog.rows[id].slot=="neck":
					var row: Dictionary = client.catalog.row({"key":id,"tier":int(tier)})
					_check(preload("res://scripts/accessory_passives.gd").summary(row,int(tier))!="",label+" says what it does")
	for sample in [["longsword","0"],["mace","34"],["druid_staff","0"],["trident","0"],["round_shield","34"]]:
		if client.catalog.rows.has(sample[0]):
			var cell = panel.cells[sample[1]]
			_inspect(cell,{"key":sample[0],"tier":3,"count":1},cell.get_global_rect())
			await process_frame
			await _shot("item_"+sample[0])
	tip._track(hud,{"key":"sunward_amulet","tier":3})
	_check(tip.panel.visible,"The amulet beside the buffs shows its card at once")
	tip._track(null,{})
	_check(not tip.panel.visible and not tip.effects.visible,"Cards close together")
	print("EFFECT_CARDS failures=",failures)
	root.get_node("GameAudio").shutdown(1 if failures else 0)
