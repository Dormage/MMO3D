extends "res://tests/veilbloom_stage.gd"
## Cloudhart on meadow ground. Same keys and options as the Veilbloom stage.
##
##   godot --path . res://tests/cloudhart_stage.tscn

func _init() -> void:
	species = "cloudhart"
	roster = "res://data/island_monsters.json"
	windup = 75.
	distance = "2.4"
	ground = Color("2f5a46")
	daylight = .55
