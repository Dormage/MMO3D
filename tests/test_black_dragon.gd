extends SceneTree
## Offline replay of the 100 Hz raid clock using all four production rigs.
class Clock extends Node:
	var clock := 0.

var errors := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	if not ok:
		errors += 1
		push_error(message)

func run() -> void:
	var roster = JSON.parse_string(FileAccess.get_file_as_string("res://data/dragon_lair_monsters.json"))
	var net := Clock.new()
	root.add_child(net)
	for row in roster.actors:
		var actor := PopulationActor.new()
		actor.configure(row)
		actor.add_to_group("server_monsters")
		root.add_child(actor)
		actor.set_physics_process(false)
		var fx := actor.dragon_fx
		var spells := {"breath":[130,5.],"nova":[175,4.]}
		if fx.adult:
			spells = {"nullfire":[130,13.],"rend":[70,10.],"cataclysm":[175,10.],"wingstorm":[460,13.]}
		var tick := 100
		for spell in spells:
			var wind := {"start":tick,"end":tick+spells[spell][0],"key":spell,"reach":spells[spell][1],"yaw":.37}
			fx.sample_raid(wind.end-1,wind)
			check(fx._warning.visible and fx._wave==null,spell+" erupted before impact")
			fx.sample_raid(wind.end+1,wind)
			check(not fx._warning.visible and fx._contact_done,spell+" missed impact")
			var wave := fx._wave
			check((wave!=null)==(spell!="rend"),spell+" elemental wave")
			var mouth := fx._mouth_pos()
			await process_frame
			check(fx._mouth_pos().distance_to(mouth)<.001,spell+" pose reset before draw")
			fx.sample_raid(wind.end+1,wind)
			check(fx._wave==wave and fx._mouth_pos().distance_to(mouth)<.001,spell+" duplicate sample changed pose")
			var recoil := []
			var record := func(): recoil.append(fx._mouth_pos().distance_to(mouth))
			actor.flinch.modification_processed.connect(record)
			actor.flinch.strike(Vector3.BACK,1.)
			for frame in 7:
				await process_frame
			actor.flinch.modification_processed.disconnect(record)
			check(not recoil.is_empty() and recoil.max()>.04 and fx.is_busy(),spell+" hit during cast")
			var follow := 15 if spell in ["wingstorm","rend"] else 24
			fx.sample_raid(wind.end+follow,wind)
			check(fx._tail_done and not fx._dust_puffs.is_empty(),spell+" missing tail impact")
			var tail := fx._bone_world(fx.skeleton.find_bone("Tail7"),Vector3.ZERO)
			check(tail.y>=-.01 and tail.y<fx.height*.06,spell+" ungrounded tail "+str(tail))
			actor.flinch.reset()
			fx.stop_raid()
			tick += 600
		# A cancelled windup must never generate a late hit on the next frame.
		fx.sample_raid(tick+50,{"start":tick,"end":tick+175,"key":"nova","reach":4.,"yaw":.2})
		fx.sample_raid(tick+55,{})
		await process_frame
		check(not fx.is_busy() and fx._wave==null and not fx._contact_done and actor._player.is_playing(),"failed to cancel nova")
		tick += 600
		# Enter death from a sampled cast with recoil in progress.
		var key := "wingstorm" if fx.adult else "breath"
		var wind := {"start":tick,"end":tick+spells[key][0],"key":key,"reach":spells[key][1],"yaw":0.}
		fx.sample_raid(tick+spells[key][0]*.5,wind)
		actor.flinch.strike(Vector3.RIGHT,1.)
		var airborne := fx._mouth_pos()
		net.clock = tick
		actor.kill(net,tick)
		check(actor._dead and actor.collision_layer==0 and not actor.flinch.active,"death still interactive")
		check(not fx.is_busy() and fx._mouth_pos().distance_to(airborne)<.001,"death snapped to idle")
		for t in [.14,.32,.53,.61,.66,.79,.91]:
			net.clock = tick+fx.death_length()*100.*t
			await process_frame
			await process_frame
			check(is_instance_valid(actor) and is_equal_approx(fx._death_phase,t),"incorrect death time")
			if t==.79:
				check(fx._mouth_pos().y>fx.height*.04 and fx._mouth_pos().y<fx.height*.18 and fx._dust_rings.size()==4,"incomplete collapse")
		net.clock += 200.
		await process_frame
		await process_frame
		check(not is_instance_valid(actor),"corpse retained")
		print("DRAGON_REPLAY ",row.key," ",spells.keys())
	net.queue_free()
	await create_timer(.25).timeout
	OS.delay_msec(180)
	print("DRAGON_FAILURES ",errors)
	quit(1 if errors else 0)
