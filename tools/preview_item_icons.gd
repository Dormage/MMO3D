extends SceneTree
## Graphical preview in an offline temporary bag. See docs/item-icons/README.md.
const Catalog := preload("res://scripts/item_catalog.gd")
const Icon := preload("res://scripts/item_icon.gd")
const RpgStyle := preload("res://scripts/rpg_skin.gd")
const Goods := preload("res://scripts/town_goods.gd")
const OUTPUT := "res://_runtime/item-icons/"
const SIZE := Vector2i(1600,900)

func _initialize() -> void:
	run.call_deferred()

func _label(parent:Control, value:String, rect:Rect2, px:int, color:Color, center:=false) -> void:
	var label := Label.new()
	label.text = value
	label.position = rect.position
	label.size = rect.size
	label.add_theme_font_size_override("font_size",px)
	label.add_theme_color_override("font_color",color)
	if px>=20:
		label.add_theme_font_override("font",RpgStyle.font())
	if center:
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	parent.add_child(label)

func _gallery(catalog:RefCounted, items:Array) -> CanvasLayer:
	var layer := CanvasLayer.new()
	layer.layer = 120
	root.add_child(layer)
	var shade := ColorRect.new()
	shade.color = Color("0d0a11ab")
	shade.size = SIZE
	layer.add_child(shade)
	var board := Panel.new()
	board.position = Vector2(102,24)
	board.size = Vector2(1396,852)
	layer.add_child(board)
	RpgStyle.frame(board)
	RpgStyle.surface(board,RpgStyle.Surface.LEATHER,Rect2(32,91,1332,687))
	_label(board,"Item collection",Rect2(57,25,850,57),32,RpgStyle.GOLD)
	_label(board,"M M O B P G",Rect2(1178,25,178,57),19,RpgStyle.MUTED,true)
	for i in items.size():
		var icon := Icon.new()
		icon.position = Vector2(60+(i%12)*108,105+floori(i/12.)*96)
		icon.size = Vector2.ONE*84
		board.add_child(icon)
		icon.display(catalog.icon(items[i]),items[i])
	_label(board,"%d items     /     Equipment shown across all six rarities. Materials show their usual grade."%items.size(),Rect2(62,780,1290,46),17,RpgStyle.MUTED)
	return layer

func _populate(panel:Node, items:Array) -> void:
	# Presentation data only. Do not send inventory commands or write a save.
	var slots:Dictionary = panel.client.snapshot.slots
	for slot in slots.keys():
		if str(slot).is_valid_int():
			slots.erase(slot)
	# Sample the entire catalog in a single bag.
	for index in Catalog.CAPACITY:
		var item:Dictionary = items[floori(float(index)*items.size()/Catalog.CAPACITY)].duplicate()
		item.uid = 1000+index
		if Catalog.MATERIALS.has(item.key):
			item.count = index+1
		slots[str(index)] = item
	panel._toggle()

func run() -> void:
	var args := OS.get_cmdline_user_args()
	if DisplayServer.get_name()=="headless" or "--temporary-bag" not in args or "--online" in args:
		push_error("Use graphical Godot with -- --region=island --temporary-bag")
		quit(1)
		return
	var capture := "--capture" in args
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUTPUT+"frames"))
	var game:Node = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	while not game.links_ready or not game.equipment_panel:
		await process_frame
	root.mode = Window.MODE_WINDOWED
	root.content_scale_mode = Window.CONTENT_SCALE_MODE_VIEWPORT
	root.content_scale_factor = 1.
	root.content_scale_size = SIZE
	root.size = SIZE
	var panel = game.equipment_panel
	var catalog = panel.client.catalog
	var items := []
	var briefs := FileAccess.open("res://docs/item-icons/art-briefs.csv",FileAccess.READ)
	briefs.get_csv_line()
	while not briefs.eof_reached():
		var key := briefs.get_csv_line()[0]
		if key.is_empty():
			continue
		var tier := Goods.grade(key) if Catalog.MATERIALS.has(key) else 1+items.size()%6
		items.append({"key":key,"tier":tier,"count":1})
	if items.size()!=catalog.rows.size():
		push_error("Run the item icon audit before rendering")
		quit(1)
		return
	_populate(panel,items)
	if game.cursor_overlay:
		game.cursor_overlay.hide()
	for i in 35:
		await process_frame
	var board := _gallery(catalog,items)
	for i in (270 if capture else 2):
		board.visible = i<(150 if capture else 1)
		await RenderingServer.frame_post_draw
		var frame := root.get_texture().get_image()
		var err := OK
		if i==(45 if capture else 0):
			err = frame.save_png(OUTPUT+"collection.png")
		if i==(195 if capture else 1):
			err = frame.save_png(OUTPUT+"inventory.png")
		if capture and err==OK:
			err = frame.save_jpg(OUTPUT+"frames/%04d.jpg"%i,.97)
		if err!=OK:
			push_error("Could not save frame %d (%s)"%[i,error_string(err)])
			quit(1)
			return
		await process_frame
	board.queue_free()
	for audio in root.find_children("*","AudioStreamPlayer3D",true,false)+root.find_children("*","AudioStreamPlayer",true,false):
		audio.stop()
	unload_current_scene()
	for i in 30:
		await process_frame
		OS.delay_msec(12)
	quit()
