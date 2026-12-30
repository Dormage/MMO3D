extends Node
## Binary Java MMO packets. Positions are signed millimetres, time is in 10 ms ticks.
const ENTER := 0x0002
signal interrupt_preview
signal action_sent(seq: int, slot: int, victim: int)
signal route_received(sequence_id: int, path: PackedVector3Array)
const MOVE_PLAN := 0x8105
const MOVE := 0x0101
const STOP := 0x0102
const SNAPSHOT := 0x8101
const POSITION_CORRECTION := 0x8107
const REGIONS := {"town":1, "wetlands":2, "island":3, "graveyard":4, "desert":5, "ruins2":6, "pines":7, "sobioor":8, "dragon_lair":9, "cave2":10}
const TELEPORT := 0x0305
const ZONE_READY := 0x0308
const HELLO := 0x000B
const TIERS_REQUEST := 0x0409
const TIERS := 0x8109
const RULES_REQUEST := 0x040A
const RULES := 0x810A
const ZONE_UPDATE := 0x8501
var travel_sequence := -1
const DELAY := 8.0

var socket := WebSocketPeer.new()
var player: CharacterBody3D
var npc_layout: Dictionary = {}
## Where the server has its teleports. Empty until it says so.
var teleports: Dictionary = {}
## Species to [tier, is a boss], from the server's live monster list.
var monster_tiers: Dictionary = {}
## The safe ground of the current map, from Wire.safe_zones.
var safe_zones: Dictionary = {}
## The monsters of the current map that never attack first, from Wire.calm_monsters.
var calm_monsters: Dictionary = {}
var combat_buffer := PackedByteArray()
var combat_frames: Array[Dictionary] = []
var monsters := preload("res://scripts/monster_stream.gd").new()
var peers := {}
var chat = null
var arena = null
var guild = null
var appearances := {}
const Port := preload("res://scripts/server_port.gd")
const Wire := preload("res://scripts/wire.gd")
const HeroStyle := preload("res://scripts/hero_style.gd")
var frames: Array[Dictionary] = []
var self_id := 0
var sequence := 0
var ack := 0
var rejected := false
var moving := false
var pending_move := -1
var motion := preload("res://scripts/local_motion.gd").new()
var clock := -1.0
var lobby: Control
var busy := false
var selected_region := 0
var hud := CanvasLayer.new()
var state: Node
var primary := false
var transferring := false
var switching := false
var sign_out: Button
var region_code := 0
var last_packet := 0
var steering := false
var last_steer := Vector3.ZERO
var selection_sequence := -1
var skill_sequence := -1
var next_input := 0
var status := Label.new()
var connected := false
var endpoint := ""
const TICKET := 7
const RESUME := 8
const SIGN_OUT := 9
const SWITCH_CHARACTER := 0x000C
const CHARACTER_LIST := 0x8002
var ticket := PackedByteArray()
var retry_until := 0
var retry_at := 0
var resumed := 0
var allow_resume := false
var waiting_for_address := false

# Cleartext connections are for loopback and private IPv4 playtests only.
const DEFAULT_SERVER := "wss://mmobpg.invoid.si:4242"
# A new name: last_server.cfg holds addresses from before the public server.
const LAST_SERVER := "user://server.cfg"

static func _rememberable(url: String) -> bool:
	# Never persist credentials, tokens or private paths embedded in a URL.
	if url.begins_with("wss://"):
		var host := url.trim_prefix("wss://").trim_suffix("/")
		return not host.is_empty() and not ("@" in host or "/" in host or "?" in host or "#" in host)
	return not url.is_empty() and server_url(url) == url

static func last_server() -> String:
	var config := ConfigFile.new()
	if config.load(LAST_SERVER) == OK:
		var url = config.get_value("connection","address","")
		if url is String and _rememberable(url):
			return url.trim_prefix("ws://")
	return DEFAULT_SERVER

static func remember_server(url: String) -> void:
	if not _rememberable(url):
		return
	var config := ConfigFile.new()
	config.set_value("connection","address",url)
	if config.save(LAST_SERVER) != OK:
		push_warning("Could not save the last game server address.")

static func server_url(input: String) -> String:
	var address := input.strip_edges()
	if address.begins_with("wss://"):
		return address if address.length()>6 else ""
	var parts := address.trim_prefix("ws://").split(":")
	if parts.size()>2:
		return ""
	var host := parts[0].to_lower()
	var port := parts[1] if parts.size()==2 else "8088"
	if not port.is_valid_int() or int(port)<1 or int(port)>65535:
		return ""
	if host != "localhost":
		var octets := host.split(".")
		if octets.size()!=4 or not host.is_valid_ip_address():
			return ""
		for octet in octets:
			if str(int(octet)) != octet:
				return ""
		var a := int(octets[0])
		var b := int(octets[1])
		if not (a in [10,127] or (a==192 and b==168) or (a==172 and b>=16 and b<=31)):
			return ""
	return "ws://%s:%d" % [host,int(port)]

func start(actor: CharacterBody3D, url: String, region: String) -> void:
	player = actor
	if player:
		player.network = self
	process_physics_priority = 1
	process_mode = Node.PROCESS_MODE_ALWAYS
	state = get_node("/root/RegionState")
	primary = player == null or not player.preview_only
	hud.layer = 110
	add_child(hud)
	hud.add_child(status)
	status.position = Vector2(344, 158)
	status.mouse_filter = Control.MOUSE_FILTER_IGNORE
	status.add_theme_constant_override("outline_size", 5)
	status.text = "Connecting to movement server…"
	region_code = REGIONS.get(region, 0)
	last_packet = Time.get_ticks_msec()
	if primary:
		if player:
			chat = preload("res://scripts/chat.gd").new()
			chat.net = self
			chat.history = state.pending_online.get("chat_history",[])
			chat.muted = state.pending_online.get("chat_muted",{})
			for key in state.pending_online.get("chat_options",{}):
				chat.set(key,state.pending_online.chat_options[key])
			chat.hide()
			add_child(chat)
			arena = preload("res://scripts/arena.gd").new()
			arena.net = self
			add_child(arena)
			guild = preload("res://scripts/guild_window.gd").new()
			guild.net = self
			var guild_layer := CanvasLayer.new()
			guild_layer.layer = 100
			add_child(guild_layer)
			guild_layer.add_child(guild)
		allow_resume = true
		endpoint = state.session_server
		state.inventory.reset_online()
		state.inventory.remote.bind(self)
		sign_out = Button.new()
		hud.add_child(sign_out)
		sign_out.visible = false
		sign_out.text = "Sign out"
		sign_out.position = Vector2(238, 152)
		preload("res://scripts/rpg_skin.gd").gild(sign_out)
		sign_out.pressed.connect(logout)
		if state.pending_online.has("arrival"):
			socket = state.pending_online.socket
			sequence = state.pending_online.sequence
			selected_region = region_code
			var travel: bool = state.pending_online.travel
			player.global_position = state.pending_online.arrival
			state.pending_online = {}
			if travel:
				_send(ZONE_READY,PackedByteArray([region_code]))
			else:
				_send(Port.REQUEST)
			return
		state.portal_position = Vector3.INF
		get_node("/root/Controls").gm = false # The server says so after every sign in.
	lobby = preload("res://scripts/account_window.gd").new()
	lobby.client = self
	hud.add_child(lobby)
	lobby.server.text = url.trim_prefix("ws://")
	if primary and state.pending_online.has("roster"):
		var pending: Dictionary = state.pending_online
		state.pending_online = {}
		socket = pending.socket
		sequence = pending.sequence
		connected = true
		status.text = ""
		lobby.server_ready()
		if not _receive(pending.roster):
			_fail("Invalid character list")
		return
	connect_server(url)

func connect_server(address: String) -> void:
	if busy or self_id or not lobby or not lobby.login.visible:
		return
	var url := server_url(address)
	if url.is_empty():
		lobby.connection_error("Enter a private LAN IP, localhost or a wss:// address.")
		return
	socket.close()
	socket = WebSocketPeer.new()
	connected = false
	waiting_for_address = false
	endpoint = url
	last_packet = Time.get_ticks_msec()
	sequence = 0
	pending_move = -1
	ack = 0
	status.text = ""
	lobby.connecting()
	if socket.connect_to_url(url) != OK:
		_fail("Unable to connect. Check the server address.")

func switch_character() -> bool:
	if not primary or not self_id or not connected or state.transition_in_progress:
		return false
	if not _send(SWITCH_CHARACTER):
		return false
	switching = true
	ticket.clear() # The server retires this character, so it cannot resume.
	last_packet = Time.get_ticks_msec()
	status.text = "Returning to character selection…"
	return true

func logout() -> void:
	if self_id and connected:
		_send(SIGN_OUT)
		socket.poll()
	set_physics_process(false)
	get_tree().paused = false
	socket.close()
	if state.splash:
		state.splash.queue_free()
		state.splash = null
	state.reload_game_scene("res://boot.tscn")

func _put_text(body: StreamPeerBuffer, text: String) -> void:
	var bytes := text.to_utf8_buffer()
	body.put_u16(bytes.size())
	body.put_data(bytes)

func _request(kind: int, body: StreamPeerBuffer) -> bool:
	if busy or self_id != 0:
		return false
	busy = _send(kind, body.data_array)
	if busy:
		last_packet = Time.get_ticks_msec()
	return busy

func authenticate(user: String, password: String, register: bool, choose_first := false) -> bool:
	var body := StreamPeerBuffer.new()
	body.big_endian = true
	_put_text(body, user)
	_put_text(body, password)
	if register and choose_first:
		body.put_u8(1)
	return _request(5 if register else 1, body)

func create_character(character: String, region: int, look := 0) -> bool:
	if not HeroStyle.valid(look):
		return false
	var body := StreamPeerBuffer.new()
	body.big_endian = true
	_put_text(body, character)
	body.put_u8(region)
	body.put_32(look)
	return _request(6, body)

func enter_character(id: int, region: int) -> bool:
	var body := StreamPeerBuffer.new()
	body.big_endian = true
	body.put_32(id)
	if not _request(ENTER, body):
		return false
	selected_region = region
	return true

func _lobby_response(kind: int, stream: StreamPeerBuffer) -> bool:
	if lobby == null or self_id != 0:
		return false
	if kind == 0x8001:
		busy = stream.get_u8() == 1
		lobby.auth_response(stream.get_utf8_string(stream.get_u16()), busy)
		return stream.get_available_bytes() == 8
	if kind != CHARACTER_LIST:
		return false
	var message := stream.get_utf8_string(stream.get_u16())
	var heroes := []
	var count := stream.get_u8()
	if count > 8:
		return false
	var catalog = get_node("/root/RegionState").inventory.catalog
	for i in count:
		var id := stream.get_32()
		var title := stream.get_utf8_string(stream.get_u16())
		var region := stream.get_u8()
		var worn := {}
		var items := stream.get_u8()
		if items > catalog.SLOTS.size():
			return false
		for j in items:
			var slot := stream.get_utf8_string(stream.get_u16())
			var key := stream.get_utf8_string(stream.get_u16())
			var tier := stream.get_u8()
			if worn.has(slot) or not catalog.SLOTS.has(slot) or not catalog.rows.has(key):
				return false
			var row: Dictionary = catalog.rows[key]
			if row.slot != ("ring" if slot == "ring2" else slot) or not row.tiers.has(str(tier)):
				return false
			worn[slot] = [key, tier]
		heroes.append({"id": id, "name": title, "region": region, "worn": worn, "look": 0})
	# Older servers omit balances and may omit default appearances.
	var tail := stream.get_available_bytes()
	if tail != 0 and tail != count * 4 and tail != count * 12:
		return false
	if tail > 0:
		for hero in heroes:
			hero.look = stream.get_32()
			if not HeroStyle.valid(hero.look):
				return false
	if tail == count * 12:
		for hero in heroes:
			hero.gold = stream.get_64()
	busy = false
	lobby.show_roster(message, heroes)
	return true

func _entered() -> void:
	busy = false
	if lobby != null:
		lobby.queue_free()
		lobby = null
	if not primary:
		return
	get_tree().paused = false

func travel(origin: String, destination: String) -> bool:
	if not primary or not self_id or transferring or travel_sequence >= 0:
		return false
	if state.inventory.remote.pending >= 0 or not REGIONS.has(destination) or origin != state.current_id():
		return false
	var scene: String = state.regions[state.index_of(destination)].scene
	if not ResourceLoader.exists(scene,"PackedScene"):
		return false
	steering = false
	if not _send(TELEPORT,PackedByteArray([region_code,REGIONS[destination]])):
		return false
	travel_sequence = sequence
	return true

func _zone(seq: int, stream: StreamPeerBuffer) -> bool:
	if stream.get_available_bytes() < 1:
		return false
	var code := stream.get_u8()
	if code == 0:
		if seq != travel_sequence or stream.get_available_bytes() < 2:
			return false
		travel_sequence = -1
		state.inventory.feedback.emit(stream.get_utf8_string(stream.get_u16()))
		return true
	if not REGIONS.values().has(code) or stream.get_available_bytes() != 36:
		return false
	var arrival := Vector3(stream.get_32(),stream.get_32(),stream.get_32()) / 1000.0
	var gate := Vector3(stream.get_32(),stream.get_32(),stream.get_32()) / 1000.0
	var approach := Vector3(stream.get_32(),stream.get_32(),stream.get_32()) / 1000.0
	if not primary:
		return true
	# Death can send us home without a preceding portal request.
	var homecoming := seq == 0 and code in [REGIONS.town, REGIONS.desert]
	# A saved death timer can expire before the first movement snapshot.
	var travelling := self_id != 0 or (homecoming and player != null and lobby == null)
	if travelling and (code == region_code or (seq != travel_sequence and not homecoming)):
		return false
	state.portal_position = gate
	state.portal_approach = approach
	selected_region = code
	if player and code == region_code:
		return true
	var destination: String = REGIONS.find_key(code)
	get_tree().paused = false
	if destination != state.current_id() and not state.select_by_id(destination):
		return false
	# WebSocket ordering puts all old-map frames before this message.
	state.pending_online = {"socket":socket,"sequence":sequence,"travel":travelling,"arrival":arrival}
	if chat:
		state.pending_online.chat_history = chat.history
		state.pending_online.chat_muted = chat.muted
		state.pending_online.chat_options = {"channel":chat.channel,"feed":chat.feed,
			"recipient":chat.recipient,"account_address":chat.account_address,
			"collapsed":chat.collapsed,"pending_whisper":chat.pending_whisper}
	transferring = state.reload_game_scene()
	if not transferring:
		state.pending_online = {}
		state.select_by_id(REGIONS.find_key(region_code))
	return transferring

func _fail(reason: String) -> void:
	interrupt_preview.emit()
	connected = false
	busy = false
	if lobby != null and self_id == 0:
		socket.close()
		waiting_for_address = true
		status.text = ""
		lobby.connection_error("Server unavailable. Check your connection or try again later.")
		return
	if lobby != null:
		lobby.queue_free()
		lobby = null
	if primary:
		sign_out.text = "Reconnect"
		sign_out.show()
	status.text = reason
	push_warning(reason)
	set_physics_process(false)
	socket.close()
	for actor in peers.values():
		actor.queue_free()
	peers.clear()
	moving = false
	self_id = 0
	ack = sequence
	player.velocity = Vector3.ZERO
	if primary:
		get_tree().paused = true

func _exit_tree() -> void:
	if primary:
		get_tree().paused = false
	if not transferring:
		socket.close()
	for actor in peers.values():
		if is_instance_valid(actor) and actor.is_inside_tree():
			actor.queue_free()

func _checksum(body: PackedByteArray, kind: int, seq: int) -> int:
	var value := (kind ^ seq) & 255
	for b in body:
		value ^= b
	return value

func _send(kind: int, body := PackedByteArray()) -> bool:
	if switching or (retry_until and kind not in [RESUME, HELLO]) or transferring or travel_sequence >= 0 or socket.get_ready_state() != WebSocketPeer.STATE_OPEN:
		return false
	var packet := StreamPeerBuffer.new()
	packet.big_endian = true
	sequence = (sequence + 1) & 65535
	packet.put_u16(body.size() + 8)
	packet.put_u16(sequence)
	packet.put_u16(kind)
	packet.put_u16(_checksum(body, kind, sequence))
	packet.put_data(body)
	if not _transmit(packet.data_array):
		return false
	if kind in [MOVE, STOP, TELEPORT, 0x0403, 0x0406]:
		interrupt_preview.emit()
	return true

func _transmit(packet: PackedByteArray) -> bool:
	return socket.send(packet) == OK

func social_request(data: Dictionary) -> bool:
	var body = Wire.social_request(data)
	if body == null:
		return false
	return _send(0x0603,body)

func guild_request(action: String, id := 0, amount := 0, a := "", b := "") -> bool:
	return _send(0x0604,Wire.guild_request(action,id,amount,a,b))

func request_history(key: String, tier: int, days: int) -> bool:
	return _send(0x0210,Wire.auction_history_request(key,tier,days))

func duel_request(id: int, response := -1) -> void:
	if not self_id or transferring or travel_sequence >= 0:
		return
	var body := StreamPeerBuffer.new()
	body.big_endian = true
	body.put_32(id)
	if response >= 0:
		body.put_u8(response)
	_send(0x0407 if response < 0 else 0x0408,body.data_array)

func gather(id: int, goal := Vector3.INF) -> void:
	if not self_id:
		return
	var body := StreamPeerBuffer.new()
	body.big_endian = true
	body.put_32(id)
	if _send(0x0403,body.data_array):
		approach(goal, 1.85)


func inspect_target(victim: int) -> void:
	if not self_id or transferring or travel_sequence >= 0:
		return
	var body := StreamPeerBuffer.new()
	body.big_endian = true
	body.put_32(victim)
	if _send(0x0406,body.data_array):
		selection_sequence = sequence

## A quick skill does not stop the hero, so a held movement key keeps working.
func combat_intent(slot: int, victim: Variant = null, quick := false) -> void:
	if not self_id or transferring or travel_sequence >= 0:
		return
	var body := StreamPeerBuffer.new()
	body.big_endian = true
	if slot == 0:
		body.put_32(0 if victim == null else victim)
		if _send(0x0401,body.data_array):
			selection_sequence = sequence
			action_sent.emit(sequence, slot, int(victim) if victim != null else 0)
	else:
		# A key turn and a skill can arrive before the next physics sample.
		var keys: Vector3 = player.keyboard_heading()
		if not keys.is_zero_approx() and not keys.is_equal_approx(player._consumed_keys) and (not steering or not keys.is_equal_approx(last_steer)):
			steer(keys)
		var forward: Vector3 = player.movement_heading()
		body.put_u8(slot)
		body.put_16(roundi(forward.x*1000))
		body.put_16(roundi(forward.z*1000))
		# Targeted skills carry the selection at key-down, including no target.
		if victim != null:
			body.put_32(victim)
		if _send(0x0405,body.data_array):
			skill_sequence = sequence
			if not quick:
				player.consume_walk_input()
			action_sent.emit(sequence, slot, int(victim) if victim != null else 0)

func approach(goal: Vector3, reach := 0.0) -> void:
	if not primary or not player or not motion.confirmed.is_finite():
		return
	motion.begin(sequence)
	var nav: Node = get_parent().get_node_or_null("NavWorld")
	var start := player.global_position
	if not nav or not goal.is_finite() or start.distance_to(goal) <= reach or player.bone_bound:
		return
	var end: Vector3 = nav.closest(goal)
	if end.distance_to(goal) > maxf(.8, reach):
		return
	var path: PackedVector3Array = nav.path(start,end)
	if path.size() < 2 or start.distance_to(path[0]) > .35 or path[-1].distance_to(end) > .8:
		return
	path[0] = start
	motion.begin(sequence, path, reach)

func move_to(goal: Vector3, terrain_click := false) -> bool:
	if self_id == 0 or not goal.is_finite():
		return false
	var body := StreamPeerBuffer.new()
	body.big_endian = true
	body.put_32(roundi(goal.x * 1000))
	body.put_32(roundi(goal.z * 1000))
	if terrain_click:
		body.put_32(roundi(goal.y * 1000))
	if not _send(MOVE, body.data_array):
		return false
	pending_move = sequence
	approach(goal)
	player._move_heading = (goal-player.global_position).slide(Vector3.UP).normalized()
	steering = false
	return true

func stop() -> void:
	pending_move = -1
	steering = false
	if self_id != 0 and _send(STOP) and primary and player:
		motion.begin(sequence, PackedVector3Array([player.global_position]))

func steer(direction: Vector3) -> void:
	if direction.is_zero_approx():
		if steering:
			stop()
		return
	var now := Time.get_ticks_msec()
	if not steering or now >= next_input or not direction.normalized().is_equal_approx(last_steer):
		last_steer = direction.normalized()
		steering = move_to(player.global_position + direction.normalized() * 1.25)
		next_input = now + 100

func _receive(bytes: PackedByteArray) -> bool:
	if bytes.size() < 8:
		return false
	var stream := StreamPeerBuffer.new()
	stream.big_endian = true
	stream.data_array = bytes
	if stream.get_u16() != bytes.size():
		return false
	var seq := stream.get_u16()
	var kind := stream.get_u16()
	if stream.get_u16() != _checksum(bytes.slice(8), kind, seq):
		return false
	if switching:
		# Drain the last world updates before handing the signed-in socket to the lobby.
		if kind != CHARACTER_LIST:
			return true
		state.pending_online = {"socket":socket,"sequence":sequence,"roster":bytes}
		transferring = state.reload_game_scene("res://boot.tscn")
		if not transferring:
			state.pending_online = {}
		return transferring
	if kind == MOVE_PLAN:
		if stream.get_available_bytes()<1 or (stream.get_available_bytes()-1)%12!=0:
			return false
		var accepted := stream.get_u8()!=0
		if seq == pending_move:
			var route := PackedVector3Array([motion.confirmed if primary else player.global_position])
			while stream.get_available_bytes()>0:
				route.append(Vector3(stream.get_32(),stream.get_32(),stream.get_32())/1000.0)
			if not accepted:
				route.clear()
			motion.plan(seq,route)
			route_received.emit(seq,route)
		return true
	if kind == 0x8603:
		var social_update = Wire.social(bytes.slice(8))
		if social_update is Dictionary and social_update.type == "account":
			if primary:
				get_node("/root/Controls").gm = social_update.gm
			return true
		if chat and social_update is Dictionary:
			chat.social.receive(social_update)
		return social_update is Dictionary
	if kind == 0x8216:
		var contents = Wire.chest(bytes.slice(8))
		if chat and contents is Dictionary:
			chat.social.chest(contents)
		return contents is Dictionary
	if kind == 0x8604:
		var guild_update = Wire.guild(bytes.slice(8))
		if guild and guild_update is Dictionary:
			guild.receive(guild_update)
		return guild_update is Dictionary
	if kind == 0x8602:
		var arena_update = Wire.arena(bytes.slice(8))
		if arena and arena_update is Dictionary:
			arena.receive(arena_update)
		return arena_update is Dictionary
	if kind == 0x8601:
		var chat_message = Wire.chat(bytes.slice(8))
		if chat and chat_message is Dictionary:
			chat.receive(chat_message)
		return chat_message is Dictionary
	if kind == TICKET:
		if not self_id or bytes.size() != 40:
			return false
		ticket = bytes.slice(8)
		return true
	if kind == 0x8217:
		var market = Wire.market_offers(bytes.slice(8))
		if primary and market is Dictionary:
			state.inventory.remote.receive_offers(market.offers,market.wanted)
		return market is Dictionary
	if kind == 0x8302:
		if transferring:
			return true
		var quest_view = Wire.quests(bytes.slice(8))
		if primary and quest_view is Dictionary:
			state.inventory.remote.receive_quests(quest_view)
		return quest_view is Dictionary
	if kind == 0x8303:
		var layout = Wire.npc_layout(bytes.slice(8))
		if not (layout is Dictionary) or not layout.get("actors") is Array:
			return false
		npc_layout = layout
		return true
	if kind == 0x8304:
		var gates = Wire.teleports(bytes.slice(8))
		if not gates is Dictionary:
			return false
		teleports = gates
		return true
	if kind == 0x8305:
		var area = Wire.safe_zones(bytes.slice(8))
		if not area is Dictionary:
			return false
		safe_zones = area
		return true
	if kind == 0x8306:
		var calm = Wire.calm_monsters(bytes.slice(8))
		if not calm is Dictionary:
			return false
		calm_monsters = calm
		return true
	if kind == 0x8307:
		var music = Wire.music(bytes.slice(8))
		if not music is Dictionary:
			return false
		get_node("/root/GameAudio").arrange(music.regions)
		return true
	if kind == TIERS:
		var tiers = Wire.monster_tiers(bytes.slice(8))
		if not tiers is Dictionary:
			return false
		monster_tiers = tiers
		return true
	if kind == RULES:
		var rules = Wire.item_rules(bytes.slice(8))
		if not rules is Dictionary:
			return false
		get_node("/root/RegionState").inventory.catalog.rules = rules
		return true
	if kind == 0x840f:
		combat_buffer.append_array(bytes.slice(8))
		return combat_buffer.size() < 4194304
	if kind == 0x8401:
		combat_buffer.append_array(bytes.slice(8))
		var frame = Wire.combat(combat_buffer)
		combat_buffer.clear()
		if not (frame is Dictionary) or not frame.has("heroes"):
			return false
		frame.selection_ack = seq
		combat_frames.append(frame)
		if combat_frames.size() > 32:
			combat_frames.pop_front()
		return true
	if kind == 0x8108:
		return monsters.receive(stream)
	if kind == ZONE_UPDATE:
		return _zone(seq,stream)
	if kind in [0x8201, 0x8203, 0x820f, 0x8214, 0x8215]:
		if transferring:
			return true
		var value: Variant
		if kind == 0x8201:
			value = Wire.inventory(bytes.slice(8))
		elif kind == 0x8203:
			value = Wire.equipment(bytes.slice(8))
		elif kind == 0x820f:
			value = Wire.auction_listings(bytes.slice(8))
		elif kind == 0x8214:
			value = Wire.ground(bytes.slice(8))
		else:
			value = Wire.auction_history(bytes.slice(8))
		if value == null:
			return false
		if kind == 0x8203:
			if not value is Dictionary or not value.has("slots"):
				return false
			if chat and value.has("username"):
				chat.handles[value.id] = value.username
			var look := int(value.get("look",0))
			if not HeroStyle.valid(look):
				return false
			appearances[value.id] = {"worn":state.inventory.catalog.look(value.slots),"look":look}
			if player and value.id == self_id:
				player.set_look(look)
			if peers.has(value.id):
				peers[value.id].set_look(look)
				peers[value.id].apply_inventory(appearances[value.id].worn)
			if chat: chat.social.equipment_changed(value.id)
		elif primary:
			if kind == 0x8201 and value is Dictionary:
				state.inventory.remote.receive_inventory(seq,value)
			elif kind == 0x820f and value is Dictionary:
				state.inventory.remote.receive_listings(value)
			elif kind == 0x8215 and value is Dictionary:
				state.inventory.remote.history_received.emit(value)
			elif kind == 0x8214 and value is Array:
				state.inventory.remote.receive_nearby(value)
			else:
				return false
		return true
	if kind != SNAPSHOT and kind != POSITION_CORRECTION:
		return _lobby_response(kind, stream)
	# EnterWorldSnapshot is the enter or re-enter frame. Later movement
	# updates use EntityPositionCorrection with the same payload.
	if bytes.size() < 23:
		return false
	var tick := stream.get_64()
	var identity := stream.get_32()
	var denied := stream.get_u8() != 0
	var count := stream.get_u16()
	if stream.get_available_bytes() != count * 17 or identity <= 0 or (self_id != 0 and identity != self_id):
		return false
	var positions := {}
	var walkers := {}
	for i in count:
		var id := stream.get_32()
		positions[id] = Vector3(stream.get_32(), stream.get_32(), stream.get_32()) / 1000.0
		var walking := stream.get_u8() != 0
		if walking:
			walkers[id] = true
	if not positions.has(identity) or (not frames.is_empty() and tick <= frames.back().tick):
		return false
	if self_id == 0:
		if player and appearances.has(identity):
			player.set_look(appearances[identity].look)
		_entered()
		if allow_resume:
			_send(TICKET)
		if primary:
			_send(TIERS_REQUEST)
			_send(RULES_REQUEST)
	if retry_until:
		resumed += 1
		retry_until = 0
		if primary:
			state.inventory.remote.bind(self)
			get_tree().paused = false
	self_id = identity
	if primary and chat and not chat.visible and not arena.watching:
		chat.show_history()
		chat.show()
	ack = seq
	if pending_move >= 0 and ((seq-pending_move) & 65535) < 32768:
		pending_move = -1
	# A rejected skill must not swallow a held walk. Ignore old replies
	# once a newer click, key change or skill has superseded the request.
	var skill_reply := seq == skill_sequence
	if skill_reply:
		if denied and seq == sequence:
			player._consumed_keys = Vector3.ZERO
	elif seq == sequence:
		skill_sequence = -1
	rejected = denied and not skill_reply
	last_packet = Time.get_ticks_msec()
	status.text = "Destination blocked" if rejected else ""
	if primary and player:
		motion.confirmed = positions[identity]
	frames.append({"seq": seq, "tick": tick, "points": positions, "active": walkers.has(identity), "walkers": walkers})
	# Retain a second of ordered snapshots for short stalls. Only resync on longer gaps.
	if frames.size() == 1 or tick - clock > 100:
		clock = tick - DELAY

	while frames.size() > 24:
		frames.pop_front()
	return true

func _retry(now: int) -> void:
	if ticket.is_empty() or travel_sequence >= 0 or (retry_until and now >= retry_until):
		_fail("Connection lost. Sign in again to continue.")
		return
	if not retry_until:
		if chat and chat.social.exchange:
			chat.social.exchange.finish()
		if chat and chat.social.loot:
			chat.social.loot.finish()
		interrupt_preview.emit()
		retry_until = now + 13000
		status.text = "Connection lost · Reconnecting…"
		if primary:
			get_tree().paused = true
		frames.clear()
		motion = preload("res://scripts/local_motion.gd").new()
		monsters.frames.clear()
		combat_frames.clear()
		combat_buffer.clear()
		steering = false
		moving = false
		pending_move = -1
		skill_sequence = -1
		retry_at = now + 350
	connected = false
	socket.close()
	if now >= retry_at:
		socket = WebSocketPeer.new()
		last_packet = now
		retry_at = now + 1000
		socket.connect_to_url(endpoint)

func _physics_process(delta: float) -> void:
	if transferring:
		return
	if player and primary and self_id == 0 and get_parent().links_ready:
		get_tree().paused = true
	if waiting_for_address:
		return
	socket.poll()
	var waiting := not connected or self_id != 0 or busy or lobby == null
	if socket.get_ready_state() == WebSocketPeer.STATE_CLOSED or (waiting and Time.get_ticks_msec() - last_packet > 5000):
		_retry(Time.get_ticks_msec())
		return
	if socket.get_ready_state() != WebSocketPeer.STATE_OPEN:
		return
	if not connected:
		connected = true
		socket.set_no_delay(true)
		# The roster format depends on the build on this socket, including
		# when returning to character selection after a reconnect.
		if lobby or retry_until:
			var hello := StreamPeerBuffer.new()
			hello.big_endian = true
			hello.put_32(get_node("/root/Updater").build)
			_send(HELLO,hello.data_array)
		if retry_until:
			if not _send(RESUME,ticket):
				_retry(Time.get_ticks_msec())
			return
		if lobby:
			if primary:
				state.session_server = endpoint
				if state.developer_mode() and not OS.get_cmdline_user_args().has("--temporary-bag"):
					remember_server(endpoint)
			lobby.server_ready()
		status.text = ""
	while socket.get_available_packet_count() > 0:
		if transferring:
			return
		if not _receive(socket.get_packet()):
			_fail("Invalid movement snapshot")
			return
	if transferring or frames.is_empty():
		return
	# Shared timeline for remote actors, combat events and the owner's base pose.
	var buffered := float(frames.back().tick) - clock
	var rate := clampf(1.0 + (buffered - DELAY + 2.0) * 0.02, 0.90, 1.30 if buffered > 15 else 1.10)
	clock = minf(clock + delta * 100.0 * rate, frames.back().tick)
	if primary and not monsters.frames.is_empty():
		monsters.render(get_parent(),clock,delta,combat_frames)
	while frames.size() > 1 and frames[1].tick <= clock:
		frames.pop_front()
	var a := frames[0]
	var b := frames[mini(1, frames.size() - 1)]
	var weight := clampf((clock - a.tick) / maxf(1, b.tick - a.tick), 0, 1)
	# After a join or a short stall, an entire approach can fit between two
	# stationary snapshots. Keep the pending NPC interaction until playback
	# has consumed the intervening walk, even if the server already arrived.
	moving = ack != sequence or frames.any(func(frame): return frame.active)
	for id in peers.keys():
		if not a.points.has(id):
			peers[id].queue_free()
			peers.erase(id)
			appearances.erase(id)
			if chat and chat.social.profile_id == id: chat.social.cancel()
	for id in a.points:
		var pos: Vector3 = a.points[id]
		pos = pos.lerp(b.points.get(id, pos), weight)
		if id != self_id and not peers.has(id):
			var remote: CharacterBody3D = load("res://player.tscn").instantiate()
			remote.preview_only = true
			remote.collision_layer = 1 << 19 # selection rays only
			remote.set_meta("peer_id",id)
			remote.set_meta("presentation_clock",self)
			remote.collision_mask = 0
			get_parent().add_child(remote)
			remote.global_position = pos
			peers[id] = remote
			if appearances.has(id):
				remote.set_look(appearances[id].look)
				remote.apply_inventory(appearances[id].worn)
		var actor: CharacterBody3D = player if id == self_id else peers[id]
		var active: bool = a.walkers.has(id)
		var facing_step := Vector3.INF
		if primary and id == self_id:
			pos = motion.render(actor.global_position, pos, a.seq, active, clock >= frames.back().tick,
				delta, actor.defeated or actor.bone_bound or arena.watching)
			facing_step = motion.facing_step
		actor.apply_server_position(pos, delta, active and Time.get_ticks_msec() - last_packet < 750, facing_step)
