extends "res://scripts/rpg_dialog.gd"
## Presentation for the fixed quest stages. The Java session owns every decision.
signal service_requested(npc: int)
var client: Node
var npc := 0
var npc_title := ""
var has_service := false
var entries: Array = []
var current: Dictionary = {}
var busy := false
var notice := ""

func _ready() -> void:
	super()
	chosen.connect(_choice)

func start(id: int, title: String, can_service: bool) -> void:
	npc = id
	npc_title = title
	has_service = can_service
	current = {}
	busy = false
	if not client.quests_changed.is_connected(_on_quests):
		client.quests_changed.connect(_on_quests)
	_refresh()

func _on_quests(_view: Dictionary) -> void:
	if not visible or not busy:
		return
	busy = false
	_refresh()

func _refresh() -> void:
	notice = String(client.quest_data.get("message", ""))
	client.quest_data.erase("message")
	entries = client.quest_entries(npc)
	# Keep the speaker's completion line visible even as new offers unlock.
	if not current.is_empty():
		for entry in entries:
			if entry.quest == current.quest and entry.stage in ["done", "progress"]:
				_show_entry(entry)
				return
	if entries.is_empty():
		hide()
		return
	if entries.size() == 1:
		_show_entry(entries[0])
	else:
		_show_list()

func _show_list() -> void:
	GameAudio.stop_voice()
	var choices: Array = []
	# Talking grants credit on open. Show advice even if this NPC also
	# has other quests and the player never opens the individual entry.
	var lines := PackedStringArray()
	for i in entries.size():
		var entry: Dictionary = entries[i]
		if entry.stage == "objective":
			var objective := _objective(client.quest_definition(entry.quest),entry.objective)
			var line := String(objective.get("dialogue",{}).get("text",""))
			if not line.is_empty():
				lines.append(line)
		var rank := {"offer": "!  Offer", "turnin": "!  Turn in", "objective": "Continue",
			"progress": "In progress", "done": "Completed"}
		choices.append({"id": "entry|" + str(i),
			"text": rank.get(entry.stage, "Quest") + "  ·  " + _title(entry.quest)})
	if has_service:
		choices.append({"id": "service", "text": "Use other services"})
	choices.append({"id": "leave", "text": "Farewell."})
	present(npc_title, _notice() + ("What do you need?" if lines.is_empty() else "\n".join(lines)), choices, 610)

func _show_entry(entry: Dictionary) -> void:
	current = entry
	var def: Dictionary = client.quest_definition(entry.quest)
	var stage: String = entry.stage
	var text := ""
	var slot := stage
	match stage:
		"offer":
			text = def.get("dialogue", {}).get("offer", {}).get("text", "")
		"progress":
			text = def.get("dialogue", {}).get("progress", {}).get("text", "")
		"turnin":
			text = def.get("dialogue", {}).get("turnin", {}).get("text", "")
		"done":
			text = def.get("dialogue", {}).get("done", {}).get("text", "")
		"objective":
			var objective: Dictionary = _objective(def, entry.objective)
			text = objective.get("dialogue", {}).get("text", def.get("dialogue", {}).get("progress", {}).get("text", ""))
			slot = "objective_" + entry.objective
	var choices: Array = []
	match stage:
		"offer":
			choices.append({"id": "accept|" + entry.quest, "text": "Accept quest  ·  " + _title(entry.quest)})
		"turnin":
			choices.append({"id": "turnin|" + entry.quest, "text": "Turn in  ·  " + _title(entry.quest)})
		"objective", "progress":
			choices.append({"id": "leave", "text": "Continue."})
	if has_service:
		choices.append({"id": "service", "text": "Use other services"})
	if stage == "offer" or stage == "turnin":
		choices.append({"id": "leave", "text": "Not now."})
	elif stage == "done":
		choices.append({"id": "leave", "text": "Farewell."})
	present(npc_title, _notice() + text, choices, 600)
	GameAudio.play_voice(entry.quest, slot)

func _title(quest: String) -> String:
	return String(client.quest_definition(quest).get("title", quest))

func _objective(def: Dictionary, id: String) -> Dictionary:
	for objective in def.get("objectives", []):
		if objective.get("id", "") == id:
			return objective
	return {}

func _notice() -> String:
	if notice == "":
		return ""
	var text := notice + "\n\n"
	notice = ""
	return text

func choose(index: int) -> void:
	if not visible or index < 0 or index >= options.size() or options[index].get("disabled", false):
		return
	var id: Variant = options[index].id
	if id is String and (id.begins_with("accept|") or id.begins_with("turnin|")):
		GameAudio.stop_voice()
		_send_action(id)
		return
	GameAudio.stop_voice()
	super.choose(index)

func cancel() -> void:
	GameAudio.stop_voice()
	super.cancel()

func _send_action(id: String) -> void:
	var parts := id.split("|")
	var revision := int(client.quest_data.get("revision", -1))
	busy = true
	for child in stack.get_children():
		if child is Button:
			child.disabled = true
	var sent: bool = false
	if parts[0] == "accept":
		sent = client.accept_quest(parts[1], npc, revision)
	else:
		sent = client.complete_quest(parts[1], npc, revision)
	if not sent:
		busy = false
		present(npc_title, "Could not reach the server.", [{"id": "leave", "text": "Farewell."}], 520)

func _choice(id: Variant) -> void:
	if id == "service":
		service_requested.emit(npc)
	elif String(id).begins_with("entry|"):
		var index := int(String(id).trim_prefix("entry|"))
		if index >= 0 and index < entries.size():
			_show_entry(entries[index])
	# "leave" closes through RpgDialog.choose before this callback.
