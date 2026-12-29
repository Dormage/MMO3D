extends SceneTree
## Exercise the same viewer snapshot while changing the local selection.
class Viewer extends CharacterBody3D:
	var network := {"clock":100.0}

func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	var battle = load("res://scripts/online_combat.gd").new()
	var hero := Viewer.new()
	var net := hero.network
	battle.player = hero
	battle.skills = load("res://scripts/gear_skills.gd").new(battle)
	var mob := Node3D.new()
	var peer := Node3D.new()
	mob.set_meta("server_id",7)
	peer.set_meta("peer_id",7)
	net.clock = 100
	var cut := {"count":3,"tier":1,"end":450,"absorbed":0}
	var speed := {"count":2,"tier":2,"end":600,"absorbed":0}
	battle.last_frame = {"monsters":{"7":{"effects":{"guard_cut":cut}}},
			"heroes":{"7":{"effects":{"hunters_speed":speed}}}}
	battle.skills.buffs = {"stealth":{"count":1,"time":2.0}}
	battle._effect_focus = 7
	battle.skills.debuffs = battle._statuses(battle.last_frame.monsters["7"],net.clock)
	assert(battle.effects_for(hero).has("stealth"))
	assert(battle.effects_for(mob).guard_cut.count == 3)
	assert(battle.effects_for(peer).hunters_speed.time == 5.0)
	battle._effect_focus = -7
	battle.skills.debuffs = battle._statuses(battle.last_frame.heroes["7"],net.clock)
	net.clock = 250
	assert(battle.effects_for(peer).hunters_speed.count == 2)
	assert(battle.effects_for(mob).guard_cut.time == 2.0)
	battle.last_frame.monsters.clear()
	assert(battle.effects_for(mob).is_empty())
	mob.free()
	peer.free()
	# The fixture never enters the battle scene, so attach its pending UI nodes for cleanup.
	root.add_child(battle.challenge)
	battle.challenge.free()
	battle.duel_label.free()
	battle.gathering.sparks.free()
	battle.gathering.free()
	battle.free()
	hero.free()
	print("PASS health bar effects")
	quit()
