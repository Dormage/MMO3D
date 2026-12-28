extends "res://tests/veilbloom_stage.gd"
## Maw of Dust on sand. Same keys and options as the Veilbloom stage.
##
##   godot --path . res://tests/maw_of_dust_stage.tscn

func _init() -> void:
	species = "maw_of_dust"
	roster = "res://data/desert_monsters.json"
	windup = 75.
	distance = "2.4"
	ground = Color("7d5128")
	daylight = .6
