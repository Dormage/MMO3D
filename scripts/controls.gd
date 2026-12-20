extends Node
## Default keys are stable action IDs. Swapping two bindings keeps every action reachable.
signal bindings_changed
const FILE := "user://settings.cfg"
const ACTIONS := {
	KEY_1:"Attack", KEY_2:"Weapon skill", KEY_3:"Shield skill", KEY_4:"Helmet skill",
	KEY_5:"Chest skill", KEY_6:"Leg skill", KEY_7:"Boot skill", KEY_X:"Clear target / stop",
	KEY_W:"Forward", KEY_A:"Left", KEY_S:"Back", KEY_D:"Right", KEY_SPACE:"Jump",
	KEY_SHIFT:"Sprint", KEY_CTRL:"Sprint alternate", KEY_E:"Interact", KEY_N:"Interact alternate",
	KEY_L:"Collect loot", KEY_I:"Inventory", KEY_O:"Inventory alternate", KEY_Q:"Quest log",
	KEY_J:"Challenge to duel", KEY_F6:"Accept duel", KEY_F7:"Decline duel",
	KEY_ENTER:"Chat", KEY_KP_ENTER:"Chat alternate", KEY_SLASH:"Chat command",
	KEY_F11:"Fullscreen", KEY_F9:"Cycle graphics", KEY_F:"Free camera", KEY_G:"Toggle gate",
	KEY_TAB:"Cycle targets", KEY_F8:"Cycle region", KEY_8:"First region", KEY_9:"Second region",
	KEY_UP:"Camera forward", KEY_DOWN:"Camera back", KEY_LEFT:"Camera left", KEY_RIGHT:"Camera right"
}
var keys := {}
var quality := 0
var volumes := {"Music":100,"Effects":100}

func _ready() -> void:
	var cfg := ConfigFile.new()
	cfg.load(FILE)
	for id in ACTIONS:
		var code = cfg.get_value("keys",str(id),id)
		if typeof(code)!=TYPE_INT or not allowed(code) or keys.values().has(code):
			keys.clear()
			break
		keys[id] = code
	quality = clampi(int(cfg.get_value("graphics","level",0)),0,2)
	for bus in volumes:
		AudioServer.add_bus()
		AudioServer.set_bus_name(AudioServer.bus_count-1,bus)
		volume(bus,int(cfg.get_value("audio",bus,100)))
	get_tree().node_added.connect(_route)

func _route(node: Node) -> void:
	if node is AudioStreamPlayer or node is AudioStreamPlayer3D or node is AudioStreamPlayer2D:
		if node.bus == &"Master":
			node.bus = &"Effects"

func volume(bus: String, percent: int) -> void:
	volumes[bus] = clampi(percent,0,100)
	var index := AudioServer.get_bus_index(bus)
	AudioServer.set_bus_mute(index,volumes[bus]==0)
	AudioServer.set_bus_volume_db(index,linear_to_db(maxf(.001,volumes[bus]*.01)))

func save() -> void:
	var cfg := ConfigFile.new()
	for id in ACTIONS:
		cfg.set_value("keys",str(id),key(id))
	for bus in volumes:
		cfg.set_value("audio",bus,volumes[bus])
	cfg.set_value("graphics","level",quality)
	if cfg.save(FILE)!=OK:
		push_warning("Unable to save settings")

func key(id: int) -> int:
	return keys.get(id,id)

func label(id: int) -> String:
	return OS.get_keycode_string(key(id))

func held(id: int) -> bool:
	return not get_tree().has_group("rpg_modal") and Input.is_key_pressed(key(id))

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
	return code>0 and code!=KEY_UNKNOWN and code!=KEY_ESCAPE and not OS.get_keycode_string(code).is_empty()

func bind_key(id: int, code: int) -> String:
	if not ACTIONS.has(id) or not allowed(code):
		return "Choose another key."
	var message: String = "Assigned "+OS.get_keycode_string(code)+" to "+ACTIONS[id]
	for other in ACTIONS:
		if other!=id and key(other)==code:
			keys[other] = key(id)
			message = "Swapped with "+ACTIONS[other]
			break
	keys[id] = code
	bindings_changed.emit()
	save()
	return message
