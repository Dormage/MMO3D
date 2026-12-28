extends "res://tests/veilbloom_stage.gd"
## Opal Cobra on sand. Same keys and options as the Veilbloom stage, plus K for
## the charged bite (--skill=flurry_t2).
##
##   godot --path . res://tests/opal_cobra_stage.tscn

func _init() -> void:
	species = "opal_cobra"
	roster = "res://data/desert_monsters.json"
	windup = 75.
	distance = "2.2"
	ground = Color("7d5128")
	daylight = .6
	second_skill = "flurry_t2"
