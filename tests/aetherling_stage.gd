extends "res://tests/veilbloom_stage.gd"
## Aetherling on meadow ground. Same keys and options as the Veilbloom stage,
## plus K for the charged aura (--skill=gbow_confident_shot_t2).
##
##   godot --path . res://tests/aetherling_stage.tscn

func _init() -> void:
	species = "aetherling"
	roster = "res://data/island_monsters.json"
	windup = 130.
	distance = "5"
	ground = Color("2f5a46")
	daylight = .55
	second_skill = "gbow_confident_shot_t2"
