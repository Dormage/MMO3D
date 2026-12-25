extends Node
## Per-category overhead nameplate visibility. The Java client uses the same
## categories and modes, stored in a local JSON file.

enum Visibility { ALWAYS, ON_TARGET, NEVER, OUT_OF_COMBAT, IN_COMBAT }
enum HpBar { ALWAYS, ON_TARGET, NEVER, OUT_OF_COMBAT, IN_COMBAT, WHEN_NOT_FULL }
enum Category { SELF, OTHER_PLAYER, MOB, NPC, TARGET }

const FILE := "user://nameplate_settings.json"
const CATEGORIES := [Category.SELF, Category.OTHER_PLAYER, Category.MOB, Category.NPC, Category.TARGET]
const CATEGORY_KEYS := ["self", "other_player", "mob", "npc", "target"]
const VISIBILITY_NAMES := ["ALWAYS", "ON_TARGET", "NEVER", "OUT_OF_COMBAT", "IN_COMBAT"]
const HP_BAR_NAMES := ["ALWAYS", "ON_TARGET", "NEVER", "OUT_OF_COMBAT", "IN_COMBAT", "WHEN_NOT_FULL"]
const VISIBILITY_LABELS := ["Always", "On target", "Never", "Out of combat", "In combat"]
const HP_BAR_LABELS := ["Always", "On target", "Never", "Out of combat", "In combat", "When damaged"]

var settings := {}


func _ready() -> void:
	reset_to_defaults(false)
	load_settings()


func defaults() -> Dictionary:
	return {
		Category.SELF: {"name": Visibility.NEVER, "subtitle": Visibility.NEVER, "hp": HpBar.WHEN_NOT_FULL},
		Category.OTHER_PLAYER: {"name": Visibility.ALWAYS, "subtitle": Visibility.ALWAYS, "hp": HpBar.WHEN_NOT_FULL},
		Category.MOB: {"name": Visibility.ON_TARGET, "subtitle": Visibility.ON_TARGET, "hp": HpBar.ON_TARGET},
		Category.NPC: {"name": Visibility.ALWAYS, "subtitle": Visibility.ALWAYS, "hp": HpBar.WHEN_NOT_FULL},
		Category.TARGET: {"name": Visibility.OUT_OF_COMBAT, "subtitle": Visibility.OUT_OF_COMBAT, "hp": HpBar.ALWAYS},
	}


func reset_to_defaults(write := true) -> void:
	settings = defaults()
	if write:
		save()


func change(category: int, field: String, value: int) -> void:
	var block: Dictionary = settings[category]
	block[field] = value
	settings[category] = block
	save()


func show_name(category: int, is_target: bool, in_combat: bool) -> bool:
	return _visibility(int(settings[category]["name"]), is_target, in_combat)


func show_subtitle(category: int, is_target: bool, in_combat: bool) -> bool:
	return _visibility(int(settings[category]["subtitle"]), is_target, in_combat)


func show_hp(category: int, is_target: bool, in_combat: bool, current: int, maximum: int) -> bool:
	if maximum <= 0:
		return false
	return _hp_bar(int(settings[category]["hp"]), is_target, in_combat, current, maximum)


func save() -> void:
	var data := {}
	for category in CATEGORIES:
		var block: Dictionary = settings[category]
		data[CATEGORY_KEYS[category]] = {
			"name": VISIBILITY_NAMES[int(block["name"])],
			"subtitle": VISIBILITY_NAMES[int(block["subtitle"])],
			"hpBar": HP_BAR_NAMES[int(block["hp"])],
		}
	var file := FileAccess.open(FILE, FileAccess.WRITE)
	if file == null:
		push_warning("Unable to save nameplate settings")
		return
	file.store_string(JSON.stringify(data, "  ") + "\n")


func load_settings() -> void:
	if not FileAccess.file_exists(FILE):
		return
	var file := FileAccess.open(FILE, FileAccess.READ)
	if file == null:
		push_warning("Unable to read nameplate settings")
		return
	var parsed = JSON.parse_string(file.get_as_text())
	if not parsed is Dictionary:
		push_warning("Ignoring invalid nameplate settings")
		return
	for category in CATEGORIES:
		var block = parsed.get(CATEGORY_KEYS[category])
		if not block is Dictionary:
			continue
		var current: Dictionary = settings[category]
		settings[category] = {
			"name": _visibility_mode(block.get("name"), current["name"]),
			"subtitle": _visibility_mode(block.get("subtitle"), current["subtitle"]),
			"hp": _hp_bar_mode(block.get("hpBar"), current["hp"]),
		}


func _visibility(mode: int, is_target: bool, in_combat: bool) -> bool:
	match mode:
		Visibility.ALWAYS:
			return true
		Visibility.ON_TARGET:
			return is_target
		Visibility.NEVER:
			return false
		Visibility.OUT_OF_COMBAT:
			return not in_combat
		Visibility.IN_COMBAT:
			return in_combat
	return false


func _hp_bar(mode: int, is_target: bool, in_combat: bool, current: int, maximum: int) -> bool:
	match mode:
		HpBar.ALWAYS:
			return true
		HpBar.ON_TARGET:
			return is_target
		HpBar.NEVER:
			return false
		HpBar.OUT_OF_COMBAT:
			return not in_combat
		HpBar.IN_COMBAT:
			return in_combat
		HpBar.WHEN_NOT_FULL:
			return current < maximum
	return false


func _visibility_mode(value: Variant, fallback: int) -> int:
	var index := VISIBILITY_NAMES.find(str(value).to_upper())
	return index if index >= 0 else fallback


func _hp_bar_mode(value: Variant, fallback: int) -> int:
	var index := HP_BAR_NAMES.find(str(value).to_upper())
	return index if index >= 0 else fallback
