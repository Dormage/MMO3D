extends CanvasLayer
## The town stays resident. Only server events switch the visible court and input mode.
const COURT := preload("res://assets/worlds/eclipse_court.glb")
const OPS := ["list","invite","accept","decline","watch","leave","survival","survival_ack"]
var net: Node
var game: Node
var dialog := preload("res://scripts/rpg_dialog.gd").new()
var status := Label.new()
var leave := Button.new()
var invite := {}
var survival_result := {}
var match_data := {}
var active := false
var watching := false
var court: Node3D
var camera: Camera3D
var roster := {}
var picker: OptionButton
var previous_mode: int
var previous_sun: float
var sun: DirectionalLight3D
var notice_until := 0

func _ready() -> void:
	layer = 115
	game = net.get_parent()
	add_child(dialog)
	dialog.chosen.connect(_choose)
	dialog.dismissed.connect(_decline)
	add_child(status)
	status.mouse_filter = Control.MOUSE_FILTER_IGNORE
	status.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	status.add_theme_color_override("font_color",Color("ffdb88"))
	status.add_theme_constant_override("outline_size",7)
	status.add_theme_font_size_override("font_size",22)
	status.set_anchors_preset(Control.PRESET_CENTER_TOP)
	status.offset_left = -380
	status.offset_right = 380
	status.offset_top = 112
	status.offset_bottom = 160
	add_child(leave)
	leave.text = "Leave spectator view"
	preload("res://scripts/rpg_skin.gd").gild(leave)
	leave.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	leave.offset_left = -130
	leave.offset_right = 130
	leave.offset_top = -76
	leave.offset_bottom = -26
	leave.hide()
	leave.pressed.connect(request.bind("leave",0))

func request(op: String, id := 0) -> void:
	var body := StreamPeerBuffer.new()
	body.big_endian = true
	body.put_u8(OPS.find(op))
	body.put_32(id)
	net._send(0x0602,body.data_array)

func _decline() -> void:
	if survival_result:
		request("survival_ack",int(survival_result.run_id))
		survival_result = {}
		return
	if invite:
		request("decline",invite.id)
		invite = {}

func _choose(choice) -> void:
	match choice:
		"accept","decline":
			if invite:
				request(choice,invite.id)
				invite = {}
		"invite":
			if is_instance_valid(picker) and picker.selected>=0:
				request("invite",picker.get_selected_id())
		"matches":
			var rows := []
			for fight in roster.matches:
				rows.append({"id":int(fight.id),"text":"Spectate   ·   "+fight.title})
			rows.append({"id":"back","text":"Back"})
			dialog.present("Spectate matches","No active matches." if rows.size()==1 else "Choose a fight to watch.",rows)
		"ranking":
			var lines := PackedStringArray()
			for row in roster.ranking:
				lines.append("%d.   %s    ·    %d Elo    ·    %d W   %d L   %d D" % [lines.size()+1,row.name,row.rating,row.wins,row.losses,row.draws])
			dialog.present("Eclipse Court  ·  Leaderboard","No ranked fights yet." if lines.is_empty() else "\n".join(lines),[{"id":"back","text":"Back"}],620)
		"survival":
			request("survival",0)
		"survival_ack":
			if survival_result:
				request("survival_ack",int(survival_result.run_id))
				survival_result = {}
		"back":
			request("list")
		_:
			if choice is int:
				request("watch",choice)

func receive(data: Dictionary) -> void:
	match data.type:
		"list":
			roster = data
			dialog.present("Varric  ·  Arena Manager","One life. Five minutes. If both stand at the bell, it’s a draw.\n\nSurvival: one minute. Kill as many monsters as you can.\n\nChoose a challenger in First City.",[
				{"id":"invite","text":"Send ranked challenge","disabled":data.players.is_empty()},
				{"id":"matches","text":"Spectate matches  (%d)" % data.matches.size()},
				{"id":"ranking","text":"Elo leaderboard"},
				{"id":"survival","text":"Enter survival arena"}],590)
			picker = OptionButton.new()
			preload("res://scripts/rpg_skin.gd").gild(picker)
			picker.custom_minimum_size.y = 42
			dialog.stack.add_child(picker)
			dialog.stack.move_child(picker,1)
			for peer in data.players:
				picker.add_item(peer.name,int(peer.id))
			if data.players.is_empty():
				picker.add_item("No available opponents")
				picker.disabled = true
		"invite":
			invite = data
			dialog.present("Ranked arena","",[{"id":"accept","text":"Accept"},{"id":"decline","text":"Decline"}])
		"expired":
			if invite and invite.id==data.id:
				invite = {}
				dialog.hide()
		"notice":
			_notice(data.text)
		"survival_result":
			survival_result = data
			var seconds := float(data.survival_ms) / 1000.0
			var outcome := "Survived" if int(data.result) == 1 else "Defeated"
			dialog.present("Survival Arena  ·  Result","%s after %.1f seconds.\n%d kills    ·    %d damage" % [outcome,seconds,int(data.kills),int(data.damage)],[{"id":"survival_ack","text":"Return to town"}],520)
		"enter":
			if not active:
				_enter(data)
		"return":
			if active:
				_return()
				_notice(data.text)

func _notice(text: String) -> void:
	status.text = text
	notice_until = Time.get_ticks_msec()+4000
	if net.chat and text:
		net.chat.notice(text)

func _reset_views() -> void:
	net.frames.clear()
	net.combat_frames.clear()
	net.combat_buffer.clear()
	net.steering = false
	net.moving = false
	for peer in net.peers.values():
		peer.queue_free()
	net.peers.clear()
	net.appearances.clear()
	game._clear_route()
	game.combat.last_frame = {}
	# Reconstruct ongoing casts on the first snapshot, including late spectators.
	game.combat.resume_generation = -1
	game.combat.hud.numbers.clear()
	game.combat.hud.breaks.clear()
	net.selection_sequence = -1
	game.combat.selected = null
	game.combat.target = null
	game.town_services.target = 0

func _enter(data: Dictionary) -> void:
	match_data = data
	survival_result = {}
	active = true
	watching = data.watch
	invite = {}
	dialog.hide()
	_reset_views()
	if game.free_cam:
		game.toggle_free_camera()
	if game.equipment_panel and game.equipment_panel.panel.visible:
		game.equipment_panel._toggle()
	for modal in get_tree().get_nodes_in_group("rpg_modal"):
		if modal is LineEdit:
			modal.release_focus()
		elif modal.has_method("cancel"):
			modal.cancel()
	if game.equipment_panel:
		game.equipment_panel.hide()
		game.equipment_panel.set_process_input(false)
	game.loot_view.hide()
	game.town_services.hide()
	game.town_services.set_process(false)
	previous_mode = game.map.process_mode
	game.map.process_mode = Node.PROCESS_MODE_DISABLED
	game.map.hide()
	court = COURT.instantiate()
	game.add_child(court)
	sun = get_tree().root.find_child("SkySun",true,false)
	if sun:
		previous_sun = sun.light_energy
		sun.light_energy = .42
	for side in [-1,1]:
		_light(Vector3(0,2.4,side*21.5),Color("ff5530") if side<0 else Color("49cdff"),7.0)
		for t in [-1,1]:
			for point in [Vector3(t*10.8,2.65,side*24),Vector3(t*24,2.65,side*8),Vector3(t*22.2,5.6,side*22.2)]:
				_light(point,Color("ff953a"),5.5)
	if watching:
		add_to_group("rpg_modal")
		game.player.hide()
		net.hud.hide()
		net.chat.hide()
		status.offset_top = 12
		status.offset_bottom = 60
		leave.show()
		camera = Camera3D.new()
		game.add_child(camera)
		camera.projection = Camera3D.PROJECTION_ORTHOGONAL
		camera.size = 58
		camera.position = Vector3(0,54,30)
		camera.look_at(Vector3.ZERO)
		camera.current = true

func _light(pos: Vector3, color: Color, radius: float) -> void:
	var light := OmniLight3D.new()
	light.position = pos
	light.light_color = color
	light.light_energy = 3.2
	light.omni_range = radius
	court.add_child(light)

func _return() -> void:
	_reset_views()
	active = false
	survival_result = {}
	if watching:
		remove_from_group("rpg_modal")
		camera.queue_free()
		game.camera.current = true
		net.hud.show()
		net.chat.show()
		game.player.show()
		status.offset_top = 112
		status.offset_bottom = 160
		leave.hide()
	watching = false
	court.queue_free()
	if sun:
		sun.light_energy = previous_sun
	game.map.process_mode = previous_mode
	game.map.show()
	if game.equipment_panel:
		game.equipment_panel.show()
		game.equipment_panel.set_process_input(true)
	game.loot_view.show()
	game.town_services.show()
	game.town_services.set_process(true)

func _process(delta: float) -> void:
	if invite:
		var left := ceili((invite.until-net.clock)/100.0)
		dialog.body.visible = true
		dialog.body.text = "%s challenges you to Eclipse Court.\nAccept within %d seconds." % [invite.name,maxi(left,0)]
		if left<=0:
			invite = {}
			dialog.hide()
	if not active:
		if Time.get_ticks_msec()>notice_until:
			status.text = ""
		return
	if survival_result:
		status.text = "Survival Arena    ·    %d kills    ·    %d damage" % [int(survival_result.kills),int(survival_result.damage)]
		return
	var count := ceili((match_data.start-net.clock)/100.0)
	var secs := maxi(0,ceili((match_data.end-net.clock)/100.0))
	status.text = "%s    ·    %d:%02d" % [match_data.title,secs/60,secs%60]
	if count>0:
		status.text = "Prepare    ·    %d" % mini(3,count)
	elif net.clock-match_data.start<85:
		status.text = "FIGHT"
	if watching and net.peers.has(match_data.a) and net.peers.has(match_data.b):
		var a: Vector3 = net.peers[match_data.a].global_position
		var b: Vector3 = net.peers[match_data.b].global_position
		var weight := 1.0-exp(-5*delta)
		camera.position = camera.position.lerp((a+b)*.5+Vector3(0,54,30),weight)
		camera.size = lerpf(camera.size,maxf(17,a.distance_to(b)*1.23+10),weight)
		var hp: Dictionary = game.combat.last_frame.get("heroes",{})
		if count<=0 and hp.has(str(match_data.a)) and hp.has(str(match_data.b)):
			status.text = "%d HP   ·   %s   ·   %d HP" % [hp[str(match_data.a)].hp,status.text,hp[str(match_data.b)].hp]


func _exit_tree() -> void:
	if active and is_instance_valid(sun):
		sun.light_energy = previous_sun
