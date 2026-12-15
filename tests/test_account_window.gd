extends SceneTree
## Exercise the actual modal and binary packet reader without a socket or database.
class Fixture:
	extends "res://scripts/movement_client.gd"
	var sent := 0
	var payload := PackedByteArray()

	func _send(kind: int, body := PackedByteArray()) -> bool:
		sent = kind
		payload = body
		return true

	func feed(kind: int, body: StreamPeerBuffer) -> bool:
		var frame := StreamPeerBuffer.new()
		frame.big_endian = true
		frame.put_u16(body.get_size() + 8)
		frame.put_u16(1)
		frame.put_u16(kind)
		frame.put_u16(_checksum(body.data_array, kind, 1))
		frame.put_data(body.data_array)
		return _receive(frame.data_array)

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var client := Fixture.new()
	root.add_child(client)
	client.set_physics_process(false)
	client.process_mode = Node.PROCESS_MODE_ALWAYS
	client.connected = true
	client.region_code = 2
	client.add_child(client.hud)
	client.hud.add_child(client.status)
	var window := preload("res://scripts/account_window.gd").new()
	window.client = client
	client.lobby = window
	client.hud.add_child(window)
	paused = true
	await process_frame
	window.user.text = "Ranger"
	window.password.text = "sample"
	window.submit(false)
	if client.sent != 1 or not window.password.secret or not window.password.text.is_empty():
		return fail("Login submission")
	var reply := StreamPeerBuffer.new()
	reply.big_endian = true
	reply.put_u8(0)
	client._put_text(reply, "Try again")
	reply.put_64(10)
	if not client.feed(0x8001, reply) or client.busy or window.notice.text != "Try again":
		return fail("Failed login feedback")
	reply.clear()
	reply.put_u8(1)
	client._put_text(reply, "Welcome")
	reply.put_64(20)
	if not client.feed(0x8001, reply):
		return fail("Login response")
	reply.clear()
	client._put_text(reply, "Choose")
	reply.put_u8(2)
	for id in [1, 2]:
		reply.put_32(id)
		client._put_text(reply, "Player%d" % id)
		reply.put_u8(id)
	if not client.feed(0x8002, reply) or window.roster.item_count != 2:
		return fail("Character list")
	await process_frame
	await process_frame
	if window.column.position.y + window.column.size.y > window.window.size.y or not window.can_process():
		return fail("Roster outside panel or paused")
	window._choose()
	if client.sent != 2 or client.payload != PackedByteArray([0, 0, 0, 2]):
		return fail("Character selection payload")
	paused = false
	client.queue_free()
	await process_frame
	print("ACCOUNT_UI_OK")
	quit()

func fail(reason: String) -> void:
	push_error(reason)
	quit(1)
