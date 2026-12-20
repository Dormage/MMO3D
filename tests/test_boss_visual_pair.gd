extends "res://tests/test_online_boss.gd"
## Run alongside BossVisualEncounter with --region, --fight and optional --observer.
var id := 0
var stop := 0

func record_frame(snapshot: Dictionary) -> void:
	if not id:
		for key in first.monsters.actors:
			if first.monsters.actors[key].species==subject:
				id=key
				break
	if not id: return
	for ev in snapshot.events:
		if ev[1]==id and ev[0] in ["monster_impact","frost_wave","hurt","swing"]:
			print("EVENT ",JSON.stringify(ev))
		if ev[0]=="death" and ev[2]==id: stop=snapshot.tick+75

var times := []
var begin := 0
func collect() -> void:
	var now := Time.get_ticks_usec()
	if begin>0:
		times.append(now-begin)
	begin=now

func run() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--fight="):
			subject = arg.trim_prefix("--fight=")
	var slot := int(OS.get_cmdline_user_args().has("--observer"))
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.8).timeout
	first = game.player.network
	if not await login(first,subject+str(slot)):
		return fail("Login "+subject)
	battle = game.combat
	battle.frame_applied.connect(record_frame)
	var last := -1
	var retry := 0
	var opened := 0
	var impact_seen := {}
	var gate := 0
	var last_state := ""
	for i in 5500:
		await physics_frame
		var frame: Dictionary = battle.last_frame
		if not id or frame.is_empty() or first.peers.is_empty():
			continue
		var mob = first.monsters.actors.get(id)
		if not mob:
			if opened and impact_seen.size()>=2: break
			continue
		var fx = mob.frost if mob.frost else mob.strike
		var me = frame.heroes[str(first.self_id)]
		if not opened and mob.global_position.distance_to(game.player.global_position)<11:
			opened=frame.tick
			print("NEAR ",opened)
			if DisplayServer.get_name() != "headless": process_frame.connect(collect)
		if not opened: continue
		if last!=frame.tick:
			last=frame.tick
			var state := ""
			if mob.strike and mob.strike.sealed:
				state="ward"
				if subject in ["kharoz","veyl","vorrakh"]:
					var name := "blood_contract" if subject=="veyl" else "sun_seal"
					var seal:Dictionary = frame.monsters[str(id)].effects[name]
					var left:float = mob.strike.ward.material_override.get_shader_parameter("remaining")
					if not is_equal_approx(left,(seal.end-frame.tick)/650.):
						return fail(name+" countdown")
					if subject=="veyl":
						var chain = mob.strike.tether
						if not chain or not chain.visible or chain.holder!=battle._hero(first,int(seal.source)):
							return fail("Blood Contract attached to the wrong player")
						if not is_equal_approx(chain.remaining,left):
							return fail("Blood Contract chain out of phase")
						state="tether"
			elif subject=="veyl" and mob.strike.tether and mob.strike.tether.visible:
				return fail("Lingering Blood Contract")
			for key in frame.heroes:
				var body = battle._hero(first,int(key))
				if body and body.has_node("BonePrison"): state="prison"+key
			if state!=last_state:
				print("STATUS ",last," ",state)
				last_state=state
			if last>opened+670 and not stop and last>=retry and me.target==0:
				first.combat_intent(0,id)
				retry=last+50
			if me.target==id and last%30==0:
				if me.effects.has("execution_window") or me.effects.get("trained_shot",{}).get("count",0)>=2:
					first.combat_intent(1)
				elif last%120==0:
					first.combat_intent(4)
		if fx and fx.visible:
			var hit:bool = fx.released if mob.frost else fx.landed
			var count:int = fx.blades.visible_instance_count if mob.frost else fx.pieces.visible_instance_count
			var role:String = ("nova" if fx.maw else "attack") if mob.frost else fx.role
			if hit: impact_seen[fx.impact]=true
			if int(first.clock/5)!=gate:
				gate=int(first.clock/5)
				if subject in ["prismarch","azure_dragon","eclipse_seraph","ossivar","kharoz","veyl","vorrakh","vesperion"]:
					var effect = fx.spell_fx
					var batch:MultiMesh = effect.get({"prismarch":"gems","azure_dragon":"bolts",
						"eclipse_seraph":"blades","ossivar":"ribs","kharoz":"pillars","veyl":"coins","vorrakh":"fangs","vesperion":"bells"}[subject])
					print("FIELD ",JSON.stringify([fx.impact,first.clock,hit,role,
						batch.visible_instance_count,effect.field.get_shader_parameter("charge"),
						effect.field.get_shader_parameter("age"),fx.seal.scale.x]))
				elif subject=="rimefang":
					var phase:float = fx.field.get_shader_parameter("phase")
					var burst:bool = fx.field.get_shader_parameter("burst")
					print("FIELD ",JSON.stringify([fx.impact,first.clock,burst,role,
						fx.blades.visible_instance_count,1. if burst else 1.+phase,
						phase if burst else -1.,fx.get_child(0).scale.x]))
				print("POSE ",JSON.stringify([fx.start,fx.impact,first.clock,role,hit,mob._player.current_animation,mob._player.current_animation_position,count,mob.global_position.x,mob.global_position.z]))
		if (stop and last>=stop) or last>opened+6900:
			break
	if not times.is_empty():
		process_frame.disconnect(collect)
		times.sort()
		print("COMBAT_FPS ",subject," ",1e6*times.size()/times.reduce(func(a,b):return a+b)," p95 ms ",times[int(times.size()*.95)]/1000.)
	print("DONE ",subject," ",impact_seen)
	first.socket.close()
	for audio in root.find_children("*","AudioStreamPlayer",true,false):
		audio.stop()
	unload_current_scene()
	await create_timer(.5).timeout
	quit(0 if impact_seen.size()>=2 else 1)
