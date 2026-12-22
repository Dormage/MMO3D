extends "res://scripts/online_combat.gd"

# Capture every consumed server tick, even when a render frame drains several.
var log := {}
var actor_id: int
var actions := {}
var pending := {}
var raised := false
var arrows := {}
var trail := false
var motion := false
var pulses := {}
var cleared := {}
var drift := 0.0
var overlay_ok := false

func _apply_frame(net: Node, frame: Dictionary) -> void:
	super(net,frame)
	# A lethal resolve and both HP resets are published with duel=false.
	if frame.duel or (not log.is_empty() and not frame.events.is_empty()):
		# Hostility is viewer-relative. Check it from each side of the
		# town duel, then compare every shared field and event verbatim.
		var shared: Dictionary = frame.heroes.duplicate(true)
		for id in shared:
			assert(shared[id].hostile == (frame.duel and int(id) == frame.opponent))
			shared[id].erase("hostile")
		log[frame.tick] = [shared,frame.events]

func _event(net: Node, ev: Array) -> void:
	var actor := _hero(net,actor_id)
	if not actor:
		super._event(net,ev)
		return
	var fx := _fx(actor)
	var first := fx.get_child_count()
	var charge = fx.charge
	var projectile = fx.arrow if actor._is_bow else fx.bolt
	_observe(net,ev)
	if ev[1]==actor_id and ev[0]=="cancel" and actor.armor_motion.action=="" and not actor._attacking and not fx.charge and not fx.bolt and not fx.arrow:
		cleared[ev[3]]=last_frame.tick
	if ev[1]==actor_id and ev[0]=="resolve" and ev[3].left(-3) in ["pboots_charge","mboots_run_away"] and last_frame.heroes[str(actor_id)].get("cast",{}).get("slot")==1:
		overlay_ok = actor._attacking and is_instance_valid(charge) and charge==fx.charge and is_instance_valid(projectile) and projectile==(fx.arrow if actor._is_bow else fx.bolt)
	for i in range(first,fx.get_child_count()):
		var node := fx.get_child(i)
		if node.get_script() == preload("res://scripts/accessory_effect.gd"):
			pulses.get_or_add(node.action,[]).append([last_frame.tick,node.tier,node.anchor.get_meta("gear_slot")])

func _observe(net: Node, ev: Array) -> void:
	if ev[1] != actor_id or ev[0] not in ["cast","resolve"]:
		super._event(net,ev)
		return
	var actor := _hero(net,actor_id)
	var fx := _fx(actor)
	var holder: Node = actor._shield_holder
	var before := fx.get_child_count() + (holder.get_child_count() if holder else 0)
	super._event(net,ev)
	var key: String = ev[3]
	var id := key.left(-3)
	if ev[0] == "cast":
		var shield: bool = id in actor.shield_motion.GUARDS or id == "aspis_shield_slam"
		pending[key] = {"start":last_frame.tick, "pose":actor.shield_motion.action if shield else actor._ap.current_animation,
				"active":actor.shield_motion.action == id if shield else actor._attacking}
		if id in actor.armor_motion.POSES:
			pending[key].pose = actor.armor_motion.action
			pending[key].active = actor.armor_motion.action == id
	elif pending.has(key):
		actions[key] = pending[key]
		pending.erase(key)
		actions[key].end = last_frame.tick
		actions[key].fx = fx.get_child_count() + (holder.get_child_count() if holder else 0) > before

func _physics_process(delta: float) -> void:
	super(delta)
	var actor := _hero(player.network,actor_id)
	if actor:
		var wind: Dictionary = last_frame.get("heroes",{}).get(str(actor_id),{}).get("cast",{})
		if wind and wind.slot in [0,1] and actor._attacking:
			var progress := clampf((player.network.clock-wind.start)/maxf(1,wind.end-wind.start),0,1)
			drift = maxf(drift,absf(actor.attack_progress()-progress*actor.impact_phase()))
		raised = raised or actor.shield_motion.raised > .5
		var arrow = _fx(actor).arrow
		if is_instance_valid(arrow) and arrow.released:
			arrows[arrow.action] = arrow.tier
		trail = trail or actor._trail._progress > .1
		motion = motion or actor.attack_progress() > .2
