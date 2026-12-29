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
	client.endpoint = client.DEFAULT_SERVER
	client.region_code = 2
	client.add_child(client.hud)
	client.hud.add_child(client.status)
	var window := preload("res://scripts/account_window.gd").new()
	window.client = client
	client.lobby = window
	client.hud.add_child(window)
	paused = true
	await process_frame
	window.server.text = client.endpoint
	window.server_ready()
	if window.server.is_visible_in_tree() or window.notice.text.contains("wss://"):
		return fail("Public login exposed connection details")
	if not await _settings(window):
		return fail("Settings on the login screen")
	window.switch_mode.pressed.emit()
	window.user.text = "x"
	window.password.text = "sample"
	window.proceed.pressed.emit()
	if client.sent or not window.notice.text.contains("3–24"):
		return fail("Registration validation")
	window.reveal.button_pressed = true
	if window.password.secret:
		return fail("Reveal password")
	window.switch_mode.pressed.emit()
	if not window.password.secret or window.proceed.text != "Sign in":
		return fail("Return to sign in")
	client._fail("Connection lost")
	if not window.unavailable or window.proceed.text != "Retry connection" or window.notice.text.contains("invoid.si"):
		return fail("Missing public retry or leaked endpoint")
	client.connected = true
	window.server_ready()
	window.user.text = "Ranger"
	window.password.text = "sample"
	window.password.text_submitted.emit(window.password.text)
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
	if not client.feed(0x8002, reply) or window.select.cards.size() != 2 or window.window.visible:
		return fail("Character list")
	await process_frame
	await process_frame
	var select = window.select
	for part in [select.cards[1],select.enter,select.details,select.switch_account]:
		if not select.get_global_rect().encloses(part.get_global_rect()):
			return fail("Character selection does not fit")
	if select.chosen != 1 or not window.can_process():
		return fail("No hero chosen or paused")
	var model = select.portrait.mannequin
	if model.equipment.main_hand != ["scythe",6] or model.equipment.back != ["cape",4] or model.equipment.helmet != ["mail_coif",3]:
		return fail("Saved equipment")
	if not await _turntable(select):
		return fail("Character preview moved, clipped or covered the UI during rotation")
	for icon in select.gear.get_children():
		if icon.get_meta("inspect_item").is_empty() == icon.tooltip_text.is_empty():
			return fail("Worn items show their card, empty slots a hint")
	var old_weapon = model._weapon
	select.cards[0].pressed.emit()
	if is_instance_valid(old_weapon) or model.equipment != {"main_hand":["arming_sword",1]}:
		return fail("Stale gear after switching characters")
	reply.put_32(0)
	reply.put_32(0x44745432)
	if not client.feed(0x8002,reply) or model.look!=0x44745432 or model._sk.get_node("Hair").visible:
		return fail("Custom appearance with gear")
	window._begin()
	var hero = model
	var c := window.creator
	if c.visible or not window.origins.visible:
		return fail("Missing home selection")
	window.origins.pins.desert.button.pressed.emit()
	await window.origins.transition.finished
	if c.home.text != "Ashkari Bazaar":
		return fail("Wrong home city")
	model = window.portrait.mannequin
	if model._weapon != null or select.visible:
		return fail("New hero holds a weapon or the selection stayed open")
	if not c.visible or model.look!=0 or model.equipment.has("helmet"):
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
			if not skeleton.has_node("Face"):
				continue # The classic look is one mesh until something changes.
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
	c.character.text = "Ranger"
	var draft := c.code
	window._back()
	window.origins.pins.town.button.pressed.emit()
	await window.origins.transition.finished
	if c.character.text != "Ranger" or c.code != draft or c.home.text != "Greenmarch":
		return fail("Lost draft while changing cities")
	window._create()
	if client.sent != 6 or client.payload[-5] != 1:
		return fail("Wrong home in character creation request")
	client.busy = false
	window.show_roster("Duplicate",window.heroes)
	window._back()
	window.origins.back.pressed.emit()
	model = hero
	skeleton = model._sk
	if c.visible or not select.visible or model.look!=0x44745432:
		return fail("Cancelled draft replaced hero")
	select.cards[0].pressed.emit()
	if model.look!=0 or skeleton.get_node("Extra").mesh or skeleton.get_node("Eyes").material_override:
		return fail("Custom features leaked onto classic hero")
	select.cards[1].pressed.emit()
	select.enter.pressed.emit()
	if client.sent != 2 or client.payload != PackedByteArray([0, 0, 0, 2]):
		return fail("Character selection payload")
	client.busy = false
	window.show_roster("Choose",[{"id":3,"name":"Bare","region":1,"look":0,"worn":{}}])
	if model._weapon != null:
		return fail("Empty hands")
	paused = false
	client.queue_free()
	await process_frame
	print("ACCOUNT_UI_OK")
	quit()

func _turntable(select: Control) -> bool:
	var portrait: TextureRect = select.portrait
	if portrait.get_index() >= select.ui.get_index():
		return false
	var cam: Camera3D = portrait.preview.get_camera_3d()
	var bounds := Rect2(Vector2.ZERO,portrait.preview.size)
	var base := cam.unproject_position(Vector3.ZERO)
	var rim := cam.unproject_position(Vector3.RIGHT*.875)
	var start: float = portrait.mannequin.rotation.y
	if absf(base.x-bounds.get_center().x) > 1.:
		return false
	var drag := InputEventMouseMotion.new()
	drag.button_mask = MOUSE_BUTTON_MASK_LEFT
	drag.relative.x = TAU/24./.015
	var scythe: Node3D = portrait.mannequin._weapon
	for step in 24:
		portrait.gui_input.emit(drag)
		await process_frame
		var expected := start + TAU*(step+1)/24.
		if absf(angle_difference(expected,portrait.mannequin.rotation.y)) > .001:
			return false
		if not base.is_equal_approx(cam.unproject_position(Vector3.ZERO)):
			return false
		if not rim.is_equal_approx(cam.unproject_position(Vector3.RIGHT*.875)):
			return false
		for point in scythe.get_meta("aura_arc"):
			if not bounds.has_point(cam.unproject_position(scythe.to_global(point))):
				return false
	select.zoom.button_pressed = true
	if cam.unproject_position(Vector3.ZERO).is_equal_approx(base):
		return false
	select.zoom.button_pressed = false
	await process_frame
	return base.is_equal_approx(cam.unproject_position(Vector3.ZERO)) and rim.is_equal_approx(cam.unproject_position(Vector3.RIGHT*.875))

func _escape() -> void:
	var key := InputEventKey.new()
	key.keycode = KEY_ESCAPE
	key.pressed = true
	root.push_input(key)
	await process_frame

func _settings(window: Control) -> bool:
	var controls := root.get_node("Controls")
	var menu: Control = window.menu
	var before: int = controls.quality
	window.user.grab_focus()
	await _escape()
	if not menu.visible or menu.page != "Game menu" or window.user.has_focus():
		return false
	for button in menu.pages["Game menu"].get_children():
		if button.text == "Exit to menu":
			return false
	for page in menu.pages:
		menu._show(page)
		await process_frame
		if not menu.window.get_global_rect().encloses(menu.pages[page].get_global_rect()):
			return false
	menu._show("Graphics settings")
	menu.graphics.item_selected.emit(menu.graphics.get_item_index((before+1)%3))
	var changed: bool = controls.quality == (before+1)%3
	controls.quality = before
	controls.save()
	await _escape()
	await _escape()
	return changed and not menu.visible and window.user.has_focus()

func fail(reason: String) -> void:
	push_error(reason)
	quit(1)
