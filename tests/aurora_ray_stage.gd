extends "res://tests/veilbloom_stage.gd"
## Aurora Ray on meadow ground. Same keys and options as the Veilbloom stage,
## plus K for the energy ball (--skill=gbow_confident_shot_t3).
##
##   godot --path . res://tests/aurora_ray_stage.tscn

func _init() -> void:
	species = "aurora_ray"
	roster = "res://data/island_monsters.json"
	windup = 130.
	distance = "5.5"
	ground = Color("2f5a46")
	daylight = .55
	second_skill = "gbow_confident_shot_t3"
