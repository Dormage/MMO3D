extends "res://tests/boss_gallery.gd"
var seal_left := 0.

func _init() -> void:
	region = "ruins2"
	subject = "veyl"
	nova_ticks = 200.
	distance = 18.

func _toggle_special() -> void:
	seal_left = 0. if boss.strike.sealed else 6.5
	boss.strike.sun_seal(seal_left>0.)
	boss.strike.contract_holder(target if seal_left>0. else null)

func _physics_process(delta:float) -> void:
	super(delta)
	if seal_left>0.:
		seal_left -= delta
		boss.strike.sun_seal(seal_left>0.,seal_left<=0.,seal_left/6.5)
		if seal_left<=0.:
			boss.strike.contract_holder(null)
