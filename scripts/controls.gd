extends Node
## Default keys are stable action IDs. Swapping two bindings keeps every action reachable.
signal bindings_changed
signal window_positions_reset
signal gm_changed
## Set by the server for game master accounts. Offline: start with -- --gm.
var gm := false:
	set(value):
		if gm != value:
			gm = value
			gm_changed.emit()
## Walking with keys and the free camera belong to game masters.
const GM_ONLY := [KEY_W,KEY_A,KEY_S,KEY_D,KEY_F,KEY_UP,KEY_DOWN,KEY_LEFT,KEY_RIGHT]
var window_positions := {}
const FILE := "user://settings.cfg"
const ACTIONS := {
	KEY_1:"Attack", KEY_2:"Weapon skill", KEY_3:"Shield skill", KEY_4:"Helmet skill",
	KEY_5:"Chest skill", KEY_6:"Leg skill", KEY_7:"Boot skill", KEY_X:"Clear target / stop",
	KEY_W:"Forward", KEY_A:"Left", KEY_S:"Back", KEY_D:"Right", KEY_SPACE:"Jump",
	KEY_SHIFT:"Sprint", KEY_CTRL:"Sprint alternate", KEY_E:"Interact", KEY_N:"Interact alternate",
	KEY_L:"Collect loot", KEY_I:"Inventory", KEY_O:"Inventory alternate", KEY_Q:"Quest log", KEY_M:"World map",
	KEY_J:"Challenge to duel", KEY_F6:"Accept duel", KEY_F7:"Decline duel",
	KEY_ENTER:"Chat", KEY_KP_ENTER:"Chat alternate", KEY_SLASH:"Chat command",
	KEY_F11:"Fullscreen", KEY_F9:"Cycle graphics", KEY_F:"Free camera", KEY_G:"Toggle gate",
	KEY_TAB:"Cycle targets", KEY_F8:"Cycle region", KEY_8:"First region", KEY_9:"Second region",
	KEY_UP:"Camera forward", KEY_DOWN:"Camera back", KEY_LEFT:"Camera left", KEY_RIGHT:"Camera right",
	KEY_ALT:"Show loot contents (hold)"
}
var keys := {}
var quality := 0
## Clear of Godot's key codes. Its special keys start at 0x400000, so with that
## base the right button was the same number as Tab.
const MOUSE_BASE := 0x410000
const OLD_MOUSE_BASE := 0x400000
const MOUSE := {2:"RMB",3:"MMB",8:"Mouse 4",9:"Mouse 5"}
var options := {"bar_effects":true,"particles":true,"fullscreen":false,"camera_shake":true,"hit_flash":true}
var ui_scale := 100
var volumes := {"Master":100,"Ambient":100,"Music":100,"Effects":100}

func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	gm = args.has("--gm") or args.has("--free-camera")
	var cfg := ConfigFile.new()
	cfg.load(FILE)
	if cfg.has_section("windows"):
		for id in cfg.get_section_keys("windows"):
			var point = cfg.get_value("windows",id)
			if point is Vector2 and point.is_finite():
				window_positions[id] = point
	for id in ACTIONS:
		var code = cfg.get_value("keys",str(id),id)
		if not cfg.has_section_key("keys","mouse_base") and typeof(code)==TYPE_INT and code!=id and MOUSE.has(code-OLD_MOUSE_BASE):
			code += MOUSE_BASE-OLD_MOUSE_BASE
		# Older profiles may already use Alt. Keep their custom bindings.
		if id == KEY_ALT and not cfg.has_section_key("keys",str(id)) and keys.values().has(code):
			for candidate in range(KEY_Z, KEY_A-1, -1):
				if not keys.values().has(candidate):
					code = candidate
					break
		if typeof(code)!=TYPE_INT or not allowed(code) or keys.values().has(code):
			keys.clear()
			break
		keys[id] = code
	set_ui_scale(int(cfg.get_value("graphics","ui_scale",100)))
	quality = clampi(int(cfg.get_value("graphics","level",0)),0,2)
	for option in options:
		options[option] = cfg.get_value("options",option,options[option])
	if options.fullscreen:
		get_window().mode = Window.MODE_FULLSCREEN
	for bus in volumes:
		if AudioServer.get_bus_index(bus)<0:
			AudioServer.add_bus()
			AudioServer.set_bus_name(AudioServer.bus_count-1,bus)
		volume(bus,int(cfg.get_value("audio",bus,100)))
	get_tree().node_added.connect(_route)

func _route(node: Node) -> void:
	if node is GPUParticles3D or node is CPUParticles3D or node.is_in_group("particle_emitters"):
		node.add_to_group("particle_emitters")
		_particles(node)
	if node is AudioStreamPlayer or node is AudioStreamPlayer3D or node is AudioStreamPlayer2D:
		if node.bus == &"Master":
			node.bus = &"Effects"

func volume(bus: String, percent: int) -> void:
	volumes[bus] = clampi(percent,0,100)
	var index := AudioServer.get_bus_index(bus)
	AudioServer.set_bus_mute(index,volumes[bus]==0)
	AudioServer.set_bus_volume_db(index,linear_to_db(maxf(.001,volumes[bus]*.01)))

func set_ui_scale(percent: int) -> void:
	ui_scale = clampi(percent,65,125)
	get_window().content_scale_factor = ui_scale * .01

func reset_window_positions() -> void:
	window_positions.clear()
	window_positions_reset.emit()
	save()

func save() -> void:
	var cfg := ConfigFile.new()
	for id in ACTIONS:
		cfg.set_value("keys",str(id),key(id))
	cfg.set_value("keys","mouse_base",MOUSE_BASE)
	for bus in volumes:
		cfg.set_value("audio",bus,volumes[bus])
	for option in options:
		cfg.set_value("options",option,options[option])
	cfg.set_value("graphics","level",quality)
	cfg.set_value("graphics","ui_scale",ui_scale)
	for id in window_positions:
		cfg.set_value("windows",id,window_positions[id])
	if cfg.save(FILE)!=OK:
		push_warning("Unable to save settings")

func key(id: int) -> int:
	return keys.get(id,id)

func label(id: int) -> String:
	return binding_name(key(id))

func held(id: int) -> bool:
	if not gm and id in GM_ONLY:
		return false
	return not get_tree().has_group("rpg_modal") and (Input.is_mouse_button_pressed(key(id)-MOUSE_BASE) if MOUSE.has(key(id)-MOUSE_BASE) else Input.is_key_pressed(key(id)))

func original(code: int) -> int:
	for id in ACTIONS:
		if key(id)==code:
			return id
	return 0

func slot(code: int) -> int:
	for i in 7:
		if key(KEY_1+i)==code:
			return i
	return -1

func allowed(code: int) -> bool:
	return MOUSE.has(code-MOUSE_BASE) or code>0 and code!=KEY_UNKNOWN and code!=KEY_ESCAPE and not OS.get_keycode_string(code).is_empty()

func bind_key(id: int, code: int) -> String:
	if not ACTIONS.has(id) or not allowed(code):
		return "Choose another key."
	var message: String = "Assigned "+binding_name(code)+" to "+ACTIONS[id]
	for other in ACTIONS:
		if other!=id and key(other)==code:
			keys[other] = key(id)
			message = "Swapped with "+ACTIONS[other]
			break
	keys[id] = code
	bindings_changed.emit()
	save()
	return message

func binding_name(code: int) -> String:
	if MOUSE.has(code-MOUSE_BASE):
		return MOUSE[code-MOUSE_BASE]
	return OS.get_keycode_string(code)

func _particles(node: Node) -> void:
	if not options.particles and node.visible:
		node.set_meta("hidden_by_settings",true)
		node.hide()
	elif options.particles and node.has_meta("hidden_by_settings"):
		node.remove_meta("hidden_by_settings")
		node.show()

func change(option: String, enabled: bool) -> void:
	options[option] = enabled
	if option=="particles":
		for emitter in get_tree().get_nodes_in_group("particle_emitters"):
			_particles(emitter)
	save()
