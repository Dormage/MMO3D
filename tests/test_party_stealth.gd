extends "res://tests/test_network_movement.gd"
## Start three clients with --role=0, 1 and 2 on an empty test server.
const NAMES := ["SmokeScout","SmokeFriend","SmokeVisitor"]

func run() -> void:
	var role := 0
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--role="): role = int(arg.trim_prefix("--role="))
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	var net: Node
	for i in 900:
		await physics_frame
		net = game.player.network
		if net and net.connected and game.links_ready: break
	if not net or not net.connected: return fail("No connection")
	net.lobby.user.text = NAMES[role]
	net.lobby.password.text = str(randi())
	net.lobby.submit(true)
	for i in 600:
		await physics_frame
		if not net.busy: break
	if net.lobby.heroes.is_empty(): return fail(net.lobby.notice.text)
	net.lobby.enter(0)
	var ids := {}
	for i in 900:
		await physics_frame
		for id in net.peers:
			ids[net.peers[id].get_meta("inspect_name","")] = id
		if ids.has(NAMES[(role+1)%3]) and ids.has(NAMES[(role+2)%3]): break
	print("TEST peers ",ids)
	if not ids.has(NAMES[(role+1)%3]) or not ids.has(NAMES[(role+2)%3]): return fail("Missing peers")
	var social = net.chat.social
	if role == 0:
		var bag = root.get_node("RegionState").inventory
		for slot in ["2","8","12"]:
			bag.equip(bag.item_intent(slot))
			await create_timer(.3).timeout
		print("TEST equipped ",game.player.equipment)
		net.social_request({"action":"invite","id":ids[NAMES[1]]})
	if role != 2:
		for i in 480:
			await physics_frame
			if role == 1 and social.visible and social.mode=="invite": social.choose(0)
			if social.party.size()==2: break
		if social.party.size()!=2: return fail("Party failed")
	var actor = game.player if role==0 else net.peers[ids[NAMES[0]]]
	var id: int = net.self_id if role==0 else ids[NAMES[0]]
	var battle = game.combat
	var map = battle.hud.get_node("Minimap")
	if role==0:
		# Let the server's equip cooldown expire and separate the map markers.
		game.player.move_to(Vector3(-2.75,0,11.75),true)
		await create_timer(5.2).timeout
		battle.skills.use(4)
	var seen := 0
	var restored := 0
	for i in 1500:
		await physics_frame
		var state: Dictionary = battle.last_frame.heroes.get(str(id),{})
		var active: bool = state.get("effects",{}).has("stealth")
		var fx = battle._fx(actor)
		var marker: bool = map.visible and net.frames.back().points.has(id) and (role==0 or map.shows_peer(actor))
		if active:
			seen += 1
			if role != 0 and actor.global_position.distance_to(game.player.global_position) < 5:
				return fail("Caster marker overlaps viewer")
			var outfit = actor._sk.get_node("Body").material_override
			if not outfit is ShaderMaterial or not outfit.shader.code.begins_with("#define STEALTH"):
				return fail("Missing translucent outfit")
			for other in net.peers.values():
				if other != actor and (not map.shows_peer(other) or battle._fx(other).layers.has("veil")):
					return fail("Unrelated player visibility changed")
			if seen==1: print("TEST stealth ",social.party," visible=",actor.visible," marker=",marker)
			if actor.visible != (role!=2) or marker != (role!=2): return fail("Visibility mismatch")
			if not fx.layers.has("veil") or fx.layers.veil.node.original.is_empty(): return fail("Missing veil")
			for part in actor._pivot.find_children("*","MeshInstance3D",true,false):
				if part.mesh is PlaneMesh and part.layers: return fail("Exposed plane")
		elif seen:
			if not actor.visible or not marker or fx.layers.has("veil"): return fail("Reveal failed")
			var outfit = actor._sk.get_node("Body").material_override
			if outfit.shader.code.begins_with("#define STEALTH"): return fail("Stale transparency")
			restored += 1
			if restored==15: break
	if seen<10 or restored!=15: return fail("Stealth cycle incomplete "+str([seen,restored,battle.hud.message]))
	print("PASS stealth role ",role," samples ",seen)
	await create_timer(.6).timeout
	net.socket.close()
	unload_current_scene()
	await create_timer(.3).timeout
	root.get_node("GameAudio").shutdown(0)
	quit()
