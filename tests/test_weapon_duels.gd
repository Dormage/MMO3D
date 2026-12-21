extends "res://tests/test_network_movement.gd"

class View extends Node3D:
	var player
	var camera := Camera3D.new()
	var nav
	var map = self
	var loot_view = self
	var drops: Array[Node3D] = []
	var net
	var combat
	func spawn_point() -> Vector3:
		return Vector3.ZERO

func client(delay := 0, seed_value := 0) -> View:
	var view := View.new()
	root.add_child(view)
	view.add_child(view.camera)
	view.player = load("res://player.tscn").instantiate()
	view.player.preview_only = true
	view.add_child(view.player)
	if delay:
		view.net = load("res://tests/delayed_client.gd").new()
		view.net.configure(delay,roundi(delay*0.4),seed_value)
	else:
		view.net = load("res://scripts/movement_client.gd").new()
	view.add_child(view.net)
	view.net.start(view.player,server_url(),"town")
	return view

func run() -> void:
	var path := ""
	var start := 0
	var step := 1
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--cases="):
			path = arg.trim_prefix("--cases=")
		if arg.begins_with("--start="):
			start = int(arg.trim_prefix("--start="))
		if arg.begins_with("--step="):
			step = int(arg.trim_prefix("--step="))
	var rows := FileAccess.get_file_as_string(path).split("\n",false)
	if rows.is_empty():
		return fail("Missing cases")
	var failures := 0
	for index in range(start,rows.size(),step):
		var delay := int(rows[index].split(" ")[1]) if rows[index].begins_with("latency ") else 0
		var a := client(delay,index+42)
		var b := client(20 if delay else 0,index+100)
		var issue := await duel(index,rows[index].split(" "),a,b)
		if issue == null:
			issue = "duel aborted"
		if issue:
			failures += 1
		print("PAIR ",index," ",rows[index]," ",issue if issue else "PASS")
		for view in [a,b]:
			view.net.set_physics_process(false)
			view.net.socket.close()
			view.queue_free()
		await create_timer(.14).timeout
	print("MATRIX failures=",failures)
	root.get_node("GameAudio").shutdown(1 if failures else 0)

func duel(index: int, row: PackedStringArray, a: View, b: View) -> String:
	for i in 300:
		await physics_frame
		if a.net.connected and b.net.connected:
			break
	a.net.authenticate("actor"+str(index),"arena_test",false)
	b.net.authenticate("target"+str(index),"arena_test",false)
	for i in 400:
		await physics_frame
		if not a.net.busy and not b.net.busy:
			break
	for view in [a,b]:
		if view.net.lobby.heroes.is_empty():
			return "login"
		view.player.apply_inventory(view.net.lobby.heroes[0].worn)
		view.net.lobby.enter(0)
	for i in 300:
		await physics_frame
		if a.net.peers.has(b.net.self_id) and b.net.peers.has(a.net.self_id) and b.net.peers[a.net.self_id].equipment == a.player.equipment:
			break
	if not b.net.peers.has(a.net.self_id) or b.net.peers[a.net.self_id].equipment != a.player.equipment:
		return "appearance"
	for view in [a,b]:
		view.combat = load("res://tests/weapon_observer.gd").new()
		view.combat.actor_id = a.net.self_id
		view.add_child(view.combat)
		view.combat.hud.get_parent().hide()
	var keys: Array = a.combat.skills.actions.slice(0,2 if row[2]=="none" else 3)
	# Separate the players on the open lane so projectiles and knockback travel.
	var origin: Vector3 = b.player.global_position
	# Triple Jab scales with reach. Start close so the defender survives to Impale.
	var gap := 0.75 if row[0]=="build" and row[2]=="trident" else 1.5
	b.net.move_to(origin+Vector3.BACK*gap)
	if row[0]=="latency":
		for i in 180:
			await physics_frame
			if b.player.global_position.distance_to(origin)>1.3 and a.net.peers[b.net.self_id].global_position.distance_to(origin)>1.3:
				break
	else:
		await create_timer(.65).timeout
	if b.player.global_position.distance_to(origin)<gap-0.3:
		return "setup movement"
	var before: Vector3 = b.player.global_position
	a.net.duel_request(b.net.self_id)
	for i in 180:
		await physics_frame
		if b.combat.last_frame.get("invited",false):
			break
	b.net.duel_request(a.net.self_id,1)
	if row[0]=="latency":
		return await latency_duel(row,a,b)
	if row[0]=="build":
		return await build_duel(row,a,b)
	if row.size()==4:
		return await accessory_duel(row,a,b)
	if row[2].is_valid_int():
		return await armor_duel(row,a,b)
	var pushed := 0.0
	var basic_count := 0
	var tick := -1
	var ready := -1
	var slot := 1
	var target := str(b.net.self_id)
	var source := str(a.net.self_id)
	for i in 720:
		await physics_frame
		pushed = maxf(pushed,b.player.global_position.distance_to(before))
		var frame: Dictionary = a.combat.last_frame
		if frame.is_empty() or frame.tick == tick or not frame.duel:
			continue
		tick = frame.tick
		for ev in frame.events:
			if ev[0]=="resolve" and ev[1]==a.net.self_id:
				if ev[3]==keys[0]:
					basic_count += 1
				elif slot < keys.size() and ev[3]==keys[slot]:
					slot += 1
					if slot == keys.size():
						ready = tick+60
		if ready>0 and tick>=ready:
			break
		if basic_count >= (3 if row[0]=="longsword" else 2) and slot<keys.size() and not frame.heroes[source].has("cast") and frame.tick >= frame.gcd:
			a.net.combat_intent(slot)
	if ready<0:
		return "missing action "+str([keys,slot,a.combat.actions])
	# Cancel further auto attacks and wait for both replicas to return to idle.
	for i in 150:
		await physics_frame
		if i%6==0:
			a.net.combat_intent(0,0)
			b.net.combat_intent(0,0)
		if a.combat.last_frame.heroes[source].target==0 and b.combat.last_frame.heroes[source].target==0 and a.player._current_clip=="Idle" and b.net.peers[a.net.self_id]._current_clip=="Idle":
			break
		if i==149:
			return "stuck attack pose"
	var damage := 0
	var samples := 0
	var effects := {}
	for t in a.combat.log:
		if t > ready-10:
			break
		if not b.combat.log.has(t) or a.combat.log[t]!=b.combat.log[t]:
			return "diverged at "+str(t)
		samples += 1
		for state in a.combat.log[t][0].values():
			for name in state.effects:
				effects[name] = maxi(effects.get(name,0),state.effects[name].count)
		for ev in a.combat.log[t][1]:
			if ev[0]=="duel_hit" and ev[1]==a.net.self_id and ev[2]==b.net.self_id:
				damage += ev[4]
	var expected := {
		"arming_sword":["guard_cut","torn_guard"],"katana":["poison_stack","flow"],
		"longsword":["measured_swing","execution_window"],"scimitar":["bleed","deep_wound"],
		"flail":["shattered_defense"],"mace":["rattled","bonk_stun"],
		"waraxe":["blood_rush"],"trident":["trident_slow"],"long_spear":["spear_slow"],
		"curse_staff":["curse_dot","life_decay"],"loop_staff":["burn"],
		"s_staff":["chilled","nature_root","druid_regen"],"great_bow":["trained_shot","confident_shot"],
		"recurve_bow":["disrupt","silenced"],"aspis":["aspis_stun"],"round_shield":["timed_block"],
		"kite_shield":["kite_guard"],"tower_shield":["tower_wall","tower_bubble","wall_slow"]
	}
	for item in [row[0],row[2]]:
		for name in expected.get(item,[]):
			if not effects.has(name):
				return "missing "+name+" "+str(effects)
	if samples<10 or damage<=0:
		return "damage"
	for key in keys:
		var action: Dictionary = a.combat.actions.get(key,{})
		if action != b.combat.actions.get(key,{}) or not action.get("active",false) or not action.has("end") or action.pose=="":
			return "animation "+str([key,action,b.combat.actions.get(key)])
		if key != keys[0] and not action.fx:
			return "effect "+key
	if keys.size()==3 and not (a.combat.raised and b.combat.raised):
		return "shield"
	if row[2]=="aspis" and pushed < 2.8:
		return "missing push"
	if not a.combat.motion or not b.combat.motion:
		return "animation did not advance"
	if a.player._attack_clip=="Cast" and not (a.combat.trail and b.combat.trail):
		return "staff trail"
	if a.player._is_bow and (a.combat.arrows.size()!=2 or a.combat.arrows!=b.combat.arrows):
		return "arrow "+str([a.combat.arrows,b.combat.arrows])
	return ""

func armor_duel(row: PackedStringArray, a: View, b: View) -> String:
	var slot := int(row[2])
	var key: String = a.combat.skills.actions[slot]
	if key.is_empty() or key.right(1)!=row[1]:
		return "missing equipped action"
	var source := str(a.net.self_id)
	var origin: Vector3 = a.player.global_position
	var expected := {
		"cloth_hood":["focus_attack_power","focus_skill_power"], "leather_helmet":["hunters_speed"],
		"plate_helmet":["iron_will","iron_will_cc_guard"], "leather_tunic":["stealth"],
		"mail_hauberk":["revenge_stack"], "plate_chestplate":["guardian_shield","interrupt_guard"],
		"cloth_pants":["touch_of_nature","cooldown_focus"], "leather_pants":["lifesteal"],
		"mail_leggings":["patch_up_shield"], "plate_leggings":["bulwark_shield"],
		"cloth_shoes":["blink_focus"], "mail_boots":["run_away"], "plate_boots":["ramp_run"]
	}
	var last := -1
	var end := -1
	var wound := false
	var reset := false
	var hidden := false
	var moved := 0.0
	var seen := {}
	var layers := [{},{}]
	var advanced := [false,false]
	for i in 600:
		await physics_frame
		var frame: Dictionary = a.combat.last_frame
		if frame.is_empty() or not frame.duel:
			continue
		for j in 2:
			var view = [a,b][j]
			var actor = view.combat._hero(view.net,a.net.self_id)
			if actor.armor_motion.action == key.left(-3) and actor.armor_motion.elapsed > .1:
				advanced[j] = true
			for layer in view.combat._fx(actor).layers.values():
				layers[j][layer.id] = layer.tier
		if row[0]=="leather_tunic" and not b.net.peers[a.net.self_id].visible:
			if not a.player.visible or b.combat._fx(b.net.peers[a.net.self_id]).visible:
				return "stealth visibility"
			hidden = true
		moved = maxf(moved,origin.distance_to(a.player.global_position))
		if frame.tick == last:
			continue
		last = frame.tick
		var state: Dictionary = frame.heroes[source]
		if end<0 and a.combat.actions.has(key):
			end = a.combat.actions[key].end
			if row[0]=="cloth_robe" and (not reset or frame.cooldowns.has(a.combat.skills.actions[1]) or not frame.cooldowns.has(key)):
				return "time skip cooldown"
		if end>=0:
			if row[0]=="leather_tunic" and last>=end+80 and state.effects.has("stealth"):
				a.net.combat_intent(0,-b.net.self_id)
			if last>=end+140:
				break
			continue
		wound = wound or state.effects.has("guard_cut")
		if wound and not state.has("cast") and last>=frame.gcd:
			if row[0]=="cloth_robe" and not frame.cooldowns.has(a.combat.skills.actions[1]):
				a.net.combat_intent(1)
			else:
				reset = true
				a.net.combat_intent(slot)
	if end<0:
		return "missing cast "+key
	var samples := 0
	for tick in a.combat.log:
		if tick>end+120:
			break
		if not b.combat.log.has(tick) or a.combat.log[tick]!=b.combat.log[tick]:
			return "diverged at "+str(tick)
		if tick<end:
			continue
		var effects: Dictionary = a.combat.log[tick][0][source].effects
		if samples==0 and row[0]=="mail_coif" and effects.has("guard_cut"):
			return "cleanse"
		samples += 1
		for name in effects:
			if name in expected.get(row[0],[]):
				if effects[name].tier!=int(row[1]):
					return "wrong tier "+name
				seen[name] = maxi(seen.get(name,0),effects[name].count)
	if row[0]=="leather_tunic" and (not hidden or not b.net.peers[a.net.self_id].visible):
		return "vanish or reveal"
	if samples<5:
		return "missing frames"
	for name in expected.get(row[0],[]):
		if not seen.has(name):
			return "missing "+name
	if row[0]=="mail_hauberk" and seen.revenge_stack < 2*[0,2,3,4,5,6,8][int(row[1])]:
		return "revenge on hit"
	if row[0]=="plate_boots" and seen.ramp_run<3:
		return "speed ramp"
	if row[0] in ["cloth_shoes","leather_boots"] and moved<2.8:
		return "movement "+str(moved)
	var action: Dictionary = a.combat.actions[key]
	if action!=b.combat.actions.get(key) or not action.active or not action.fx or false in advanced:
		return "playback "+str([action,b.combat.actions.get(key),advanced])
	if layers[0]!=layers[1] or (expected.has(row[0]) and layers[0].get(key.left(-3))!=int(row[1])):
		return "layers "+str(layers)
	return ""

func accessory_duel(row: PackedStringArray, a: View, b: View) -> String:
	var source := str(a.net.self_id)
	var keys: Array = a.combat.skills.actions
	var tier := int(row[1])
	var last := -1
	var finish := -1
	var moved := false
	var wait_rest := "mossbound_ring" in row
	for view in [a,b]:
		var actor = view.combat._hero(view.net,a.net.self_id)
		var slots := {}
		for joint in actor._sk.get_children():
			if joint.has_meta("gear_slot") and joint.get_child_count():
				var slot: String = joint.get_meta("gear_slot")
				slots[slot] = slots.get(slot,0)+1
		if slots.get("back")!=1 or slots.get("gloves")!=2:
			return "missing attachments"
	for i in 900:
		await physics_frame
		var frame: Dictionary = a.combat.last_frame
		if frame.is_empty() or not frame.duel or frame.tick==last:
			continue
		last = frame.tick
		var state: Dictionary = frame.heroes[source]
		if finish<0 and a.combat.actions.has(keys[1]):
			finish = a.combat.actions[keys[1]].end
		if finish>=0:
			if state.target:
				a.net.combat_intent(0,0)
			if frame.heroes[str(b.net.self_id)].target:
				b.net.combat_intent(0,0)
			if not moved and last>=finish+60:
				a.net.move_to(a.player.global_position+Vector3.BACK*2)
				moved = true
			if last>=finish+(660 if wait_rest else 240):
				break
		elif state.effects.has("guard_cut") and a.combat.actions.has(keys[0]) and not state.has("cast") and last>=frame.gcd:
			if not a.combat.actions.has(keys[3]):
				a.net.combat_intent(3)
			elif not a.combat.actions.has(keys[2]):
				a.net.combat_intent(2)
			else:
				a.net.combat_intent(1)
	if finish<0:
		return "missing weapon or armor action"
	var cutoff := last-20
	var samples := 0
	var proc := false
	for tick in a.combat.log:
		if tick>cutoff:
			break
		samples += 1
		if a.combat.log[tick]!=b.combat.log.get(tick):
			return "diverged at "+str(tick)
		var effects: Dictionary = a.combat.log[tick][0][source].effects
		for ev in a.combat.log[tick][1]:
			if ev[0]=="accessory" and ev[1]==a.net.self_id:
				if ev[3]!=row[0] or ev[4]!=tier or (row[0]!="stormglass_amulet" and tick!=finish):
					return "wrong passive trigger "+str(ev)
				proc = true
		if row[0] in ["verdant_amulet","veilstitch_amulet"]:
			var id := row[0].replace("_amulet","_skill_speed_t")+row[1]
			if tick>=finish and tick<finish+200:
				if effects.get(id,{}).get("count")!=tier+2 or effects[id].tier!=tier:
					return "wrong speed stacks"
			elif effects.has(id):
				return "speed duration"
	if not proc or samples<20:
		return "missing passive "+str(a.combat.pulses)
	for item in [row[0],row[2],row[3],"gloves"]:
		var left: Array = a.combat.pulses.get(item,[]).filter(func(p): return p[0]<=cutoff)
		var right: Array = b.combat.pulses.get(item,[]).filter(func(p): return p[0]<=cutoff)
		if left.is_empty() or left!=right or left[0][1]!=tier:
			return "pulse "+str([item,left,right])
	for key in [keys[1],keys[2],keys[3]]:
		if a.combat.actions.get(key)!=b.combat.actions.get(key) or not a.combat.actions[key].active or not a.combat.actions[key].fx:
			return "animation "+key
	return ""

func build_duel(row: PackedStringArray, a: View, b: View) -> String:
	var two_handed := row[3]=="none"
	if a.player.equipment.size()!=(10 if two_handed else 11) or b.player.equipment.size()!=11 or a.net.peers[b.net.self_id].equipment!=b.player.equipment:
		return "incomplete build"
	var source := str(a.net.self_id)
	var keys: Array = a.combat.skills.actions
	# Guardian before Bulwark before Tower. Slam last so knockback doesn't interrupt the rotation.
	var order := [3,4,5,6,2,1] if row[3]!="aspis" else [3,4,5,6,1,2]
	var overlay := row[2] in ["great_bow","loop_staff","curse_staff","s_staff"]
	if overlay:
		order = [3,4,5,1]
	if two_handed:
		if a.player.equipment.has("off_hand") or keys[2]!="":
			return "unexpected shield"
		order.erase(2)
	var last := -1
	var index := 0
	var end := -1
	var simultaneous := 0
	for i in 1000:
		await physics_frame
		var frame: Dictionary = a.combat.last_frame
		if frame.is_empty() or (not frame.duel and last<0) or frame.tick==last:
			continue
		last = frame.tick
		var state: Dictionary = frame.heroes[source]
		if end>=0:
			if last>=end+140:
				break
			continue
		if overlay and state.get("cast",{}).get("key","")==keys[1] and not a.combat.actions.has(keys[6]):
			a.net.combat_intent(6)
		if a.combat.actions.has(keys[order[index]]):
			index+=1
			if index==order.size():
				end=last
				continue
		if not frame.duel:
			return "duel ended before "+keys[order[index]]
		if a.combat.actions.has(keys[0]) and not state.has("cast") and last>=frame.gcd:
			a.net.combat_intent(order[index])
	if end<0:
		return "missing "+keys[order[index]]
	var damage := 0
	var samples := 0
	var proc := false
	var seen := {}
	var victim_effects := {}
	for tick in a.combat.log:
		if tick>end+110:
			break
		var snapshot: Array = a.combat.log[tick]
		if b.combat.log.get(tick)!=snapshot:
			return "diverged at "+str(tick)
		samples+=1
		var effects: Dictionary = snapshot[0][source].effects
		for effect in snapshot[0][str(b.net.self_id)].effects:
			victim_effects[effect]=true
		simultaneous=maxi(simultaneous,effects.size())
		for name in effects:
			seen[name]=true
		for ev in snapshot[1]:
			if ev[1]!=a.net.self_id:
				continue
			if ev[0]=="duel_hit":
				damage+=ev[4]
			if ev[0]=="accessory":
				if ev[3]!=row[10] or ev[4]!=7-int(row[1]):
					return "wrong necklace"
				proc=true
	if samples<30 or damage<=0 or simultaneous<4 or not proc:
		return "interaction "+str([samples,damage,simultaneous,proc,seen])
	if two_handed:
		var expected := {"trident":["trident_slow"],"long_spear":["spear_slow"],
			"recurve_bow":["disrupt","silenced"],"curse_staff":["curse_dot","life_decay"],
			"loop_staff":["burn"],"s_staff":["chilled","nature_root"]}
		for effect in expected.get(row[2],[]):
			if not victim_effects.has(effect):
				return "missing "+effect
		for effect in {"longsword":["measured_swing","execution_window"],"great_bow":["trained_shot","confident_shot"],"s_staff":["druid_regen"]}.get(row[2],[]):
			if not seen.has(effect):
				return "missing "+effect
		if a.player._is_bow and (a.combat.arrows.size()!=2 or a.combat.arrows!=b.combat.arrows):
			return "arrow release "+str([a.combat.arrows,b.combat.arrows])
		if a.player._attack_clip=="Cast" and not (a.combat.trail and b.combat.trail):
			return "staff trail"
	if overlay:
		if not a.combat.overlay_ok or not b.combat.overlay_ok:
			return "interrupted weapon animation during boots"
		order.append(6)
	for slot in order:
		var action: Dictionary = a.combat.actions[keys[slot]]
		if action!=b.combat.actions.get(keys[slot]) or not action.active or not action.fx:
			return "presentation "+str([keys[slot],action,b.combat.actions.get(keys[slot])])
	for item in [row[8],row[9],row[10],"gloves"]:
		var left: Array = a.combat.pulses.get(item,[]).filter(func(p): return p[0]<=end+110)
		var right: Array = b.combat.pulses.get(item,[]).filter(func(p): return p[0]<=end+110)
		if left.is_empty() or left!=right:
			return "pulse "+item
	return ""

func latency_duel(row: PackedStringArray, a: View, b: View) -> String:
	var keys: Array = a.combat.skills.actions
	var source := str(a.net.self_id)
	var last := -1
	var sent := -1
	var cut := false
	var bonk_tick := -1
	var restored_stun := false
	var interrupted := -1
	var moved := false
	var origin: Vector3 = a.player.global_position
	var goal := origin+Vector3.BACK*0.9
	var damage := 0
	var saw_bolt := [false,false]
	var done := -1
	for i in 1500:
		await physics_frame
		var frame: Dictionary = a.combat.last_frame
		if frame.is_empty() or not frame.duel:
			continue
		for j in 2:
			var view = [a,b][j]
			var fx = view.combat._fx(view.combat._hero(view.net,a.net.self_id))
			saw_bolt[j] = saw_bolt[j] or is_instance_valid(fx.bolt)
		if bonk_tick != b.combat.last_frame.tick and b.combat.last_frame.heroes[source].get("cast",{}).get("key","")==keys[4] and (not a.net.loss or cut):
			b.net.combat_intent(1)
			bonk_tick=b.combat.last_frame.tick
		if last==frame.tick:
			continue
		last=frame.tick
		var state: Dictionary = frame.heroes[source]
		var cast: String = state.get("cast",{}).get("key","")
		if cast==keys[1] and not a.net.stalled:
			a.net.stalled=true
			a.net.stall_until=Time.get_ticks_msec()+a.net.one_way+400
		if a.net.loss and cast==keys[4] and not cut:
			cut=true
			a.net.socket.close()
		if a.net.loss and a.net.resumed==1 and last==a.net.restored_ticks[0] and state.effects.has("bonk_stun"):
			var local_fx = a.combat._fx(a.player)
			restored_stun = cast=="" and a.player.armor_motion.action=="" and not local_fx.charge and not local_fx.arrow and not local_fx.bolt
		if interrupted<0 and state.effects.has("bonk_stun"):
			interrupted=last
			a.net.combat_intent(0,0)
		if interrupted>=0:
			if not moved and not state.effects.has("bonk_stun"):
				a.net.move_to(goal)
				moved=true
			if moved and a.net.loss and a.net.resumed==1 and a.net.frames.back().points[a.net.self_id].distance_to(origin)>.01:
				a.net.socket.close()
				continue
			if moved and (not a.net.loss or a.net.resumed==2) and a.player.global_position.distance_to(goal)<.25 and b.net.peers[a.net.self_id].global_position.distance_to(goal)<.25:
				done=last
				break
			continue
		if not a.combat.actions.has(keys[0]) or cast!="" or last<frame.gcd or last-sent<55:
			continue
		sent=last
		if not a.combat.actions.has(keys[3]):
			a.net.combat_intent(3)
		elif not a.combat.actions.has(keys[1]):
			a.net.combat_intent(1)
		else:
			a.net.combat_intent(4)
	if done<0:
		return "timeout "+str([interrupted,moved,a.combat.actions.keys(),a.player.global_position,goal])
	await create_timer(.5).timeout
	var cancelled := false
	var hits := 0
	var samples := 0
	for tick in a.combat.log:
		if tick>done:
			break
		# Only the reconnecting peer gets an extra full frame between periodic ticks.
		var bootstrap: bool = tick in a.net.restored_ticks and tick%10!=0 and a.combat.log[tick][1].is_empty() and not b.combat.log.has(tick)
		if not bootstrap and a.combat.log[tick]!=b.combat.log.get(tick):
			return "combat frame "+str(tick)
		if a.net.movement.get(tick)!=b.net.movement.get(tick) or not a.net.movement.has(tick):
			return "movement frame "+str(tick)
		samples+=1
		for ev in a.combat.log[tick][1]:
			if ev[1]!=a.net.self_id:
				continue
			if ev[0]=="cancel" and ev[3]==keys[4]:
				cancelled=true
			if ev[0]=="duel_hit":
				damage+=ev[4]
				hits+=1
	if a.net.loss and (a.net.bags.size()<3 or a.net.bags.any(func(bag): return bag!=a.net.bags[0])):
		return "inventory mismatch"
	if a.net.loss and (not cut or a.net.resumed!=2 or not a.net.retransmits or not b.net.retransmits or a.net.self_id!=int(source)):
		return "reconnect or retransmission"
	if restored_stun and b.combat.cleared.has(keys[4]) and b.combat.cleared[keys[4]]<a.net.restored_ticks[0]:
		cancelled=true
	if not cancelled or a.combat.actions.has(keys[4]) or damage<=0 or hits<2 or samples<20:
		return "interrupt or damage "+str([cancelled,hits,damage,a.combat.actions.keys(),b.combat.cleared])
	for key in [keys[1],keys[3]]:
		if a.combat.actions[key]!=b.combat.actions.get(key) or not a.combat.actions[key].fx:
			return "animation "+key
	print("LATENCY ",row," frames=",samples," jump=",a.net.max_jump," arrows=",a.combat.arrows," bolt=",saw_bolt)
	if a.player._is_bow and (a.combat.arrows.size()!=2 or a.combat.arrows!=b.combat.arrows):
		return "arrow release"
	if row[2]=="loop_staff" and false in saw_bolt:
		return "missing firebolt"
	if not restored_stun and (not a.combat.cleared.has(keys[4]) or a.combat.cleared[keys[4]]!=b.combat.cleared.get(keys[4])):
		return "interrupted pose or effects"
	if maxf(a.combat.drift,b.combat.drift)>.05:
		return "animation drift "+str([a.combat.drift,b.combat.drift])
	if not a.net.stalled or maxf(a.net.max_jump,b.net.max_jump)>4:
		return "playback clock jumped"
	return ""
