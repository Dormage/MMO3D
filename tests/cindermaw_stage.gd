extends "res://tests/veilbloom_stage.gd"
## Cindermaw on scorched ground. Same keys and options as the Veilbloom stage,
## plus K to switch between the double punch and the spin (--skill=bonk_t5).
##
##   godot --path . res://tests/cindermaw_stage.tscn

func _init() -> void:
	species = "cindermaw"
	roster = "res://data/sobioor_monsters.json"
	windup = 35.
	distance = "2.6"
	ground = Color("4a3a36")
	daylight = .7
	second_skill = "bonk_t5"
