extends CanvasLayer
## The town stays resident. Only server events switch the visible court and input mode.
const COURT := preload("res://assets/worlds/eclipse_court.glb")
const Setting := preload("res://scripts/court_setting.gd")
const OPS := ["list","invite","accept","decline","watch","leave","survival","survival_ack","survival_ranking","join","leave_queue","status","ranking"]
const Pages := preload("res://scripts/survival_pages.gd")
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
var queued := false
var waiting := 0
## Team size of our queue and the players waiting for each size. Empty on a server without teams.
var queue_size := 1
var queue_party := false
var crowds := []
var confirmed := false
var queue_button := Button.new()
var asked := 0
var previous_mode: int
var previous_sun: float
var previous_tone: Color
var previous_air := []
var air: Environment
var setting := 0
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
	status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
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

	add_child(queue_button)
	preload("res://scripts/rpg_skin.gd").gild(queue_button)
	queue_button.add_theme_font_size_override("font_size",14)
	queue_button.focus_mode = Control.FOCUS_NONE
	queue_button.hide()
	queue_button.pressed.connect(request.bind("leave_queue"))

## Two tells the server that this client draws the queue itself and knows teams.
func open() -> void:
	request("list",2)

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
				confirmed = choice=="accept"
				invite = {}
		"join","leave_queue":
			request(choice,int(choice=="join"))
		"solo2","solo3":
			request("join",int(choice))
		"party2","party3":
			request("join",10+int(choice))
		"rank1","rank2","rank3":
			request("ranking",int(choice))
		"matches":
			var rows := []
			for fight in roster.matches:
				rows.append({"id":int(fight.id),"text":"Spectate   ·   "+fight.title})
			rows.append({"id":"back","text":"Back"})
			dialog.present("Spectate matches","No active matches." if rows.size()==1 else "Choose a fight to watch.",rows)
		"ranking":
			if crowds:
				request("ranking",1)
			else:
				_ladder(1,roster.ranking)
		"survival":
			# One asks for the full statistics at the end of the run
			request("survival",1)
		"survival_ranking":
			request("survival_ranking")
		"back":
			open()
		_:
			if choice is int:
				request("watch",choice)

func receive(data: Dictionary) -> void:
	match data.type:
		"list":
			roster = data
			_desk()
		"invite":
			invite = data
			dialog.present("Ranked arena" if queue_size<2 else "Ranked arena  ·  %s" % _mode(queue_size)," ",[{"id":"accept","text":"Enter the arena"},{"id":"decline","text":"Leave the queue"}])
			# It opens in the middle of play. Do not let a skill key answer it.
			dialog.quiet_until = Time.get_ticks_msec()+Pages.SETTLE_MS
		"queue":
			queued = data.queued
			waiting = data.waiting
			confirmed = false
		"team_queue":
			queued = data.size>0
			queue_size = maxi(1,data.size)
			queue_party = data.party
			crowds = data.waiting
			waiting = crowds[queue_size-1]
			confirmed = false
		"ranking":
			_ladder(data.size,data.rows)
		"expired":
			if invite and invite.id==data.id:
				invite = {}
				dialog.hide()
		"notice":
			_notice(data.text)
		"survival_result":
			survival_result = data
			Pages.result(dialog,data)
		"survival_ranking":
			Pages.ranking(dialog,data.rows,net.state.inventory.catalog,open)
		"enter":
			if not active:
				_enter(data)
		"return":
			if active:
				_return()
				_notice(data.text)

static func _mode(size: int) -> String:
	return "%dv%d" % [size,size]

## Varric's first page. Joining another queue leaves the one we are in.
func _desk() -> void:
	var rows := []
	if queued:
		rows.append({"id":"leave_queue","text":"Leave the %s queue" % (_mode(queue_size) if crowds else "ranked")})
	elif not crowds:
		rows.append({"id":"join","text":"Join the ranked queue"})
	if crowds:
		var party: int = net.chat.social.party.size() if net.chat else 0
		for size in [1,2,3]:
			if not queued or queue_party or queue_size!=size:
				rows.append({"id":"join" if size==1 else "solo%d" % size,"text":"%s   ·   Queue alone   (%d waiting)" % [_mode(size),crowds[size-1]]})
			if size>1 and party>1 and party<=size and not (queued and queue_party and queue_size==size):
				rows.append({"id":"party%d" % size,"text":"%s   ·   Queue with your party of %d" % [_mode(size),party]})
	rows.append_array([
		{"id":"matches","text":"Spectate matches  (%d)" % roster.matches.size()},
		{"id":"ranking","text":"Elo leaderboard" + ("s" if crowds else "")},
		{"id":"survival","text":"Enter survival arena"},
		{"id":"survival_ranking","text":"Survival leaderboard"}])
	var teams := " Alone, you fight beside other waiting players. Whoever falls stays down." if crowds else ""
	dialog.present("Varric  ·  Arena Manager","Ranked: one life, five minutes, then a draw. Join a queue and keep playing.%s\n\nSurvival: one minute. Kill as many monsters as you can.\n\n%s" % [teams,_queue_line()],rows,640)

func _ladder(size: int, ranking: Array) -> void:
	var lines := PackedStringArray()
	for row in ranking:
		lines.append("%d.   %s    ·    %d Elo    ·    %d W   %d L   %d D" % [lines.size()+1,row.name,row.rating,row.wins,row.losses,row.draws])
	var rows := []
	if crowds:
		for other in [1,2,3]:
			if other!=size:
				rows.append({"id":"rank%d" % other,"text":"%s leaderboard" % _mode(other)})
	rows.append({"id":"back","text":"Back"})
	dialog.present("Eclipse Court  ·  %s Leaderboard" % _mode(size),"No ranked fights yet." if lines.is_empty() else "\n".join(lines),rows,620)

## Everyone on one side, as id and name. Older servers only name the two fighters.
func team(side: int) -> Array:
	if match_data.get("teams"):
		return match_data.teams[side]
	return [{"id":int(match_data.get("b" if side else "a",0)),"name":""}]

## The players fighting beside us in this match, without us.
func mates() -> Array:
	if not active or watching or not match_data.get("teams"):
		return []
	for side in 2:
		if team(side).any(func(row): return row.id==net.self_id):
			return team(side).filter(func(row): return row.id!=net.self_id)
	return []

func is_mate(id: int) -> bool:
	return mates().any(func(row): return row.id==id)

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
	setting = Setting.choose(data)
	Setting.new().dress(court,setting)
	_set_light(Setting.LOOKS[setting])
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

func _set_light(look: Dictionary) -> void:
	sun = get_tree().root.find_child("SkySun",true,false)
	if sun:
		previous_sun = sun.light_energy
		previous_tone = sun.light_color
		sun.light_energy = look.power
		sun.light_color = look.sun
	air = game.get_world_3d().environment
	if air:
		previous_air = [air.ambient_light_color,air.ambient_light_energy]
		air.ambient_light_color = look.air
		air.ambient_light_energy = look.fill

func _restore_light() -> void:
	if is_instance_valid(sun):
		sun.light_energy = previous_sun
		sun.light_color = previous_tone
	if air:
		air.ambient_light_color = previous_air[0]
		air.ambient_light_energy = previous_air[1]
		air = null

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
	_restore_light()
	game.map.process_mode = previous_mode
	game.map.show()
	if game.equipment_panel:
		game.equipment_panel.show()
		game.equipment_panel.set_process_input(true)
	game.loot_view.show()
	game.town_services.show()
	game.town_services.set_process(true)

func _queue_line() -> String:
	if queued:
		var name := "the %s queue" % _mode(queue_size) if crowds else "the queue"
		var others := maxi(0,waiting-1)
		return "You are in %s%s." % [name,"" if others==0 else " with %d other%s" % [others,"" if others==1 else "s"]]
	if crowds:
		return "Nobody is waiting in a queue." if crowds.max()==0 else "You wait in one queue at a time."
	return "Nobody is waiting in the queue." if waiting==0 else ("1 player is" if waiting==1 else "%d players are" % waiting)+" waiting in the queue."

func _show_queue() -> void:
	# A login or a map change starts a new view. Ask whether we still queue.
	if net.self_id != asked:
		asked = net.self_id
		queued = false
		confirmed = false
		if asked:
			request("status",1)
	queue_button.visible = queued and not active and game.combat != null and game.combat.hud != null
	if not queue_button.visible:
		return
	queue_button.disabled = confirmed
	queue_button.text = ("Waiting for your opponent" if queue_size==1 else "Waiting for the others") if confirmed else ("In arena queue   ·   Leave" if not crowds else "In %s queue   ·   Leave" % _mode(queue_size))
	var map: Control = game.combat.hud.get_node("Minimap")
	var frame := map.get_global_rect()
	queue_button.size = Vector2(frame.size.x,34)
	queue_button.position = Vector2(frame.position.x,frame.end.y+8)

func _process(delta: float) -> void:
	_show_queue()
	if invite:
		var left := ceili((invite.until-net.clock)/100.0)
		dialog.body.visible = true
		dialog.body.text = "%s Enter Eclipse Court?\nConfirm within %d seconds or you lose your place in the queue." % ["An opponent is ready." if queue_size==1 else "Both teams are ready.",maxi(left,0)]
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
	if watching:
		_follow_fight(delta,count<=0)

## Keep every fighter in view, and show the health left on both sides.
func _follow_fight(delta: float, fighting: bool) -> void:
	var hp: Dictionary = game.combat.last_frame.get("heroes",{})
	var health := [0,0]
	var bounds := Rect2()
	var seen := 0
	for side in 2:
		for row in team(side):
			if not net.peers.has(row.id):
				continue
			var at: Vector3 = net.peers[row.id].global_position
			bounds = Rect2(at.x,at.z,0,0) if seen==0 else bounds.expand(Vector2(at.x,at.z))
			seen += 1
			health[side] += int(hp.get(str(row.id),{}).get("hp",0))
	if seen<2:
		return
	var middle := bounds.get_center()
	var weight := 1.0-exp(-5*delta)
	camera.position = camera.position.lerp(Vector3(middle.x,54,middle.y+30),weight)
	camera.size = lerpf(camera.size,maxf(17,bounds.size.length()*1.23+10),weight)
	if fighting:
		status.text = "%d HP   ·   %s   ·   %d HP" % [health[0],status.text,health[1]]


func _exit_tree() -> void:
	if active:
		_restore_light()
