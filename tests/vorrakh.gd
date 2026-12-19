extends "res://tests/boss_gallery.gd"
var seal_left := 0.

func _init() -> void:
	region = "sobioor"
	subject = "vorrakh"
	nova_ticks = 200.
	distance = 21.

func _toggle_special() -> void:
	seal_left = 0. if boss.strike.sealed else 6.5
	boss.strike.sun_seal(seal_left>0.)

func _physics_process(delta:float) -> void:
	super(delta)
	if seal_left>0.:
		seal_left -= delta
		boss.strike.sun_seal(seal_left>0.,seal_left<=0.,seal_left/6.5)
