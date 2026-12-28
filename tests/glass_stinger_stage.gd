extends "res://tests/veilbloom_stage.gd"
## Glass Stinger on sand. Same keys and options as the Veilbloom stage, plus K for
## the energy bolt (--skill=gbow_confident_shot_t2).
##
##   godot --path . res://tests/glass_stinger_stage.tscn

func _init() -> void:
	species = "glass_stinger"
	roster = "res://data/desert_monsters.json"
	windup = 130.
	distance = "6"
	ground = Color("7d5128")
	daylight = .6
	second_skill = "gbow_confident_shot_t2"
