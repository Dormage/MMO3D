extends "res://tests/veilbloom_stage.gd"
## Bilewraith on bog ground. Same keys and options as the Veilbloom stage.
##
##   godot --path . res://tests/bilewraith_stage.tscn

func _init() -> void:
	species = "bilewraith"
	roster = "res://data/wetlands_monsters.json"
	windup = 110.
	distance = "4.5"
	ground = Color("3a4030")
	daylight = .55
