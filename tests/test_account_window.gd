extends SceneTree
## Exercise the actual modal and binary packet reader without a socket or database.
const Style := preload("res://scripts/hero_style.gd")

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
		var worn := {"main_hand":["arming_sword",1]} if id == 1 else {
			"main_hand":["scythe",6], "helmet":["mail_coif",3], "back":["cape",4]}
		reply.put_u8(worn.size())
		for slot in worn:
			client._put_text(reply, slot)
			client._put_text(reply, worn[slot][0])
			reply.put_u8(worn[slot][1])
	if not client.feed(0x8002, reply) or window.roster.item_count != 2:
		return fail("Character list")
	await process_frame
	await process_frame
	if window.column.position.y + window.column.size.y > window.window.size.y or not window.can_process():
		return fail("Roster outside panel or paused")
	var model = window.portrait.mannequin
	if model.equipment.main_hand != ["scythe",6] or model.equipment.back != ["cape",4] or model.equipment.helmet != ["mail_coif",3]:
		return fail("Saved equipment")
	var old_weapon = model._weapon
	window.roster.item_selected.emit(0)
	if is_instance_valid(old_weapon) or model.equipment != {"main_hand":["arming_sword",1]}:
		return fail("Stale gear after switching characters")
	reply.put_32(0)
	reply.put_32(0x44745432)
	if not client.feed(0x8002,reply) or model.look!=0x44745432 or model._sk.get_node("Hair").visible:
		return fail("Custom appearance with gear")
	window._begin()
	var c := window.creator
	if not c.visible or model.look!=0 or not model._sk.get_node("Hair").visible:
		return fail("Draft inherited another hero's equipment or appearance")
	c.character.text = "Bad name"
	c.create.pressed.emit()
	if client.busy or not c.feedback.text.contains("3–24"):
		return fail("Invalid character name")
	var skeleton = model._sk
	var animation = model._ap
	for frame in 3:
		c._preset(frame)
		for i in 8:
			for field in range(1,Style.OPTIONS.size()):
				c._choose(field,i%Style.OPTIONS[field].size())
			if not Style.valid(c.code) or model.look!=c.code or Style.value(c.code,0)!=frame:
				return fail("Appearance selection")
			for key in ["Body","Face","Hair","Extra"]:
				if key=="Extra" and Style.value(c.code,Style.EXTRA)==0:
					continue
				var part: MeshInstance3D = skeleton.get_node(key)
				if not part.mesh or not part.skin or part.get_node(part.skeleton)!=skeleton:
					return fail("Unbound mesh "+key)
	if skeleton!=model._sk or animation!=model._ap:
		return fail("Rebuilt rig while changing styles")
	c._randomize()
	if not Style.valid(c.code) or model.look!=c.code:
		return fail("Random appearance")
	window._back()
	if c.visible or model.look!=0x44745432:
		return fail("Cancelled draft replaced hero")
	window.roster.item_selected.emit(0)
	if model.look!=0 or skeleton.get_node("Extra").mesh or skeleton.get_node("Eyes").material_override:
		return fail("Custom features leaked onto classic hero")
	window.roster.item_selected.emit(1)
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
