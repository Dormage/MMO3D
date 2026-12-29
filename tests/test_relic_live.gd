extends "res://tests/test_online_boss.gd"
## tests/relic_live.py supplies the accounts. Synchronization files only
## coordinate the checkpoints. All gear and motion use the live network.
const SETS := [
	["black_dragon","orivane","azure_dragon"],
	["kharoz","ossivar","rimefang"],
	["prismarch","veyl","vorrakh"],
	["","",""],
	["eclipse_seraph","vesperion","black_dragon"]
]
var folder := OS.get_environment("RELIC_TEST")
var role := int(OS.get_environment("RELIC_ROLE"))
var actors := {}
var faults := {}

func fault(kind: String, data: Array) -> void:
	if not faults.has(kind):print("RELIC fault ",kind," ",data)
	faults[kind]=faults.get(kind,0)+1

const NAMES := ["Amber","Mica","Sable"]
var ids := {}

func until(ready: Callable) -> bool:
	var deadline := Time.get_ticks_msec()+22000
	while not ready.call():
		if Time.get_ticks_msec()>deadline: return false
		await process_frame
	return true

func barrier(label: String) -> bool:
	var file := FileAccess.open(folder.path_join(label+str(role)),FileAccess.WRITE)
	file.close()
	return await until(func():
		for i in 3:
			if not FileAccess.file_exists(folder.path_join(label+str(i))): return false
		return true)

func matches_set(items: Array) -> bool:
	for i in 3:
		if actors[i].equipment.get("back",[] ) != ([] if items[i]=="" else ["relic_"+items[i],6]):
			return false
	return true

func capture(label: String) -> void:
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	image.resize(1120,700)
	image.save_png(folder.path_join("%s-%d.png"%[label,role]))

func run() -> void:
	if not folder or not root.get_node("RegionState").server_address().begins_with("ws://127.0.0.1:"):
		return fail("Use the disposable relic fixture")
	root.mode=Window.MODE_WINDOWED
	await process_frame
	root.size=Vector2i(1050,680)
	root.position=Vector2i(20+role*1090,50)
	game=load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene=game
	await create_timer(.8).timeout
	first=game.player.network
	# Cold shader compilation in three simultaneous windows can time out the lobby.
	if not await until(func():return game.links_ready):return fail("Map loading")
	if not await barrier("loaded"):return fail("Map loading barrier")
	if not await until(func():
		if first.connected:return true
		if first.waiting_for_address or first.socket.get_ready_state()==WebSocketPeer.STATE_CLOSED:
			first.connect_server(first.state.server_address())
		return false):return fail("Lobby connection")
	if not await login(first,"RelicScout"+str(role)): return fail("Login")
	var bag=first.state.inventory
	if not await until(func(): return first.peers.size()==2 and bag.snapshot.slots.has("10") and not first.state.splash):
		return fail("Live peers or inventory missing")
	actors[role]=game.player
	if not await until(func():
		for id in first.peers:
			var index := NAMES.find(first.peers[id].get_meta("inspect_name",""))
			if index>=0 and index!=role:
				actors[index]=first.peers[id]
				ids[index]=id
		return actors.size()==3):return fail("Missing peer identities")
	var dest=Vector3((role-1)*5.-2.,0,10.)
	game.player.move_to(dest,true)
	await create_timer(2.4).timeout
	print("RELIC position ",game.player.global_position," ids ",first.peers.keys())
	if not await until(func():return game.player._walk_latch<=0 and game.player.global_position.distance_to(dest)<.6):return fail("Position")
	if not await barrier("ready"): return fail("Peers not ready")
	for step in SETS.size():
		var key: String=SETS[step][role]
		if key=="":
			bag.unequip(bag.item_intent("back"))
		else:
			for slot in bag.snapshot.slots:
				if bag.snapshot.slots[slot].key=="relic_"+key:
					bag.equip(bag.item_intent(slot))
					break
		if not await until(func(): return matches_set(SETS[step])):
			for actor in actors.values(): print("RELIC stale ",actor.equipment)
			return fail("Step "+str(step))
		await create_timer(1.1).timeout
		for i in 3:
			var actor=actors[i]
			var wings=actor._sk.find_child("BossRelic",true,false)
			var seal=actor._sk.find_child("FlightSeal",true,false)
			var black: bool=SETS[step][i]=="black_dragon"
			if is_instance_valid(seal)!=black or actor._levitating()!=black: return fail("Flight mismatch")
			if not key:
				if wings:return fail("Stale relic")
				continue
			if not wings or not wings.is_visible_in_tree() or wings._boss!=SETS[step][i]:return fail("Wrong relic")
			var silk=wings.get_surface_override_material(0)
			var glow=wings.get_surface_override_material(1)
			var clock_before=silk.get_shader_parameter("clock")
			await create_timer(.15).timeout
			if silk.get_shader_parameter("clock")==clock_before or glow.get_shader_parameter("clock")!=silk.get_shader_parameter("clock"):
				return fail("Frozen or detached glow")
			if black:
				# The attachment retains the rendered pose after Godot restores the
				# animation bones. Compare within one frame, independent of stride.
				await RenderingServer.frame_post_draw
				var joint=wings.get_parent()
				var sk=actor._sk
				var base=sk.to_global(sk.get_bone_global_pose(sk.find_bone("Spine2")).origin)
				var lift: float=joint.global_position.y-base.y
				print("RELIC lift ",lift)
				if lift<.30 or not seal.is_visible_in_tree() or seal.layers==0 or ground_error(seal,actor)>.08:
					fault("hover",[lift,seal.visible,seal.layers,seal.global_position,actor.global_position])
		print("RELIC visible ",step," ",SETS[step])
		await capture("set"+str(step))
		if not await barrier("set"+str(step)):return fail("Checkpoint")
		if step==SETS.size()-1 and not await duel():return fail("Relic duel")
		if step==0:
			if not await flight():return fail("Flight or stealth")
			if role==0:game.player.move_to(dest,true)
			if not await until(func():return actors[0].global_position.distance_to(Vector3(-7.,0,10.))<.6):return fail("Return flight")
			if not await barrier("home"):return fail("Return checkpoint")
	if faults:return fail("Relic faults "+str(faults))
	print("RELIC PASS ",role)
	first.socket.close()
	unload_current_scene()
	await create_timer(.4).timeout
	root.get_node("GameAudio").shutdown()

# The predicted navmesh path can be above the plaza. Check the actual ground
# plane separately so a circle glued to a raised character cannot pass.
func ground_error(seal: MeshInstance3D, actor: Node3D) -> float:
	var feet := actor.global_position
	feet.y = .035
	return seal.global_position.distance_to(feet)

func seal_synced(seal: MeshInstance3D, wings: MeshInstance3D) -> bool:
	var seconds: float = seal.material_override.get_shader_parameter("flight_time")
	var clock: float = wings.get_surface_override_material(0).get_shader_parameter("clock")
	return absf(seconds * wings._rate - clock)<.001 and absf(wings._time - first.clock*.01)<.35

func flight() -> bool:
	var social=first.chat.social
	if role==0:first.social_request({"action":"invite","id":ids[1]})
	if role==1:
		if not await until(func(): return social.mode=="invite" and social.visible):return false
		social.choose(0)
	if role!=2 and not await until(func():return social.party.size()==2):return false
	if not await barrier("party"):return false
	var p=actors[0]
	var seal=p._sk.find_child("FlightSeal",true,false)
	var moving_wings=p._sk.find_child("BossRelic",true,false)
	var start: Vector3=p.global_position
	if role==0:game.player.move_to(Vector3(2.,0,12.),true)
	var max_gap:=0.
	var distance:=0.
	var samples:=0
	var deadline:=Time.get_ticks_msec()+4200
	while Time.get_ticks_msec()<deadline:
		await RenderingServer.frame_post_draw
		distance=maxf(distance,p.global_position.distance_to(start))
		if p._walk_latch>0:
			samples+=1
			max_gap=maxf(max_gap,ground_error(seal,p))
			if p._current_clip=="Walk" or not seal.is_visible_in_tree():return false
			if not seal_synced(seal,moving_wings):fault("moving",[moving_wings._time,first.clock,seal.material_override.get_shader_parameter("flight_time"),moving_wings.get_surface_override_material(0).get_shader_parameter("clock")])
			if samples==8:await capture("glide")
	print("RELIC glide ",distance," gap ",max_gap," samples ",samples)
	if max_gap>.08:fault("floor",[max_gap])
	if samples<2 or distance<2.:return false
	if not await barrier("moved"):return false
	if role==0:game.combat.skills.use(4)
	if not await until(func():return p.has_meta("veiled")):
		print("RELIC no stealth ",game.combat.hud.message)
		return false
	await create_timer(.2).timeout
	print("RELIC stealth ",p.visible," seal ",seal.is_visible_in_tree())
	if p.visible!=(role!=2) or seal.is_visible_in_tree():return false
	await capture("stealth")
	if not await until(func():return not p.has_meta("veiled") and seal.is_visible_in_tree() and seal.layers!=0 and p.visible):return false
	var wings=p._sk.find_child("BossRelic",true,false)
	if wings.get_surface_override_material(1).shader!=preload("res://shaders/relic_bloom.gdshader"):return false
	if wings.get_surface_override_material(0).get_shader_parameter("beat")!=1.:return false
	return await barrier("revealed")

var hits := 0
func contact(frame: Dictionary) -> void:
	for ev in frame.events:
		if ev[0]!="duel_hit":continue
		hits+=1
		var attacker=game.combat._hero(first,ev[1])
		if absf(attacker.attack_progress()-attacker.impact_phase())>.001:fail("Off-contact attack")
		var wings=actors[2]._sk.find_child("BossRelic",true,false)
		print("CONTACT ",frame.tick," ",ev[1]," ",ev[2]," ",roundi(Time.get_unix_time_from_system()*1000.)," ",wings._time)

func duel() -> bool:
	var dragon=actors[2]
	var seal=dragon._sk.find_child("FlightSeal",true,false)
	var clocks := {}
	game.combat.frame_applied.connect(contact)
	if not await barrier("duel"):return false
	if role==2:first.duel_request(ids[1])
	if role==1:
		if not await until(func():return game.combat.last_frame.invited):return false
		first.duel_request(ids[2],1)
	var next:=0
	var deadline:=Time.get_ticks_msec()+18000
	var shot:=false
	while hits<4 and Time.get_ticks_msec()<deadline:
		await RenderingServer.frame_post_draw
		var frame=game.combat.last_frame
		if role!=0 and frame.duel and next<2 and first.clock>=frame.duelReady+55+(2-role)*155+310*next:
			first.combat_intent(0,-ids[3-role])
			next+=1
		for i in 3:
			var wings=actors[i]._sk.find_child("BossRelic",true,false)
			if not wings or not wings.is_visible_in_tree() or wings._boss!=SETS.back()[i]:return false
			var t=wings.get_surface_override_material(0).get_shader_parameter("clock")
			if t==clocks.get(i,-1.) or t!=wings.get_surface_override_material(1).get_shader_parameter("clock"):return false
			clocks[i]=t
			if i==2 and not seal_synced(seal,wings):fault("sync",[wings._time,first.clock])
		if not seal.is_visible_in_tree() or seal.layers==0 or ground_error(seal,dragon)>.08 or dragon._current_clip=="Walk":
			fault("seal",[seal.visible,seal.layers,seal.global_position,dragon.global_position,dragon._current_clip])
		if dragon._attacking and not shot:
			shot=true
			await capture("duel")
	game.combat.frame_applied.disconnect(contact)
	print("RELIC duel hits ",hits," shot ",shot)
	return hits==4 and shot and await barrier("fought")
