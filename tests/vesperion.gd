extends "res://tests/boss_gallery.gd"
## 4 conducts the standard Requiem. 7 plays the shorter low-health version.

func _init() -> void:
	region = "graveyard"
	subject = "vesperion"
	distance = 19.

func _play(index:int) -> void:
	if index in [3,6]:
		boss.health = boss.base_health/2 if index==6 else boss.base_health
		boss.impact_delay = 1.65 if index==6 else 2.15
		super(3)
	else:
		super(index)

func _toggle_special() -> void:
	boss.health = boss.base_health/2 if boss.health*2>boss.base_health else boss.base_health
	boss._play_idle()
