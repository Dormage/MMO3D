extends CanvasLayer
@onready var bindings := get_node("/root/Controls")

const COLORS := {"local":Color.WHITE,"whisper":Color("ff93cb"),"world":Color("eacb99"),"party":Color("77baff"),"trade":Color("ffc35e"),"system":Color("ff9486")}
var social := preload("res://scripts/social_dialog.gd").new()
var net: Node
var panel := PanelContainer.new()
var log_view := RichTextLabel.new()
var entry := LineEdit.new()
var tabs := {}
var channel := "local"
var recipient := ""
var account_address := true
var muted := {}
var history: Array = []
var bubbles := {}
var handles := {}

func _ready() -> void:
	bindings.bindings_changed.connect(func(): entry.placeholder_text = bindings.label(KEY_ENTER)+" to chat  ·  /"+channel)
	layer = 8
	add_child(panel)
	var overlay := CanvasLayer.new()
	overlay.layer = 115
	add_child(overlay)
	social.chat = self
	overlay.add_child(social)
	panel.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	panel.add_theme_stylebox_override("panel",preload("res://scripts/rpg_skin.gd").box(Color("000000af"),Color("ad845580"),5))
	var column := VBoxContainer.new()
	panel.add_child(column)
	var bar := HBoxContainer.new()
	column.add_child(bar)
	for key in ["local","whisper","world","party","trade"]:
		var button := Button.new()
		tabs[key] = button
		bar.add_child(button)
		button.flat = true
		button.focus_mode = Control.FOCUS_NONE
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		button.add_theme_font_size_override("font_size",14)
		button.tooltip_text = "Click to speak • Right-click to mute or unmute"
		button.pressed.connect(_choose.bind(key,true))
		button.gui_input.connect(_toggle.bind(key))
	column.add_child(log_view)
	log_view.size_flags_vertical = Control.SIZE_EXPAND_FILL
	log_view.scroll_following = true
	log_view.selection_enabled = true
	log_view.add_theme_font_size_override("normal_font_size",15)
	column.add_child(entry)
	entry.max_length = 276
	entry.text_submitted.connect(_submit)
	entry.focus_entered.connect(func(): entry.add_to_group("rpg_modal"))
	entry.focus_exited.connect(func(): entry.remove_from_group("rpg_modal"))
	get_viewport().size_changed.connect(_layout)
	_layout()
	_choose(channel,false)
	_print({"channel":"system","text":"All channels, including whispers, are logged by the server."})

func show_history() -> void:
	for item in history:
		_print(item)

func _layout() -> void:
	var size := get_viewport().get_visible_rect().size
	var width := clampf(size.x*.31,320,460)
	var bottom := 102 if size.x*.5-width < 260 else 16
	panel.size = Vector2(width,clampf(size.y*.24,156,244))
	panel.position = Vector2(14,size.y-panel.size.y-bottom)

func _toggle(event: InputEvent, key: String) -> void:
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT:
		var join := muted.has(key)
		if net._send(0x0601,(("join " if join else "leave ")+key).to_utf8_buffer()):
			if join:
				muted.erase(key)
			else:
				muted[key] = true
			_style()

func _style() -> void:
	for key in tabs:
		var tab: Button = tabs[key]
		tab.text = ("× " if muted.has(key) else "› " if channel==key else "")+("Global" if key=="world" else key.capitalize())
		tab.add_theme_color_override("font_color",Color.GRAY if muted.has(key) else COLORS[key])
	entry.add_theme_color_override("font_color",COLORS[channel])
	entry.placeholder_text = bindings.label(KEY_ENTER)+" to chat  ·  /"+channel

func _choose(key: String, focus: bool) -> void:
	channel = key
	entry.text = ("@" if account_address else "")+recipient+(" " if recipient else "") if key=="whisper" else ""
	_style()
	if focus:
		entry.grab_focus()
	entry.caret_column = entry.text.length()

func target(id: int) -> void:
	if handles.has(id):
		account_address = true
		recipient = handles[id]
		_choose("whisper",false)

func _input(event: InputEvent) -> void:
	if not visible or not net.self_id:
		return
	if event is InputEventMouseButton and event.pressed and entry.has_focus() and not panel.get_global_rect().has_point(event.position):
		entry.release_focus()
	if not event is InputEventKey or not event.pressed or event.echo:
		return
	if entry.has_focus():
		if event.keycode == KEY_ESCAPE:
			entry.release_focus()
			get_viewport().set_input_as_handled()
		return
	if get_tree().has_group("rpg_modal") or get_viewport().gui_get_focus_owner() is LineEdit:
		return
	if event.keycode in [bindings.key(KEY_ENTER),bindings.key(KEY_KP_ENTER),bindings.key(KEY_SLASH)]:
		_choose("local",false)
		entry.grab_focus()
		if event.keycode == bindings.key(KEY_SLASH):
			entry.text = "/"
		entry.caret_column = entry.text.length()
		get_viewport().set_input_as_handled()

func _submit(line: String) -> void:
	var text := line.strip_edges()
	var key := channel
	if text.begins_with("/"):
		key = text.get_slice(" ",0).substr(1).to_lower()
		text = text.substr(key.length()+1).strip_edges()
		if key=="leaveparty":
			net.send_json(0x0603,{"action":"leave"})
			_choose("local",false)
			entry.release_focus()
			return
		if key=="global": key="world"
		if key == "wisper":
			key = "whisper"
		if not tabs.has(key):
			notice("Use /local, /global, /party, /leaveparty, /trade or /whisper name")
			return
		if not text:
			_choose(key,true)
			return
	if key=="whisper":
		var who := text.get_slice(" ",0)
		if who.trim_prefix("@").is_empty():
			notice("Use /whisper @username message")
			return
		account_address = who.begins_with("@")
		recipient = who.trim_prefix("@")
		text = text.substr(who.length()).strip_edges()
		if not text:
			_choose(key,true)
			return
	if text.length()>=2 and text.begins_with('"') and text.ends_with('"'):
		text = text.substr(1,text.length()-2).strip_edges()
	if text:
		if muted.has(key):
			notice("Right-click "+("Global" if key=="world" else key.capitalize())+" to unmute.")
			return
		var prefix := ("@" if account_address else "")+recipient+" " if key=="whisper" else ""
		if not net._send(0x0601,(key+" "+prefix+text).to_utf8_buffer()):
			notice("Disconnected. Message not sent.")
			return
	_choose(key,false)
	entry.release_focus()

func notice(text: String) -> void:
	receive({"channel":"system","text":text})

func receive(item: Dictionary) -> void:
	history.append(item)
	if history.size()>150:
		history.pop_front()
		log_view.remove_paragraph(0)
	_print(item)
	if item.channel=="local":
		var id := int(item.id)
		var actor: Node3D = net.player if id==net.self_id else net.peers.get(id)
		if is_instance_valid(actor):
			_bubble(actor,item.text)

func _print(item: Dictionary) -> void:
	var prefix: String = "Global" if item.channel=="world" else item.channel.capitalize()
	if item.channel=="whisper":
		prefix = "To @"+item.recipient if int(item.id)==net.self_id else "From @"+item.sender
	elif item.channel!="system":
		prefix += " @"+item.sender
	log_view.push_color(COLORS[item.channel])
	log_view.add_text("["+prefix+"] "+item.text+"\n")
	log_view.pop()

func _bubble(actor: Node3D, text: String) -> void:
	var label := Label.new()
	if bubbles.has(actor):
		bubbles[actor].queue_free()
	bubbles[actor] = label
	add_child(label)
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.custom_minimum_size.x = clampf(text.length()*9+28,78,280)
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.add_theme_stylebox_override("normal",preload("res://scripts/rpg_skin.gd").box(Color("130e0de8"),Color("b59768"),5))
	label.text = text
	var tween := label.create_tween()
	tween.tween_interval(clampf(text.length()*.065,3.5,10))
	tween.tween_property(label,"modulate:a",0.0,.4)
	tween.tween_callback(func():
		bubbles.erase(actor)
		label.queue_free())

func _process(_delta: float) -> void:
	var camera := get_viewport().get_camera_3d()
	for actor in bubbles.keys():
		var label: Label = bubbles[actor]
		if not is_instance_valid(actor):
			label.queue_free()
			bubbles.erase(actor)
			continue
		var head: Vector3 = actor.global_position+Vector3.UP*2.35
		label.visible = camera != null and not camera.is_position_behind(head)
		if label.visible:
			label.position = camera.unproject_position(head)-Vector2(label.size.x*.5,label.size.y+16)
