extends CanvasLayer
const RpgStyle := preload("res://scripts/rpg_skin.gd")
var grip := preload("res://scripts/window_handle.gd").new()
const Wire := preload("res://scripts/wire.gd")
const RpgWindow := preload("res://scripts/rpg_window.gd")
@onready var bindings := get_node("/root/Controls")

const COLORS := {"local":Color.WHITE,"whisper":Color("ff93cb"),"world":Color("eacb99"),"party":Color("77baff"),"trade":Color("ffc35e"),"guild":Color("8fe388"),"system":Color("ff9486")}
var social := preload("res://scripts/social_dialog.gd").new()
## Above every window, below item tooltips. Otherwise chat sits behind the windows.
const FRONT := 121
const BACK := 8
const PEEK := 8.0
var net: Node
var air := CanvasLayer.new()
var column := VBoxContainer.new()
var bar := HBoxContainer.new()
var held_up := false
var peek := 0.0
var panel := PanelContainer.new()
var log_view := RichTextLabel.new()
var entry := LineEdit.new()
var tabs := {}
var channel := "local"
var feed := "all"
var collapse := Button.new()
var unread := Panel.new()
var collapsed := false
var pending_whisper := false
var recipient := ""
var account_address := true
var muted := {}
var history: Array = []
var bubbles := {}
var handles := {}

func _ready() -> void:
	bindings.bindings_changed.connect(_style)
	layer = BACK
	add_child(air)
	air.layer = BACK
	# Open windows take every key and click. Chat has to hear them first, so it
	# listens from the end of the tree.
	set_process_input(false)
	var ears := Ears.new()
	ears.chat = self
	get_tree().root.add_child.call_deferred(ears)
	tree_exiting.connect(ears.queue_free)
	entry.add_to_group("chat_entry")
	add_child(panel)
	var overlay := CanvasLayer.new()
	overlay.layer = 115
	add_child(overlay)
	social.chat = self
	overlay.add_child(social)
	panel.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	panel.add_theme_stylebox_override("panel",RpgStyle.box(Color("1d0d07ce"),Color("ad845580"),5))
	panel.add_child(column)
	column.add_child(bar)
	add_child(collapse)
	RpgStyle.gild(collapse,false,3,3)
	collapse.focus_mode = Control.FOCUS_NONE
	collapse.size = Vector2(32,30)
	collapse.pressed.connect(func(): _collapse(not collapsed))
	collapse.add_child(unread)
	unread.mouse_filter = Control.MOUSE_FILTER_IGNORE
	unread.position = Vector2(22,-3)
	unread.size = Vector2(11,11)
	var dot := StyleBoxFlat.new()
	dot.bg_color = Color("ff3349")
	dot.set_corner_radius_all(6)
	unread.add_theme_stylebox_override("panel",dot)
	for key in ["all","local","whisper","world","party","guild","trade"]:
		var button := Button.new()
		tabs[key] = button
		bar.add_child(button)
		RpgStyle.gild(button,false,3,3)
		button.focus_mode = Control.FOCUS_NONE
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		button.add_theme_font_size_override("font_size",14)
		button.tooltip_text = "Click to speak • Right-click to mute or unmute"
		if key == "all":
			button.tooltip_text = "Show all channels and keep the current reply channel"
			button.pressed.connect(_all)
		else:
			button.pressed.connect(_choose.bind(key,true))
			button.gui_input.connect(_toggle.bind(key))
	guild_tab(false)
	bar.add_child(grip)
	grip.attach(panel,"chat","",true)
	grip.custom_minimum_size.x = 16
	grip.tooltip_text = "Move chat"
	grip.moved.connect(_move_arrow)
	_collapse(collapsed)
	column.add_child(log_view)
	log_view.size_flags_vertical = Control.SIZE_EXPAND_FILL
	log_view.scroll_following = true
	log_view.selection_enabled = true
	log_view.meta_clicked.connect(_link)
	log_view.add_theme_font_size_override("normal_font_size",15)
	column.add_child(entry)
	RpgStyle.field(entry)
	entry.max_length = 276
	entry.text_submitted.connect(_submit)
	entry.focus_entered.connect(func():
		entry.add_to_group("rpg_modal")
		_lift())
	entry.focus_exited.connect(func():
		entry.remove_from_group("rpg_modal")
		_lift())
	get_viewport().size_changed.connect(_layout)
	_layout()
	_choose(channel,false,true)

func covers(point: Vector2) -> bool:
	return visible and (collapse.get_global_rect().has_point(point) or (panel.visible and panel.get_global_rect().has_point(point)))

## Only members see the guild channel.
func guild_tab(shown: bool) -> void:
	tabs.guild.visible = shown
	if not shown and channel=="guild":
		_choose("local",false)

func _collapse(value: bool) -> void:
	collapsed = value
	panel.visible = not value
	collapse.text = "▲" if value else "▼"
	collapse.tooltip_text = "Show chat" if value else "Hide chat"
	if value:
		entry.release_focus()
	elif pending_whisper and is_node_ready():
		_all()
	unread.visible = pending_whisper
	_layout()

func _all() -> void:
	feed = "all"
	_style()
	show_history()

func _link(meta: Variant) -> void:
	if meta.has("user"):
		recipient = meta.user
		account_address = true
		_choose("whisper",true)
	else:
		_choose(meta.channel,true)

func show_history() -> void:
	log_view.clear()
	if panel.visible and feed in ["all","whisper"]:
		pending_whisper = false
		unread.hide()
	_print({"channel":"system","text":"All channels, including whispers, are logged by the server."})
	for item in history:
		_print(item)

func _layout() -> void:
	var size := get_viewport().get_visible_rect().size
	var width := clampf(size.x*.31,375,460)
	var right_edge := 14 + width + 4 + collapse.size.x
	var bottom := 102 if right_edge + 8 > size.x*.5 - 251 else 16
	panel.size = Vector2(width,clampf(size.y*.24,156,244))
	grip.place(size-Vector2(collapse.size.x+4,0),Vector2(14,size.y-panel.size.y-bottom))
	_move_arrow(panel.position)

func _move_arrow(point: Vector2) -> void:
	# A saved corner may now fall over the centred skill bar after scaling.
	var area := get_viewport().get_visible_rect().size
	if point.x+panel.size.x+4+collapse.size.x+8 > area.x*.5-251 and point.x < area.x*.5+259:
		point.y = clampf(point.y,0,maxf(0,area.y-panel.size.y-102))
		panel.position = point
	collapse.position = point+Vector2(0 if collapsed else panel.size.x+4,panel.size.y-collapse.size.y)

func _toggle(event: InputEvent, key: String) -> void:
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT:
		var join := muted.has(key)
		if net._send(0x0601,Wire.chat_request(("join " if join else "leave ")+key)):
			if join:
				muted.erase(key)
			else:
				muted[key] = true
			_style()

func _style() -> void:
	for key in tabs:
		var tab: Button = tabs[key]
		tab.text = ("× " if muted.has(key) else "› " if feed==key else "")+("Global" if key=="world" else key.capitalize())
		tab.add_theme_color_override("font_color",Color.GRAY if muted.has(key) else COLORS.get(key,Color("ffe2aa")))
	entry.add_theme_color_override("font_color",COLORS[channel])
	entry.placeholder_text = bindings.tag(KEY_ENTER)+" to chat  ·  /"+("global" if channel=="world" else channel)

func _choose(key: String, focus: bool, keep_feed := false) -> void:
	if focus and collapsed:
		_collapse(false)
	if not keep_feed:
		feed = key
	channel = key
	if not keep_feed:
		show_history()
	entry.text = ("@" if account_address else "")+recipient+(" " if recipient else "") if key=="whisper" else ""
	_style()
	if focus:
		entry.grab_focus()
	entry.caret_column = entry.text.length()

func target(id: int) -> void:
	if handles.has(id):
		account_address = true
		recipient = handles[id]
		_choose("whisper",false,feed=="all")

func _input(event: InputEvent) -> void:
	if not visible or net == null or not net.self_id:
		return
	if event is InputEventMouseButton and event.pressed:
		_press(event.position)
	if not event is InputEventKey or not event.pressed or event.echo:
		return
	if entry.has_focus():
		if event.keycode == KEY_ESCAPE:
			entry.release_focus()
			get_viewport().set_input_as_handled()
		return
	var focused := get_viewport().gui_get_focus_owner()
	if focused is LineEdit or focused is TextEdit or (focused is BaseButton and focused.has_focus(true)):
		return
	# The settings may be waiting for a key to bind, or a result page for Enter to close it.
	if get_tree().get_nodes_in_group("rpg_modal").any(func(node: Node) -> bool: return true if node.get("capture") or node.get("held_until") else false):
		return
	if event.keycode in [bindings.key(KEY_ENTER),bindings.key(KEY_KP_ENTER),bindings.key(KEY_SLASH)]:
		_choose(channel,true,true)
		if event.keycode == bindings.key(KEY_SLASH):
			entry.text = "/"
		entry.caret_column = entry.text.length()
		get_viewport().set_input_as_handled()

class Ears extends Node:
	var chat: Node
	func _input(event: InputEvent) -> void:
		if is_instance_valid(chat) and chat.is_inside_tree():
			chat._input(event)

func _under_window(point: Vector2) -> bool:
	for node in get_tree().get_nodes_in_group("rpg_modal"):
		var window: Variant = node.get("window")
		if window is Control and window.is_visible_in_tree() and window.get_global_rect().has_point(point):
			return true
	return false

func _press(point: Vector2) -> void:
	var mine := covers(point)
	if mine and not held_up and not entry.has_focus() and _under_window(point):
		# A chat that only shows a new line keeps out of the way of the window.
		mine = layer==FRONT and [entry,bar,collapse].any(func(part: Control) -> bool: return part.get_global_rect().has_point(point))
	if not mine and entry.has_focus():
		entry.release_focus()
	held_up = mine
	_lift()

## Bring chat in front of open windows while it is used or has something new.
func _lift() -> void:
	var window := RpgWindow.window_open(get_tree())
	if not window:
		held_up = false
		peek = 0
	var used := entry.has_focus() or held_up
	layer = FRONT if used or peek>0 else BACK
	var passing := layer==FRONT and not used
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE if passing else Control.MOUSE_FILTER_STOP
	column.mouse_filter = Control.MOUSE_FILTER_IGNORE if passing else Control.MOUSE_FILTER_PASS
	log_view.mouse_filter = Control.MOUSE_FILTER_IGNORE if passing else Control.MOUSE_FILTER_STOP

func _submit(line: String) -> void:
	var text := line.strip_edges()
	var key := channel
	if text.begins_with("/"):
		key = text.get_slice(" ",0).substr(1).to_lower()
		text = text.substr(key.length()+1).strip_edges()
		if key=="leaveparty":
			net.social_request({"action":"leave"})
			_choose("local",false)
			entry.release_focus()
			return
		if key=="global": key="world"
		if key=="g": key = "guild"
		if key == "wisper":
			key = "whisper"
		if key=="all":
			_all()
			_choose(channel,true,true)
			return
		if not tabs.has(key):
			notice("Use /local, /global, /party, /leaveparty, /guild, /trade or /whisper name")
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
		if not net._send(0x0601,Wire.chat_request(key+" "+prefix+text)):
			notice("Disconnected. Message not sent.")
			return
	_choose(key,false,feed=="all" or feed==key)
	entry.release_focus()

func notice(text: String) -> void:
	receive({"channel":"system","text":text})

func receive(item: Dictionary) -> void:
	history.append(item)
	if item.channel=="whisper" and int(item.id)!=net.self_id and (collapsed or feed not in ["all","whisper"]):
		pending_whisper = true
		unread.show()
	if history.size()>150:
		var old: Dictionary = history.pop_front()
		if _included(old):
			log_view.remove_paragraph(1)
	_print(item)
	peek = PEEK
	if item.channel=="local":
		var id := int(item.id)
		var actor: Node3D = net.player if id==net.self_id else net.peers.get(id)
		if is_instance_valid(actor):
			_bubble(actor,item.text)

func _included(item: Dictionary) -> bool:
	return feed=="all" or item.channel in [feed,"system"]

func _print(item: Dictionary) -> void:
	if not _included(item):
		return
	var prefix: String = "Global" if item.channel=="world" else item.channel.capitalize()
	var outgoing: bool = item.channel=="whisper" and int(item.id)==net.self_id
	log_view.push_color(COLORS[item.channel])
	if item.channel=="system":
		log_view.add_text("[System]")
	else:
		var who: String = item.recipient if outgoing else item.sender
		log_view.push_meta({"user":who} if item.channel=="whisper" else {"channel":item.channel},RichTextLabel.META_UNDERLINE_ON_HOVER)
		log_view.add_text("["+prefix+"]")
		log_view.pop()
		# Guild announcements have no player to whisper to.
		if item.channel!="guild" or int(item.id)!=0:
			if outgoing or int(item.id)!=net.self_id:
				log_view.push_meta({"user":who},RichTextLabel.META_UNDERLINE_ON_HOVER)
			var tag: String = item.get("tag","")
			log_view.add_text(("["+tag+"] " if tag and not outgoing else "")+"["+who+"]")
			if outgoing or int(item.id)!=net.self_id:
				log_view.pop()
	log_view.add_text((": → " if outgoing else ": ")+item.text+"\n")
	log_view.pop()

func _bubble(actor: Node3D, text: String) -> void:
	var label := Label.new()
	if bubbles.has(actor):
		bubbles[actor].queue_free()
	bubbles[actor] = label
	air.add_child(label)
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

func _process(delta: float) -> void:
	peek -= delta
	_lift()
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
