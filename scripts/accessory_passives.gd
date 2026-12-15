extends RefCounted
## Local preview of content/accessories.yml and passive entries in skills.yml.
## TODO(server): consume confirmed procs, duration, damage and cleanse results.
const Effect := preload("res://scripts/accessory_effect.gd")
const TRIGGER := {
	"ashen_oath_ring":"hit", "hollow_moon_ring":"hit", "embercoil_ring":"hit",
	"deepdelver_ring":"hit", "brookglass_ring":"cast", "gilded_moth_ring":"cast",
	"ironroot_ring":"defend", "thornsignet_ring":"defend",
	"starling_ring":"run", "mossbound_ring":"rest"
}
var battle: Node3D
var neck := []
var remaining := 0.0
var speed_bonus := 0.0
var run_bonus := 0.0
var stride := 0.0
var joints := {}

static func description(id: String, tier: int) -> String:
	var pct := str(10+5*tier)+"%"
	match id:
		"sunward_amulet": return "Cast heals "+pct+" of skill power"
		"veilstitch_amulet": return "Cast grants +"+pct+" combat speed for 2s"
		"stormglass_amulet": return "Basic attacks deal +"+pct+" raw damage"
		"verdant_amulet": return "Cast grants +"+pct+" move speed for 2s"
		"nullstone_amulet": return "Cast clears one non-CC debuff"
	return ""

func refresh(skills: RefCounted) -> void:
	battle = skills.battle
	var player: CharacterBody3D = skills.player
	var next: Array = player.equipment.get("neck",[])
	if neck != next:
		_clear()
		neck = next.duplicate()
	joints.clear()
	for joint in player._sk.get_children():
		var slot: String = joint.get_meta("gear_slot","")
		if slot in ["neck","ring","ring2","gloves"]:
			if not joints.has(slot):
				joints[slot] = []
			joints[slot].append(joint)

func _clear() -> void:
	remaining = 0.0
	speed_bonus = 0.0
	run_bonus = 0.0

func tick(delta: float) -> void:
	if battle.health <= 0:
		_clear()
		return
	if remaining > 0.0:
		remaining -= delta
		if remaining <= 0.00001:
			_clear()
	stride -= delta
	if stride <= 0 and battle.player.velocity.length() > 0.6:
		rings("run")
		stride = 0.72

func _show(slot: String, enemy: Node3D = null) -> void:
	var pair: Array = battle.player.equipment.get(slot,[])
	if pair.is_empty():
		return
	for joint in joints.get(slot,[]):
		if not is_instance_valid(joint):
			continue
		var effect := Effect.new()
		battle.skills.fx.add_child(effect)
		effect.pulse(battle.skills.fx,pair[0],pair[1],joint,enemy)

func rings(event: String) -> void:
	for slot in ["ring","ring2"]:
		var pair: Array = battle.player.equipment.get(slot,[])
		if not pair.is_empty() and TRIGGER.get(pair[0]) == event:
			_show(slot)

func attack(enemy: Node3D) -> float:
	rings("hit")
	_show("gloves")
	if neck.is_empty() or neck[0] != "stormglass_amulet":
		return 0.0
	_show("neck",enemy)
	return (10+5*neck[1])*0.01

func cast() -> void:
	rings("cast")
	if neck.is_empty():
		return
	var amount: float = (10+5*neck[1])*0.01
	var skills: RefCounted = battle.skills
	match neck[0]:
		"sunward_amulet":
			skills._heal(roundi(skills.stats.skill_power*amount))
		"veilstitch_amulet":
			speed_bonus = amount
			remaining = 2.0
		"verdant_amulet":
			run_bonus = amount
			remaining = 2.0
		"nullstone_amulet":
			# debuffs belongs to the enemy. Player effects live in buffs.
			for key in skills.buffs:
				var state: Dictionary = skills.buffs[key]
				if (key == "lunge_recovery" or state.get("debuff",false)) and not state.get("cc",false):
					skills.buffs.erase(key)
					break
		_:
			return
	_show("neck")
