extends "res://scripts/island_combat.gd"
## Reuse the offline HUD and targeting, but only display server-confirmed outcomes.

## Multiple snapshots can be applied in a single physics tick after a render hitch.
signal frame_applied(snapshot: Dictionary)

var resume_generation := 0
var last_frame := {}
# The frame before, for outcomes the server only shows as a change of state.
var _prior := {}
var _guarded := {}
var _effect_focus := 0
var duel_label := Label.new()
var boundary: Node3D
var safe_border: Node3D
var challenge := preload("res://scripts/rpg_dialog.gd").new()

# Only anticipate the wind-up. Damage, audio, projectiles, cooldowns and
# effects still consume exactly one confirmed event on the shared timeline.
var _input_seq := -1
var _input_time := 0.0
var _basic_ack_tick := -1
var _windup_key := ""
var _windup_victim := 0
var _cast_lead := 0.0
var _basic_start := -1
var _basic_ready := 0
static var _effects: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/combat/effects.json"))

func _ready() -> void:
	super()
	if player.network.primary:
		player.network.action_sent.connect(_anticipate)
		player.network.interrupt_preview.connect(_clear_input)
	hud.hide()
	hud.add_child(challenge)
	challenge.chosen.connect(func(id):
		if id and player.network and player.network.peers.has(id):
			player.network.duel_request(id))
	hud.add_child(duel_label)
	duel_label.set_anchors_preset(Control.PRESET_CENTER_TOP)
	# Offsets stay centred when the HUD gets its size later.
	duel_label.offset_left = -210
	duel_label.offset_right = 210
	duel_label.offset_top = 104
	duel_label.offset_bottom = 142
	duel_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	duel_label.add_theme_color_override("font_color",Color("#f0ce8b"))
	duel_label.add_theme_constant_override("outline_size",6)

func _unhandled_key_input(event: InputEvent) -> void:
	if not event.pressed or event.echo or last_frame.is_empty() or get_tree().has_group("rpg_modal"):
		return
	var net: Node = player.network
	if last_frame.invited and event.keycode in [Controls.key(KEY_F6),Controls.key(KEY_F7)]:
		net.duel_request(last_frame.opponent,1 if event.keycode == Controls.key(KEY_F6) else 0)
	elif event.keycode == Controls.key(KEY_J):
		var current := selection()
		if last_frame.duel:
			net.combat_intent(0,-last_frame.opponent)
		elif current and current.has_meta("peer_id"):
			challenge.present("Duel","Challenge %s to a duel?" % current.get_meta("inspect_name","this player"),
				[{"id":current.get_meta("peer_id"),"text":"Challenge"},{"id":0,"text":"Cancel"}],420)
		else:
			hud.notify("Select a player to challenge")
	else:
		return
	get_viewport().set_input_as_handled()

func _victim(net: Node, id: int) -> Node:
	return _hero(net,-id) if id < 0 else net.monsters.actors.get(id)

func select_enemy(enemy: PopulationActor) -> void:
	if enemy.has_meta("server_id") and player.network:
		player.network.combat_intent(0,enemy.get_meta("server_id"))

func cancel() -> void:
	selected = null
	if player.network:
		player.network.combat_intent(0)

func _clear_input() -> void:
	if _input_seq >= 0:
		player.network.motion.cancel(_input_seq)
	if not _windup_key.is_empty():
		player.stop_skill()
		_windup_key = ""
	_input_seq = -1
	_basic_ack_tick = -1
	skills.pressed_slot = -1

func _anticipate(seq: int, slot: int, victim: int) -> void:
	if not _windup_key.is_empty() and slot == skills.pressed_slot and victim == _windup_victim:
		return # Repeated key-down must not restart the same anticipation.
	_clear_input()
	if slot < 0 or slot >= skills.actions.size() or (slot == 0 and not victim):
		return
	var key: String = skills.actions[slot]
	if not skills.definitions.has(key) or health <= 0 or player.defeated or player.bone_bound:
		return
	if skills.global_cd > 0 or skills.cooldowns.has(key) or not skills.casting.is_empty() or hud.stuns.has(player):
		return
	if slot == 0 and skills.basic_remaining > 0:
		return
	_input_seq = seq
	_input_time = 0
	skills.pressed_slot = slot
	var row: Dictionary = skills.definitions[key]
	if row.trigger_range > 0:
		var enemy := _victim(player.network, victim)
		if not enemy or (enemy is PopulationActor and not enemy.targetable()):
			return
		if victim < 0 and (not enemy.get_meta("hostile",false) or enemy.get_meta("inspect_hp",1) <= 0):
			return
		var distance := player.global_position.distance_to(enemy.global_position)
		var limit: float = row.trigger_range + (enemy.body_radius if enemy is PopulationActor else .4)
		if distance > 30:
			return
		if enemy is PopulationActor and enemy.chest:
			# Walk up to a chest with empty hands. The server opens it.
			if slot == 0:
				player.network.approach(enemy.global_position,enemy.chest.REACH+enemy.body_radius)
			return
		if distance > limit:
			player.network.approach(enemy.global_position,limit)
			return
		if not _clear_sight(player.global_position,enemy.global_position):
			return
		player.face_point(enemy.global_position)
	var seconds := (float(row.cast_time_ms) + float(row.execution_time_ms)) * .001
	if slot > 1 or seconds <= 0 or player._attacking or player.inspection_freeze:
		return
	# A stationary swing supersedes a pending walk without sending a STOP
	# that could cancel the very attack we just requested.
	player.network.motion.begin(seq,PackedVector3Array([player.global_position]))
	player.play_attack(key.left(-3),seconds,true)
	if player._attacking:
		_windup_key = key
		_windup_victim = victim
		player._ap.speed_scale = 0.0

# Basic attacks have a separate cadence from the GCD and item cooldowns.
# Snapshot the speed once at cast start, including temporary speed stacks.
func _track_basic(me: Dictionary) -> void:
	if me.hp <= 0:
		_basic_ready = 0
		return
	var cast: Dictionary = me.get("cast",{})
	if cast.get("slot",-1) != 0 or cast.start == _basic_start:
		return
	_basic_start = cast.start
	var speed := 100 + int(skills.stats.get("combat_speed_percent",0))
	for key in me.effects:
		var values: Dictionary = _effects.get(key,{}).get("values",{})
		speed += int(values.get("combat_speed:flat",0)) * int(me.effects[key].count)
	# Rust adjusted_ticks(1500, speed), in 10 ms ticks.
	var ticks := floori(15000.0 / maxi(10,speed))
	_basic_ready = _basic_start + ticks
	skills.basic_interval = ticks * .01

func _tick_input(delta: float) -> void:
	if _input_seq < 0:
		return
	_input_time += delta
	if _input_time > 1.5 or player.defeated or player.bone_bound:
		_clear_input()
	elif not _windup_key.is_empty() and player._attacking:
		var phase: float = player.impact_phase() * .3 * (1.0 - exp(-12.0 * _input_time))
		player._ap.seek(player._ap.current_animation_length * phase,true)

func _physics_process(delta: float) -> void:
	var net: Node = player.network
	if net == null or not net.self_id:
		return
	if net.retry_until:
		return
	_tick_input(delta)
	while not net.combat_frames.is_empty() and net.combat_frames.front().tick <= net.clock:
		var next: Dictionary = net.combat_frames.pop_front()
		if not last_frame.is_empty() and resume_generation == net.resumed:
			_compare_effects(last_frame,next,net.self_id)
		_prior = last_frame if resume_generation == net.resumed else {}
		last_frame = next
		_apply_frame(net,last_frame)
		_show_healing(net)
		if _input_seq >= 0 and ((int(next.selection_ack) - _input_seq) & 65535) < 32768:
			# The command acknowledgement can precede the basic cast by
			# one 50 ms combat step. Don't abort and restart the same swing.
			if skills.pressed_slot == 0 and not _windup_key.is_empty() and _basic_ack_tick < 0:
				_basic_ack_tick = next.tick
			elif _basic_ack_tick < 0 or next.tick >= _basic_ack_tick + 5:
				_clear_input()
		frame_applied.emit(last_frame)
	# Positions and the safe layout can arrive between combat snapshots.
	_sync_stances(net,last_frame)
	if last_frame.is_empty():
		return
	var me: Dictionary = last_frame.heroes.get(str(net.self_id),{})
	if me.is_empty():
		return
	var now: float = net.clock
	for enemy in net.monsters.actors.values():
		if enemy.dragon_fx:
			if not enemy._dead:
				enemy.dragon_fx.sample_raid(now,hud.windups.get(enemy,{}))
		elif enemy.strike:
			var strike = enemy.strike
			var wind: Dictionary = hud.windups.get(enemy,{})
			if wind and wind.start != strike.start:
				strike.begin(wind.start,wind.end,_hero(net,wind.victim),wind.key,wind.reach)
			if not wind and strike.visible and not strike.landed:
				strike.stop_cast()
			elif strike.visible:
				strike.sample(now)
		elif enemy.frost:
			var cast_state: Dictionary = hud.windups.get(enemy, {})
			if cast_state and enemy.frost.start != cast_state.start:
				var victim := _hero(net,cast_state.victim)
				if victim:
					var direction: Vector3 = victim.global_position-enemy.global_position
					enemy.rotation.y = atan2(direction.x,direction.z)+enemy.yaw_offset
			enemy.frost.sample(now,cast_state)
	for body in hud.stuns:
		if not is_instance_valid(body):
			continue
		var visual: Node3D = body._model if body is PopulationActor else body._pivot
		if visual and visual.has_meta("stun_rest"):
			var fade := clampf((hud.stuns[body]-now)/18.0,0,1)
			visual.rotation.z = float(visual.get_meta("stun_rest")) + sin(now*.085)*.065*fade
	skills.basic_remaining = maxf(0,(_basic_ready-now)*.01)
	skills.global_cd = maxf(0,(last_frame.gcd-now)*.01)
	skills.cooldowns.clear()
	for key in last_frame.cooldowns:
		if last_frame.cooldowns[key] > now:
			skills.cooldowns[key] = (last_frame.cooldowns[key]-now)*.01
	skills.buffs = _statuses(me,now)
	_effect_focus = me.target if me.target else last_frame.get("inspected",0)
	var opponent: Dictionary = last_frame.heroes.get(str(-_effect_focus),{}) if _effect_focus < 0 else last_frame.monsters.get(str(_effect_focus),{})
	skills.debuffs = _statuses(opponent,now)
	skills.casting = ""
	for key in last_frame.heroes:
		var actor: Node = _hero(net,int(key))
		if not actor:
			continue
		var state: Dictionary = last_frame.heroes[key]
		var buffs := _statuses(state,now)
		if buffs.has("bone_prison") and state.hp>0:
			# Resume mid-cage on a late snapshot instead of replaying the entrance.
			var duration:float = skills.definitions.bone_prison.duration_ms*.001
			preload("res://scripts/bone_prison.gd").show_on(actor,true,maxf(0.,duration-buffs.bone_prison.time))
		var fx: Node = _fx(actor)
		if actor != player:
			var was_visible: bool = actor.visible
			_sync_peer_visibility(net,actor,fx,state,buffs)
			if was_visible != actor.visible:
				# The normal 75 ms map refresh can leave a stale stealth marker.
				hud.get_node("Minimap").queue_redraw()
		fx.sync(buffs)
		if state.hp > 0:
			actor.shield_motion.sync_guard(buffs)
		actor.shield_motion.tick(delta,buffs,state.get("cast",{}).get("key",""))
		actor.armor_motion.tick(delta)
		if not state.has("cast"):
			continue
		var cast: Dictionary = state.cast
		var seconds := maxf(.01,(cast.end-cast.start)*.01)
		var left := maxf(0,(cast.end-now)*.01)
		# Follow the same buffered timeline as projectiles when delivery stalls.
		if cast.slot in [0,1] and actor._attacking and actor._ap.current_animation == actor._attack_clip:
			var phase := lerpf(_cast_lead if actor == player else 0.0, actor.impact_phase(), clampf(1.0-left/seconds,0,1))
			if cast.victim < 0 and actor._attack_clip not in ["BowShot","Cast"]:
				# At the end of a swing TCP may still be waiting for the
				# resolution. Never run through contact on the render clock.
				actor.buffer_contact(phase,left)
			elif absf(actor.attack_progress()-phase) > .02:
				actor._ap.seek(actor._ap.current_animation_length * phase,true)
		var id: String = cast.key.left(-3)
		var enemy: Node = _victim(net,cast.victim)
		if actor == player and cast.slot != 0:
			skills.casting = cast.key
			skills.duration = seconds
			skills.left = left
		if cast.slot != 0:
			GameAudio.advance_skill(left,null if actor == player else actor)
		if cast.slot != 0 and fx.COLORS.has(id):
			fx.windup(id,int(cast.key.right(1)),1-left/seconds,left,enemy)
		elif actor._is_bow and enemy:
			fx.shoot("basic",int(cast.key.right(1)),enemy,(1-left/seconds-.31)/.69)

## The server sends no healing event. What health gained beyond the damage of
## the same frame is healing. Nothing for a revival or a new maximum.
static func healing(before: Dictionary, after: Dictionary, events: Array, id: int, hero: bool) -> int:
	if before.is_empty() or before.hp <= 0 or after.hp <= 0 or before.max != after.max:
		return 0
	var gained: int = int(after.hp)-int(before.hp)
	for ev in events:
		if ev[2] == id and ev[0] in (["hurt","duel_hit"] if hero else ["hit"]):
			gained += int(ev[4])
	return maxi(0,gained)

func _show_healing(net: Node) -> void:
	var events: Array = last_frame.get("events",[])
	for group in ["heroes","monsters"]:
		var hero: bool = group == "heroes"
		var before: Dictionary = _prior.get(group,{})
		for key in last_frame[group]:
			var amount := healing(before.get(key,{}),last_frame[group][key],events,int(key),hero)
			if amount <= 0:
				continue
			var actor: Node3D = _hero(net,int(key)) if hero else net.monsters.actors.get(int(key))
			if is_instance_valid(actor) and not (actor is PopulationActor and actor.chest):
				feel.healed(actor,amount,actor==player or actor==selected)

# Compare buffered frames, never rendered frames. Initial snapshots, retargets
# and reconnects must not retrigger every previously active effect.
func _compare_effects(before: Dictionary, after: Dictionary, self_id: int) -> void:
	var me := str(self_id)
	if not before.heroes.has(me) or not after.heroes.has(me):
		return
	_effect_audio(before.heroes[me],after.heroes[me],true)
	var victim: int = after.heroes[me].target
	if victim == 0 or before.heroes[me].target != victim:
		return
	var group := "heroes" if victim < 0 else "monsters"
	var id := str(absi(victim))
	if before[group].has(id) and after[group].has(id):
		_effect_audio(before[group][id],after[group][id],false)

func _effect_audio(before: Dictionary, after: Dictionary, own: bool) -> void:
	var previous: Dictionary = before.get("effects",{})
	var active: Dictionary = after.get("effects",{})
	for key in active:
		if previous.has(key) and previous[key].count >= active[key].count:
			continue
		var harmful: bool = skills.definitions.get(key,{}).get("target","self") == "enemy"
		GameAudio.effect(own,harmful)

# Selection can change before the server acknowledges a new combat focus.
# Read the displayed actor's own snapshot, including non-targeted wounded mobs.
func effects_for(actor: Node) -> Dictionary:
	if actor == player:
		return skills.buffs
	if not actor or last_frame.is_empty():
		return {}
	var peer := actor.has_meta("peer_id")
	var id: int = actor.get_meta("peer_id" if peer else "server_id",0)
	if id == 0:
		return {}
	if _effect_focus == (-id if peer else id):
		return skills.debuffs
	var group: Dictionary = last_frame.heroes if peer else last_frame.monsters
	var state: Dictionary = group.get(str(id),{})
	if state.get("effects",{}).is_empty():
		return {}
	return _statuses(state,player.network.clock)

func _statuses(state: Dictionary, now: float) -> Dictionary:
	var result := {}
	for key in state.get("effects",{}):
		# Drives the lid of a chest. Players are not shown a timer.
		if key == "chest_open": continue
		var e: Dictionary = state.effects[key]
		result[key] = {"count":e.count,"tier":e.tier,"time":maxf(0,(e.end-now)*.01),"absorbed":e.absorbed}
	return result

# Re-evaluate membership on every playback step, even during an existing veil.
static func _sync_peer_visibility(net: Node, actor: CharacterBody3D, fx: Node3D, state: Dictionary, buffs: Dictionary) -> void:
	var member: String = state.get("name","")
	var ally: bool = not member.is_empty() and net.chat != null and net.chat.social.party.has(member)
	# In a ranked match only the team counts.
	if net.arena and net.arena.active:
		ally = net.arena.is_mate(int(actor.get_meta("peer_id",0)))
	actor.visible = not buffs.has("stealth") or ally
	actor.collision_layer = (1 << 19) if actor.visible and state.hp > 0 else 0
	fx.visible = actor.visible

func _hero(net: Node, id: int) -> CharacterBody3D:
	return player if net.self_id == id else net.peers.get(id)

func _fx(actor: CharacterBody3D) -> Node:
	if actor == player:
		return skills.fx
	if not actor.has_meta("combat_fx"):
		var fx := preload("res://scripts/skill_fx.gd").new()
		fx.player = actor
		add_child(fx)
		actor.set_meta("combat_fx",fx)
		actor.tree_exiting.connect(fx.queue_free)
	return actor.get_meta("combat_fx")

func _mark_duel_area(frame: Dictionary) -> void:
	var area: Dictionary = frame.get("duelArea",{})
	if boundary == null:
		if area.is_empty():
			return
		boundary = preload("res://scripts/duel_boundary.gd").new()
		add_child(boundary)
	boundary.present(area)

func _mark_safe_zones(net: Node) -> void:
	var here: bool = net.safe_zones.get("region","") == RegionState.current_id() and not (net.arena and net.arena.active)
	if not here:
		if safe_border:
			safe_border.hide()
		return
	# The ground has to be there to lay the border on it.
	if not get_parent().links_ready:
		return
	if safe_border == null:
		safe_border = preload("res://scripts/safe_zone_border.gd").new()
		add_child(safe_border)
	safe_border.present(net.safe_zones,player.global_position)

## Tell the player about crossing the edge of a safe zone. The first frame on a
## map only sets the state, and arena matches have their own rules.
var _zone := -1
func _note_zone(net: Node) -> bool:
	if net.arena and net.arena.active:
		_zone = -1
		return false
	var crossed := _zone >= 0 and _zone != int(pvp)
	if crossed:
		hud.announce_zone(not pvp)
	_zone = int(pvp)
	return crossed

# Follow the same server safety flag as the HUD for our own hero. Other
# players can be on the opposite side of the border from this client.
func _sync_stances(net: Node, frame: Dictionary) -> void:
	var arena: bool = net.arena != null and net.arena.active
	var duel: bool = frame.get("duel",false)
	var area: Dictionary = net.safe_zones
	var mapped: bool = area.get("region","") == RegionState.current_id()
	if arena or duel:
		player.carry.set_safe(false)
	elif not frame.is_empty():
		player.carry.set_safe(not pvp)
	elif mapped:
		player.carry.follow_zone(area,player.global_position)
	for id in net.peers:
		var peer: CharacterBody3D = net.peers[id]
		if arena or (duel and id == frame.opponent):
			peer.carry.set_safe(false)
		elif mapped:
			peer.carry.follow_zone(area,peer.global_position)

func _apply_frame(net: Node, frame: Dictionary) -> void:
	_guarded.clear()
	var me: Dictionary = frame.heroes.get(str(net.self_id),{})
	if me.is_empty():
		return
	_track_basic(me)
	hud.show()
	hud.engagement = frame.get("engagement",0)
	hud.foes = frame.get("foes",[])
	if net.chat:
		net.chat.social.duel(frame.opponent if frame.invited else 0,frame.opponentName)
	duel_label.text = ""
	if frame.invited:
		duel_label.text = "%s challenges you   ·   %s accept   %s decline" % [frame.opponentName,Controls.tag(KEY_F6),Controls.tag(KEY_F7)]
	elif frame.duel:
		var rival: Dictionary = frame.heroes.get(str(frame.opponent),{})
		if rival:
			duel_label.text = "%s   %d / %d HP   ·   %s to target" % [frame.opponentName,rival.hp,rival.max,Controls.tag(KEY_J)]
	_mark_duel_area(frame)
	_mark_safe_zones(net)
	pvp = frame.get("pvp",false)
	var crossed := _note_zone(net)
	health = me.hp
	maximum = me.max
	# Ignore buffered frames predating the click, including across sequence wrap.
	var pending: int = net.selection_sequence
	if pending < 0 or resume_generation != net.resumed or ((int(frame.get("selection_ack",0))-pending) & 65535) < 32768:
		net.selection_sequence = -1
		target = net.monsters.actors.get(me.target)
		var focus: int = me.target if me.target else frame.get("inspected",0)
		if focus:
			selected = _victim(net,focus)
			if selected is PopulationActor and not selected.targetable():
				selected = null
				target = null
		elif is_instance_valid(selected) and (selected is PopulationActor or selected.has_meta("peer_id")):
			selected = null
	# The server sends its own line about the same crossing.
	if frame.message != "" and not (crossed and "safe zone" in frame.message.to_lower()):
		hud.notify(frame.message)
	hud.windups.clear()
	hud.stuns.clear()
	for key in frame.heroes:
		var hero := _hero(net,int(key))
		if not hero:
			continue
		var state: Dictionary = frame.heroes[key]
		if not state.has("cast"):
			hero.release_contact()
		hero.set_meta("inspect_name",state.get("name","Player"))
		hero.set_meta("hostile",state.get("hostile",false))
		hero.set_meta("inspect_hp",state.hp)
		hero.set_meta("inspect_max",state.max)
		_control_feedback(hero,state)
		if state.hp <= 0 and not hero.defeated:
			hero.fall_in_battle()
		elif state.hp > 0 and hero.defeated:
			hero.revive_at(hero.global_position)
	for id in net.monsters.actors:
		var enemy: PopulationActor = net.monsters.actors[id]
		if enemy._dead:
			continue
		var status: Dictionary = frame.monsters.get(str(id),{})
		if enemy.chest and status.get("effects",{}).has("chest_open"):
			enemy.show_open(net,status.effects.chest_open.next)
		if enemy.species in ["kharoz","veyl","vorrakh"] and enemy.strike:
			var key := "blood_contract" if enemy.species=="veyl" else "sun_seal"
			var seal:Dictionary = status.get("effects",{}).get(key,{})
			var remaining := 1.
			if seal:
				remaining = (seal.end-frame.tick)*10./skills.definitions[key].duration_ms
			enemy.strike.sun_seal(not seal.is_empty(),status.get("hp",enemy.base_health)>=enemy.base_health,remaining)
		if enemy.species=="veyl" and enemy.strike:
			var debtor := int(status.get("effects",{}).get("blood_contract",{}).get("source",0))
			enemy.strike.contract_holder(_hero(net,debtor) if debtor else null)
		_control_feedback(enemy,status)
		if status.has("windup"):
			hud.windups[enemy] = status.windup
		var eclipsed := enemy.eclipsed()
		enemy.health = status.get("hp",enemy.base_health)
		enemy.max_health = status.get("max",enemy.base_health)
		if enemy == target and not eclipsed and enemy.eclipsed():
			hud.notify("Total eclipse  ·  The Seraph casts more frequently",2.4)
	# A fresh snapshot can arrive halfway through a cast, or after a missed cancel.
	if resume_generation != net.resumed:
		GameAudio.cancel_skill()
		_cast_lead = 0.0
		_clear_input()
		resume_generation = net.resumed
		for key in frame.heroes:
			var id := int(key)
			var actor := _hero(net,id)
			if not actor:
				continue
			if actor != player:
				GameAudio.cancel_skill(actor)
			_fx(actor).interrupt()
			actor.stop_skill()
			actor.shield_motion.reset()
			actor.armor_motion.action = ""
			var wind: Dictionary = frame.heroes[key].get("cast",{})
			if wind and not frame.events.any(func(e): return e[0]=="cast" and e[1]==id):
				_event(net,["cast",id,wind.victim,wind.key,wind.end-wind.start])
	for ev in frame.events:
		_event(net,ev)

func _control_feedback(actor: Node3D, state: Dictionary) -> void:
	var effects: Dictionary = state.get("effects",{})
	var until := maxf(effects.get("aspis_stun",{}).get("end",0),effects.get("bonk_stun",{}).get("end",0))
	if actor is CharacterBody3D:
		var prison_end: float = effects.get("bone_prison",{}).get("end",0)
		until = maxf(until,prison_end)
		if prison_end <= last_frame.tick or state.hp <= 0:
			preload("res://scripts/bone_prison.gd").show_on(actor,false)
	var visual: Node3D = actor._model if actor is PopulationActor else actor._pivot
	if until > last_frame.tick and state.hp > 0:
		hud.stuns[actor] = until
		if visual and not visual.has_meta("stun_rest"):
			visual.set_meta("stun_rest",visual.rotation.z)
			if actor is PopulationActor:
				actor.combat_pose("hit",(until-last_frame.tick)*.01)
	elif visual and visual.has_meta("stun_rest"):
		visual.rotation.z = visual.get_meta("stun_rest")
		visual.remove_meta("stun_rest")

# Damage carries no ability. A hit in the frame where its attacker resolved a
# skill on that victim belongs to the skill. Earlier hits in a frame that also
# has later ones, and hits without a resolution, are damage over time.
func _hit_key(ev: Array) -> String:
	if not ev[3].is_empty():
		return ev[3]
	var seen := false
	var key := ""
	var late := false
	for other in last_frame.get("events",[]):
		if other[0] == "resolve" and other[1] == ev[1] and absi(other[2]) == absi(ev[2]):
			key = other[3]
			late = seen
		elif is_same(other,ev):
			seen = true
			if not key.is_empty():
				return key
		elif late and other[0] == ev[0] and other[1] == ev[1] and other[2] == ev[2]:
			return ""
	return key

func _monster_key(ev: Array, victim: Node3D) -> String:
	if _prior.get("monsters",{}).get(str(ev[1]),{}).has("windup"):
		return "strike"
	return "strike" if ev[4]*40 >= int(victim.get_meta("inspect_max",500)) else ""

# The live server sends no block event, but each hero's shield totals and timed
# block travel with the same frame as the damage. Compare them once per frame.
func _defended(id: int, victim: CharacterBody3D, source: Node3D, ability := "") -> bool:
	# A timed parry consumes one contact. Don't hide another player's
	# armor hit just because it arrived in the same combat frame.
	if _guarded.has(id):
		return _guarded[id] == source
	var before: Dictionary = _prior.get("heroes",{}).get(str(id),{}).get("effects",{})
	var after: Dictionary = last_frame.heroes.get(str(id),{}).get("effects",{})
	var outcome := _guard_outcome(before,after,last_frame.tick)
	if outcome.is_empty():
		return false
	_guarded[id] = source
	var fx := _fx(victim)
	fx.threat = source.global_position if is_instance_valid(source) else Vector3.INF
	if outcome.parry:
		fx.shield_block("round_bash",outcome.tier)
	else:
		fx.blocked(outcome.tier,outcome.broken)
	feel.guarded(victim,source,outcome.tier,outcome.parry,outcome.broken,ability)
	return true

static func _guard_outcome(before: Dictionary, after: Dictionary, tick: int) -> Dictionary:
	var counter: Dictionary = after.get("counter_strike",{})
	var gained: bool = not counter.is_empty() and counter.end > before.get("counter_strike",{}).get("end",0)
	if before.has("timed_block") and not after.has("timed_block") and (gained or before.timed_block.end > tick):
		return {"parry":true,"broken":false,"tier":before.timed_block.tier}
	if gained and not after.has("timed_block"):
		return {"parry":true,"broken":false,"tier":counter.tier}
	for key in ["tower_bubble","patch_up_shield","guardian_shield","bulwark_shield"]:
		if not before.has(key):
			continue
		if not after.has(key):
			if before[key].end > tick:
				return {"parry":false,"broken":true,"tier":before[key].tier}
		elif after[key].absorbed > before[key].absorbed:
			return {"parry":false,"broken":false,"tier":after[key].tier}
	return {}

const PassiveFX := preload("res://scripts/accessory_passives.gd")

func _weapon_contact(actor: CharacterBody3D, armor: bool, key: String, observer_at: CharacterBody3D = null) -> void:
	var skill: bool = skills.definitions.get(key,{}).has("cooldown_ms")
	GameAudio.weapon_contact(actor,armor,key.left(-3) if skill else "",feel.weapon_names.get(key,""),observer_at)

func _event(net: Node, ev: Array) -> void:
	var kind: String = ev[0]
	var key: String = ev[3]
	var amount: int = ev[4]
	if kind == "monster_impact":
		var attacker = net.monsters.actors.get(ev[1])
		if attacker and not attacker.strike and not attacker.dragon_fx and not attacker.frost:
			preload("res://scripts/monster_attack_audio.gd").contact(attacker,attacker.species)
		elif attacker and attacker.frost and key=="winters_maw":
			attacker.frost.release(amount,true)
		elif attacker and attacker.strike:
			attacker.strike.release(amount,_hero(net,ev[2]),key)
			# Corona is an area cast. The primary target may have escaped,
			# and the damage records can precede the impact in this frame.
			if key == "lantern_corona" and attacker.strike.visible and attacker.strike.landed:
				for hit in last_frame.events:
					if hit[0]=="hurt" and hit[1]==ev[1] and hit[4]>0:
						var victim := _hero(net,hit[2])
						if victim and victim.visible:
							attacker.strike.spell_fx.hit_at(victim.global_position)
		return
	if kind == "frost_wave":
		var boss = net.monsters.actors.get(ev[1])
		if boss and boss.frost:
			boss.frost.release(amount)
		return
	var incoming := kind in ["swing","hurt","down"]
	var actor := _hero(net,ev[2] if incoming else ev[1])
	var enemy: Node = _victim(net,ev[1] if incoming else ev[2])
	if kind == "duel_hit":
		var victim := _hero(net,ev[2])
		if victim:
			var ability := _hit_key(ev)
			PassiveFX.playback(_fx(victim),"defend")
			var held := _defended(ev[2],victim,actor,ability)
			if not held and amount > 0 and not ability.is_empty():
				if victim == player or actor == player:
					_weapon_contact(actor,true,ability)
				elif actor:
					_weapon_contact(actor,true,ability,victim)
			feel.landed(actor,victim,amount,ability,victim==player or actor==player,ev[1],held,last_frame.tick)
		return
	if kind == "death" and enemy:
		if selected == enemy:
			selected = null
		if target == enemy:
			target = null
		enemy.kill(net,last_frame.tick)
		if actor == player:
			hud.notify(enemy.display_name+" defeated  ·  %s to collect loot" % Controls.tag(KEY_L))
		return
	if kind == "broken" and enemy:
		enemy.combat_pose("hit",.24)
		hud.interruption(enemy)
		return
	if kind == "hit" and enemy:
		var ability := _hit_key(ev)
		if actor == player and amount > 0:
			_weapon_contact(actor,false,ability)
		feel.landed(actor,enemy,amount,ability,actor==player,ev[1],false,last_frame.tick)
		return
	if not actor:
		return
	var fx := _fx(actor)
	var id := key.left(-3)
	var tier := maxi(1,int(key.right(1)))
	# Instant armor may resolve while a different weapon cast is still live.
	var active: String = last_frame.heroes.get(str(ev[1]),{}).get("cast",{}).get("key","")
	var overlay: bool = id in actor.armor_motion.POSES and active!="" and active!=key
	var peer: CharacterBody3D = null if actor == player else actor
	if kind in ["cancel","down","interrupted"] and not overlay:
		GameAudio.cancel_skill(peer)
	match kind:
		"accessory","ring":
			PassiveFX.playback(fx,key,enemy,amount)
		"swing":
			if enemy and not enemy.frost and not enemy.strike and not enemy.dragon_fx:
				var dir: Vector3 = actor.global_position-enemy.global_position
				enemy.rotation.y = atan2(dir.x,dir.z)+enemy.yaw_offset
				enemy.combat_pose("attack",enemy.attack_duration)
		"down":
			if actor == player:
				hud.notify("Defeated  ·  Returning to the landing",3.0)
		"interrupted":
			hud.interruption(actor)
		"hurt":
			if actor == player and amount > 0:
				GameAudio.impact(true)
			var held := _defended(ev[2],actor,enemy)
			feel.landed(enemy,actor,amount,_monster_key(ev,actor),actor==player,ev[1],held)
			PassiveFX.playback(fx,"defend")
		"block":
			# Only the reference server reports a block. Don't play it twice.
			_guarded[ev[1]] = enemy
			fx.threat = enemy.global_position if enemy else Vector3.INF
			feel.guarded(actor,enemy,amount,key == "round_bash")
			if key == "round_bash":
				fx.shield_block(key,amount)
			else:
				fx.blocked(amount)
		"cancel":
			fx.interrupt()
			actor.stop_skill()
			actor.armor_motion.action = ""
			actor.shield_motion.reset()
		"cast":
			if enemy:
				actor.face_point(enemy.global_position)
			var timed_skill: bool = skills.definitions.get(key,{}).has("cooldown_ms")
			var seconds := maxf(.12,amount*.01)
			if peer and ev[2] < 0 and not timed_skill and feel.weapon_names.has(key):
				var swing := "weapons/%s_attack" % feel.weapon_names[key]
				if ResourceLoader.exists(GameAudio.ROOT+swing+".wav"):
					GameAudio.peer_contact(peer,"WeaponSwing",swing)
			if timed_skill and not overlay:
				var cast: Dictionary = last_frame.heroes.get(str(ev[1]),{}).get("cast",{})
				var remaining := float(cast.end - maxf(last_frame.tick,net.clock)) if cast.get("key","") == key else float(amount)
				GameAudio.start_skill(remaining*.01,id,peer)
			if actor == player and not overlay:
				_cast_lead = 0.0
				# Continue the same swing, blending from its current pose to
				# contact at the confirmed impact tick. Never restart it.
				var matches: bool = _windup_key == key and _windup_victim == ev[2] and player._attacking
				# Repeated presses can be in flight when the first cast arrives.
				var acknowledged := ((int(last_frame.selection_ack) - _input_seq) & 65535) < 32768
				if matches and (acknowledged or skills.pressed_slot == 0):
					_cast_lead = player.attack_progress()
					_windup_key = ""
					_clear_input()
					if not timed_skill:
						GameAudio.attack(player)
					# Advance only the remaining arc. Running the full clip rate
					# would repeatedly seek backwards during the confirmed cast.
					player.scale_attack_to_impact(seconds,_cast_lead)
					return
				_clear_input()
			if not overlay:
				actor.stop_skill()
			if id in actor.armor_motion.POSES:
				actor.armor_motion.begin(id,seconds)
			elif id in actor.shield_motion.GUARDS or id == "aspis_shield_slam":
				actor.shield_motion.begin(id,seconds,enemy)
			else:
				actor.play_attack(id,seconds,timed_skill)
				actor.scale_attack_to_impact(seconds)
		"resolve":
			if ev[2] < 0 and feel.weapon_names.has(key) and not overlay:
				actor.confirm_contact()
			if not overlay:
				fx.interrupt()
			var basic: bool = not skills.definitions[key].has("cooldown_ms")
			if not basic:
				if not overlay:
					GameAudio.release_skill(peer)
				GameAudio.resolve_skill(id,peer)
			PassiveFX.playback(fx,"hit" if basic else "cast")
			if enemy and id in ["kindle","firebolt","auto_attack_s_staff","dstaff_entangling_roots"]:
				var element := "fire" if id in ["kindle","firebolt"] else "frost"
				var victims: Dictionary = last_frame.heroes if ev[2] < 0 else last_frame.monsters
				if id == "dstaff_entangling_roots" and victims.get(str(absi(ev[2])),{}).get("effects",{}).has("nature_root"):
					element = "nature"
				fx.elemental(element,tier,enemy,basic)
			elif enemy and basic and actor._is_bow:
				fx.arrow_hit(enemy)
			elif fx.COLORS.has(id) and (enemy or not skills._needs_target(key)):
				fx.resolve(id,tier,actor.global_position,enemy)
