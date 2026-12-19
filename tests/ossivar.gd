extends "res://tests/boss_gallery.gd"

func _init() -> void:
	region = "wetlands"
	subject = "ossivar"
	nova_ticks = 230.

func _toggle_special() -> void:
	preload("res://scripts/bone_prison.gd").show_on(target,not target.has_node("BonePrison"))
