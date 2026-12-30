extends "res://tests/test_back_carry_live.gd"
## Run via shields_live.py. Files coordinate inputs only. The three actors,
## loadouts, movement and skill events all arrive over the live game socket.
const Forge := preload("res://scripts/shield_forge.gd")
const Aura := preload("res://scripts/weapon_aura.gd")
var index: int
var ids := []
var actors := []
var schedule := []
var bag: Node
var shots := false
const LiveArmor := preload("res://tests/live_armor_check.gd")
var armor: LiveArmor

func barrier(label: String) -> bool:
	tell(label+str(index))
	return await until(func(): return told(label+"0") and told(label+"1") and told(label+"2"),1500)

func equip_item(key: String, rank: int) -> bool:
	for slot in bag.snapshot.slots:
		var item: Dictionary = bag.snapshot.slots[slot]
		if item.key == key and item.tier == rank:
			bag.equip(bag.item_intent(slot))
			var result = await bag.remote.completed
			if result != "": print("Rejected ",key," ",result)
			return result == ""
	return false

func model_error(actor: CharacterBody3D, item: Array) -> String:
	var key: String = item[0]
	var rank := int(item[1])
	var model := "shield_"+key.trim_suffix("_shield")
	var shield: Node3D = actor._shield
	if not shield or shield.name != model or actor._shield_holder.get_child_count()!=1:
		return "missing, stale or duplicate model"
	var body := shield.get_node_or_null("Relief") as MeshInstance3D
	if not body or not body.is_visible_in_tree() or not body.layers:
		return "hidden shield"
	var reference := Forge.build(model,rank)
	var matches: bool = body.mesh == reference.get_node("Relief").mesh
	reference.free()
	if not matches: return "wrong forged tier"
	var ward := shield.get_node_or_null("Ward") as GeometryInstance3D
	var dust := shield.get_node_or_null("Stardust") as CPUParticles3D
	if (dust != null) != (rank >= 4): return "particle threshold"
	if dust and (not dust.emitting or not dust.layers or dust.amount!=(rank-3)*4): return "inactive sparks"
	var shine := body.material_overlay as ShaderMaterial
	if rank == 1: return "stale glow" if shine or ward else ""
	if not shine or not ward or not ward.is_visible_in_tree() or not ward.layers: return "missing ward"
	var effect: ShaderMaterial
	if key in ["aspis","round_shield"]:
		if not ward is MeshInstance3D or not ward.mesh is QuadMesh: return "wrong orbit"
		effect = ward.mesh.material
		if effect.get_shader_parameter("solar")!=(key=="aspis"): return "wrong seal"
	else:
		if not ward is MultiMeshInstance3D or ward.multimesh.instance_count!=64: return "wrong perimeter"
		effect = ward.multimesh.mesh.material
		if shots:
			var perimeter := Aura._rim(shield.get_meta("shield_outline"))
			for i in perimeter.size():
				if ward.multimesh.get_instance_transform(i).origin.distance_to(perimeter[i])>.001:
					return "stale perimeter"
	for mat in [shine,effect]:
		if mat.get_shader_parameter("tier")!=rank or mat.get_shader_parameter("tint")!=Aura.COLORS[rank-1]:
			return "incorrect glow tier"
	return ""

func capture(label: String, safe: bool) -> void:
	if not shots: return
	var target := Vector3(.25 if safe else 4.25,1.15,5.25)
	# Keep the dash in shot and avoid the planter at the PvP end.
	if label=="kite_guarded_advance":
		target = actors[0].global_position + Vector3.UP
	for child in chat.get_children():
		if child is CanvasItem: child.modulate.a = 0.
	game.camera.fov = 39. if safe else 51.
	var offset := Vector3(3.8,2.0,-.46) if safe else Vector3(2.45,1.52,-.30)
	if label.begins_with("moving"):
		target = Vector3(2.25 if safe else 3.2,1.05,5.25)
		offset = Vector3(2.8,5.1,.45)
	game.camera.look_at_from_position(target+offset,target)
	game._free_pitch = game.camera.rotation.x
	game._free_yaw = game.camera.rotation.y
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var result := root.get_texture().get_image().save_png(folder+"/"+label+"-"+option("hero")+".png")
	if result!=OK: fail("Capture failed "+label)

func check_armor(stage: String) -> bool:
	if not armor: return true
	var issue := armor.error(actors)
	if issue: print("ARMOR ",stage," ",issue)
	return issue.is_empty()

func change(row: int) -> bool:
	if armor:
		# Swap in combat and retain those pieces on the next town visit.
		armor.current = armor.sets[((row+1)/2)%2]
		for piece in armor.current[index]:
			if piece in actors[index].equipment.values(): continue
			if not await equip_item(piece[0],piece[1]): return false
		if not await until(func(): return armor.replicated(actors)): return false
		if not check_armor("equip"): return false
		print("ARMOR ",row," verified all three players")
	var item: Array = schedule[row][index]
	if not await equip_item(item[0],int(item[1])): return false
	for i in 3:
		var pair: Array = schedule[row][i]
		var expected := [pair[0],int(pair[1])]
		var actor: CharacterBody3D = actors[i]
		if not await until(func(): return actor.equipment.get("off_hand",[])==expected and actor.weapon_key()=="arming_sword"):
			print("Not replicated ",i," ",expected," got ",actor.equipment)
			return false
		await actor._sk.skeleton_updated
		var issue := model_error(actor,expected)
		if issue or not attached(actor,row%2==0):
			print("Equip ",i," ",expected," ",issue," stance ",actor.carry.progress)
			return false
	await capture("equip"+str(row),row%2==0)
	print("SHIELDS row ",row," ",schedule[row])
	return await barrier("equipped%d-"%row)

func destination(i: int, safe: bool) -> Vector3:
	return Vector3(.25 if safe else 4.25,-.002,4.25+i)

func cross_zone(row: int, safe: bool, movers: Array) -> bool:
	var label := "cross%d-%d-"%[row,movers.size()]
	var sampled := [false,false,false]
	var moving_shot := false
	if index in movers:
		# A cold shader compile can stall the renderer long enough to resume
		# the socket. Do not silently drop the test input during that window.
		if not await until(func(): return net.retry_until==0 and net.peers.size()==2):
			return false
		if not net.move_to(destination(index,safe)):
			print("Could not send movement ",label)
			return false
	for frame in 1000:
		await physics_frame
		var ready := true
		for i in 3:
			var actor: CharacterBody3D = actors[i]
			var phase: float = actor.carry.shield
			if phase>0 and phase<1. and not sampled[i]:
				if not check_armor("movement"): return false
				sampled[i] = true
			if i in movers:
				if actor.global_position.distance_to(destination(i,safe))>.025 or phase!=float(safe): ready=false
			elif actor.carry.progress!=float(movers.size()==2):
				print("Stationary actor changed stance ",i)
				return false
		if armor and movers.size()!=2 and not moving_shot and sampled.has(true):
			moving_shot = true
			await capture("moving"+str(row),safe)
		if ready: break
	for i in movers:
		var actor: CharacterBody3D = actors[i]
		await actor._sk.skeleton_updated
		var issue := model_error(actor,schedule[row][i])
		if not sampled[i] or actor.carry.safe!=safe or not attached(actor,safe) or issue or actor.global_position.distance_to(destination(i,safe))>.45:
			print("Crossing ",i," ",actor.global_position," animated ",sampled[i]," phase ",actor.carry.progress," ",issue)
			return false
	if index in movers and game.combat.pvp==safe: return false
	# Wait for the pivot to settle. On the final return the slam can
	# displace players sideways, so only check straight crossings.
	if row!=7:
		var direction := Vector3.LEFT if safe else Vector3.RIGHT
		await frames(24)
		for i in movers:
			var facing: Vector3 = actors[i]._pivot.global_basis.z.normalized()
			if facing.dot(direction)<.98:
				print("Wrong facing ",i," ",facing," row ",row)
				return false
	if movers.size()!=2: await capture(label.trim_suffix("-"),safe)
	return await barrier(label)

func skill(owner: int, action: String, target := -1) -> bool:
	var actor: CharacterBody3D = actors[owner]
	var events := []
	var key := action+"_t"+str(actor.equipment.off_hand[1])
	var note := func(frame):
		for event in frame.events:
			if event[0] in ["cast","resolve"] and event[1]==ids[owner] and event[3]==key:
				events.append(event[0])
	game.combat.frame_applied.connect(note)
	if not await barrier("ready-"+action): return false
	if index==owner:
		if target>=0: net.inspect_target(-int(ids[target]))
		net.combat_intent(2,null if target<0 else -int(ids[target]))
	if not await until(func(): return actor.shield_motion.action==action and actor.shield_motion.raised>.5,350):
		print("No raise ",action," ",actor.global_position," ",game.combat.last_frame.get("cooldowns",{}))
		return false
	await actor._sk.skeleton_updated
	if not attached(actor,false) or not check_armor(action): return false
	await capture(action,false)
	if not check_armor("resolve "+action): return false
	print("SHIELDS skill ",action," ",actor.shield_motion.raised)
	if not await until(func(): return actor.shield_motion.action.is_empty(),700): return false
	game.combat.frame_applied.disconnect(note)
	if events!=["cast","resolve"]:
		print("Incorrect events ",key," ",events)
		return false
	return await barrier(action)

func run() -> void:
	folder = option("folder")
	index = int(option("index"))
	if FileAccess.file_exists(folder+"/armor.json"):
		armor = LiveArmor.new(folder+"/armor.json")
	shots = DisplayServer.get_name()!="headless"
	schedule = JSON.parse_string(FileAccess.get_file_as_string(folder+"/schedule.json"))
	if shots:
		root.mode = Window.MODE_WINDOWED
		await process_frame
		root.size = Vector2i(960,540)
		root.position = Vector2i(24+(index%2)*990,62+(index/2)*578)
		await process_frame
	if not await enter(): return fail("Login")
	if not await until(func(): return net.peers.size()==2 and not net.safe_zones.is_empty(),1800): return fail("Lobby")
	bag = net.state.inventory
	tell("id"+str(index),str(net.self_id))
	if not await until(func(): return bag.snapshot.slots.values().filter(func(it): return it.key in ["aspis","kite_shield","round_shield","tower_shield"]).size()==8,1800):
		return fail("Missing bag")
	for i in 3:
		ids.append(int(FileAccess.get_file_as_string(folder+"/id"+str(i))))
		actors.append(game.player if i==index else net.peers[ids[i]])
	if shots:
		game.free_cam = true
		game.cursor_overlay.hide()
		for layer in game.find_children("*","CanvasLayer",true,false): layer.hide()
	if not await equip_item("arming_sword",1): return fail("Sword")
	net.move_to(destination(index,true))
	if not await until(func(): return game.player.global_position.distance_to(destination(index,true))<.4): return fail("Spawn")
	if not await barrier("start"): return fail("Start")
	for row in range(0,8,2):
		if not await change(row): return fail("Safe equip "+str(row))
		var last := row/2%3
		if not await cross_zone(row,false,[(last+1)%3,(last+2)%3]): return fail("Draw pair "+str(row))
		if not await cross_zone(row,false,[last]): return fail("Draw last "+str(row))
		if not await change(row+1): return fail("Combat equip "+str(row+1))
		# Newly equipped skills are locked for 500 server ticks.
		if row in [0,6]:
			var ready_at: float = net.clock+510
			if not await until(func(): return net.clock>=ready_at,900): return fail("Clock")
			if not await barrier("unlocked"+str(row)): return fail("Skill sync")
		if row==0 and not await skill(1,"round_bash"): return fail("Block")
		if row==6:
			if not await skill(1,"tower_wall"): return fail("Wall")
			if not await skill(0,"kite_guarded_advance"): return fail("Advance")
			if not await skill(2,"aspis_shield_slam",1): return fail("Slam")
			if index==2: net.inspect_target(0)
			if not await until(func(): return game.combat.last_frame.engagement==0 and not game.player._attacking,1800): return fail("Engagement")
			if not await barrier("peace"): return fail("Peace")
		if not await cross_zone(row+1,true,[0,1,2]): return fail("Stow "+str(row))
	bag.unequip(bag.item_intent("off_hand"))
	if await bag.remote.completed != "": return fail("Unequip")
	if not await until(func(): return actors.all(func(a): return a._shield==null and a._shield_holder.get_child_count()==0)):
		return fail("Shield remained after unequip")
	if not await barrier("done"): return fail("Completion")
	print("SHIELDS PASS ",option("hero"))
	net.set_physics_process(false)
	net.socket.close()
	root.get_node("GameAudio").shutdown()
