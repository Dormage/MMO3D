extends SceneTree
## godot --headless --path . --script tests/test_quest_client.gd
## Loads the client after autoloads so the script can run without the main scene.
const Wire := preload("res://scripts/wire.gd")

class StubConnection extends Node:
	var REGIONS := {"town": 1}
	var region_code := 1
	var self_id := 1
	var sent: Array = []
	func _send(kind: int, body := PackedByteArray()) -> bool:
		sent.append([kind, body])
		return true

func _initialize() -> void:
	_probe.call_deferred()

func _probe() -> void:
	var Client = load("res://scripts/inventory_client.gd")
	var c = Client.new()
	root.add_child(c)
	var port = Client.ServerPort.new()
	var stub = StubConnection.new()
	port.connection = stub
	c.start("", port)
	port.quests_received.emit({
		"revision": 3,
		"available": ["offer"],
		"definitions": {
			"offer": {"giver": {"region": "town", "npc": 106}, "turnin": {"region": "town", "npc": 106},
				"objectives": [{"id": "talk", "type": "talk", "to": {"region": "town", "npc": 107}}]},
			"active": {"giver": {"region": "town", "npc": 106}, "turnin": {"region": "town", "npc": 106},
				"objectives": [{"id": "talk", "type": "talk", "to": {"region": "town", "npc": 107}}]},
			"done": {"giver": {"region": "town", "npc": 106}, "turnin": {"region": "town", "npc": 106}, "objectives": []}
		},
		"states": {
			"active": {"state": "active", "ready": false, "objectives": {"talk": {"complete": false}}},
			"done": {"state": "completed", "ready": true, "objectives": {}}
		}
	})
	var here_stages: Array = c.quest_entries(106).map(func(row): return row.stage)
	var there_stages: Array = c.quest_entries(107).map(func(row): return row.stage)
	here_stages.sort()
	there_stages.sort()
	var ok: bool = here_stages == ["done", "offer", "progress"] and there_stages == ["objective"]
	ok = ok and c.quest_definition("active").has("objectives") and c.quest_state("active").state == "active"
	ok = ok and c.open_quest_npc(106) and c.accept_quest("offer", 106, 3) and c.complete_quest("offer", 106, 3)
	ok = ok and stub.sent[-3] == [Client.ServerPort.OPEN_NPC, Wire.open_npc(106)]
	ok = ok and stub.sent[-2] == [Client.ServerPort.QUEST_ACCEPT, Wire.quest("offer", 106, 3)]
	ok = ok and stub.sent[-1] == [Client.ServerPort.QUEST_COMPLETE, Wire.quest("offer", 106, 3)]
	if not ok:
		push_error("Online quest stage or request mapping failed")
		c.queue_free()
		stub.free()
		quit(1)
		return
	print("QUEST_CLIENT_OK")
	c.queue_free()
	stub.free()
	quit(0)
