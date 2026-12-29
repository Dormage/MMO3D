extends "res://tests/test_online_arena_queue.gd"
## Run with tests/test_guild_live.py.
func ok(line: String) -> void:
	print("OK ",line)

func bad(line: String) -> void:
	print("GUILD ",line)
	quit(1)

func shot(name: String) -> void:
	var out := OS.get_environment("OUT")
	if out:
		await create_timer(.35).timeout
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(out+"/guild_"+name+".png")

func join_game(game: Node) -> Node:
	var body = load("res://player.tscn").instantiate()
	body.preview_only = true
	body.collision_layer = 0
	game.add_child(body)
	var net := preload("res://scripts/movement_client.gd").new()
	game.add_child(net)
	net.start(body,server_url(),"town")
	net.arena = Probe.new()
	if not await register(net) or not await until(func(): return net.self_id!=0,10.):
		return null
	return net

## A second player has no window. Collect what the server tells them.
class Mate extends Node:
	var home := {}
	var bank := {}
	var said := []
	func receive(data: Dictionary) -> void:
		if data.type=="home": home = data
		if data.type=="bank": bank = data
		if data.type=="notice": said.append(data.text)

func run() -> void:
	root.mode = Window.MODE_WINDOWED
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(1.).timeout
	var host = game.player.network
	if not await register(host): return bad("Login")
	var town = game.town_services
	if not await until(func(): return town.approaches.has(103) and host.self_id,10.): return bad("No banker")
	print("GOLD ",host.self_id)
	var mate = await join_game(game)
	if not mate: return bad("Second login")
	mate.guild = Mate.new()
	mate.guild_request("home")
	var window = host.guild
	var bag = game.player.get_tree().root.get_node("RegionState").inventory
	# Founding
	await key(KEY_U)
	if not await until(func(): return window.visible and window.page=="join",3.): return bad("Window did not open")
	await shot("1_none")
	window._show("found")
	window.fields.name.text = "First Light"
	window.fields.tag.text = "FLT"
	await shot("2_found")
	window.fields.name.text_submitted.emit("")
	if not await until(func(): return window.member(),3.): return bad("Not founded: "+window.status.text)
	if not host.chat.tabs.guild.visible: return bad("No guild chat tab")
	ok("founded")
	# Invite by name, answer, tag above the head
	if not await until(func(): return host.peers.has(mate.self_id) and host.peers[mate.self_id].has_meta("inspect_name"),6.): return bad("Mate not in sight")
	var who: String = host.peers[mate.self_id].get_meta("inspect_name")
	if not await until(func(): return window.page=="members" and window.fields.has("invite"),2.): return bad("Members page")
	window.fields.invite.text = who
	window._invite()
	if not await until(func(): return not mate.guild.home.is_empty() and mate.guild.home.invites.size()==1,3.): return bad("No invitation: "+window.status.text)
	mate.guild_request("accept",mate.guild.home.invites[0].id)
	if not await until(func(): return window.home.members.size()==2,3.): return bad("Did not join")
	ok("invited and joined")
	window._show("settings")
	window.fields.motd.text = "Meet at the banker at eight"
	await shot("3_settings")
	window.fields.motd.text_submitted.emit("")
	if not await until(func(): return mate.guild.home.get("motd","")!="",3.): return bad("Message of the day")
	window._show("members")
	await shot("4_members")
	var shown := func(): return host.peers[mate.self_id].get_meta("inspect_name")
	if not await until(func(): return shown.call()=="[FLT] "+who,5.): return bad("Name shown: "+shown.call())
	ok("tag in front of the name")
	# Bank
	var desk: Vector3 = town.approaches[103]
	window.cancel()
	host.move_to(desk)
	mate.move_to(desk)
	if not await until(func(): return town._near(103),25.): return bad("Banker unreachable")
	if not await until(func(): return bag.snapshot.gold>0,8.): return bad("No gold")
	window.open()
	if "bank" in window._pages(): return bad("Bank still in the guild window")
	window.cancel()
	town._open_service(103)
	var desk_window = town.bank
	if not await until(func(): return not window.bank.is_empty(),3.): return bad("No guild bank at the banker")
	var vault = desk_window.shared
	if not vault.is_visible_in_tree() or not desk_window.get_global_rect().encloses(desk_window.window.get_global_rect()): return bad("Bank window does not fit")
	var first := ""
	for id in 28:
		if bag.snapshot.slots.has(str(id)): first = str(id); break
	if first=="": return bad("Empty bag")
	if vault.put.disabled or vault.take.disabled: return bad("Owner without access")
	var key_name: String = bag.snapshot.slots[first].key
	# Right-click still uses the personal vault, in both directions
	desk_window.activate(first)
	if not await until(func(): return bag.snapshot.vault.size()==1,3.): return bad("Personal vault: "+desk_window.status.text)
	var stored: String = "v"+bag.snapshot.vault.keys()[0]
	desk_window.transfer(desk_window.drag_intent(stored),"g0")
	if not "bag first" in desk_window.status.text: return bad("Vault to guild")
	desk_window.activate(stored)
	if not await until(func(): return bag.snapshot.vault.is_empty(),3.): return bad("Vault to bag")
	for id in 28:
		if bag.snapshot.slots.has(str(id)): first = str(id); break
	var drop: Dictionary = desk_window.drag_intent(first)
	if not desk_window.cells.g5._can_drop_data(Vector2.ZERO,drop): return bad("No drop on the guild bank")
	desk_window.cells.g5._drop_data(Vector2.ZERO,drop)
	if not await until(func(): return window.bank.items.size()==1 and not bag.snapshot.slots.has(first),3.): return bad("Item: "+desk_window.status.text)
	desk_window.activate("g0")
	if not await until(func(): return window.bank.items.is_empty() and bag.snapshot.slots.size()>0,3.): return bad("Take: "+desk_window.status.text)
	for id in 28:
		if bag.snapshot.slots.has(str(id)): first = str(id); break
	desk_window.transfer(desk_window.drag_intent(first),"g0")
	if not await until(func(): return window.bank.items.size()==1,3.): return bad("Item again: "+desk_window.status.text)
	var gold: int = bag.snapshot.gold
	vault.amount.text = "60"
	vault.put.pressed.emit()
	if not await until(func(): return window.bank.gold==60 and bag.snapshot.gold==gold-60,3.): return bad("Gold: "+desk_window.status.text)
	desk_window.select_slot("g0")
	vault.lock.pressed.emit()
	if not await until(func(): return window.bank.items[0].locked,3.): return bad("Lock")
	await shot("5_bank")
	ok("items and gold moved, item locked")
	# The member needs access, then the lock still holds
	for i in 60:
		mate.guild_request("bank")
		await create_timer(.4).timeout
		if mate.guild.bank.get("near",false): break
	if not mate.guild.bank.get("near",false): return bad("The member did not reach the banker: %s of %s, bank %s" % [host.peers[mate.self_id].global_position if host.peers.has(mate.self_id) else "gone",desk,mate.guild.bank])
	mate.guild_request("withdraw_gold",0,5)
	if not await until(func(): return mate.guild.said.any(func(t): return "may not" in t),3.): return bad("Access %s" % [mate.guild.said])
	host.guild_request("permissions",mate.self_id,2)
	await create_timer(.4).timeout
	mate.guild_request("withdraw_item",window.bank.items[0].item.uid,1,"0")
	if not await until(func(): return mate.guild.said.any(func(t): return "locked" in t),3.): return bad("Lock ignored %s" % [mate.guild.said])
	mate.guild_request("withdraw_gold",0,5)
	if not await until(func(): return window.bank.gold==55,3.): return bad("Member gold %s" % [mate.guild.said])
	ok("access and lock are respected")
	if not vault.gold.text.ends_with("55 gold"): return bad("Bank window not refreshed: "+vault.gold.text)
	desk_window.cancel()
	window.open()
	window._show("log")
	if not await until(func(): return window.history.size()==5,3.): return bad("Log %s" % [window.history])
	await shot("6_log")
	window._show("directory")
	if not await until(func(): return window.directory.size()==1,3.): return bad("Directory")
	await shot("7_directory")
	window.cancel()
	# Guild chat
	host.chat._choose("guild",false)
	host.chat._submit("hello guild")
	await create_timer(.8).timeout
	var heard: Array = host.chat.history.filter(func(row): return row.channel=="guild")
	if heard.is_empty() or heard[0].get("tag","")!="FLT": return bad("Chat %s" % [host.chat.history])
	await shot("8_world")
	ok("guild chat")
	# The arena must not lose the name, and disbanding returns everything
	var before: int = bag.snapshot.gold
	host.guild_request("disband")
	if not await until(func(): return not window.member() and bag.snapshot.slots.values().any(func(row): return row.key==key_name),4.): return bad("Disband")
	if bag.snapshot.gold!=before+28: return bad("Share %d of 55" % (bag.snapshot.gold-before))
	if not await until(func(): return mate.guild.home.me.is_empty(),2.): return bad("Mate still in")
	if host.chat.tabs.guild.visible: return bad("Tab stayed")
	var start := Time.get_ticks_msec()
	if not await until(func(): return shown.call()==who,6.): return bad("Tag stayed: "+shown.call())
	print("OK tag gone after %d ms" % (Time.get_ticks_msec()-start))
	await create_timer(1.).timeout
	await shot("9_after")
	ok("disbanded, items and gold returned")
	quit(0)
