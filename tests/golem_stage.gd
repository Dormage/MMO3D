extends "res://tests/veilbloom_stage.gd"
## The three golems on meadow ground. Same keys and options as the Veilbloom
## stage, plus K for the two-handed smash (--skill=bonk_t5) and G for the next
## golem (--golem=1|2|3).
##
##   godot --path . res://tests/golem_stage.tscn

func _init() -> void:
	species = "golem"+option("golem","1")
	roster = "res://data/island_monsters.json"
	windup = 35.
	distance = "2.4"
	ground = Color("4d5a48")
	daylight = .65
	second_skill = "bonk_t5"

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_G:
		species = "golem%d" % (int(species.right(1))%3+1)
		actor.queue_free()
		spawn()
		start()
		return
	super(event)
