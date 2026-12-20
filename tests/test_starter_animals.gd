extends SceneTree
## Replay the replicated windup, contact, recovery and interruption paths.
func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var stream = load("res://scripts/monster_stream.gd").new()
	var target := Node3D.new()
	root.add_child(target)
	var entries := {}
	for key in preload("res://scripts/monster_strike.gd").WILDLIFE:
		entries[entries.size()+1] = {"species":key,"point":Vector3.ZERO,"target":0}
	stream.frames.append({"tick":10,"entries":entries})
	stream.render(root,15,.01)
	assert(stream.actors.size()==entries.size())
	for actor in stream.actors.values():
		var fx = actor.strike
		var clips: String = actor.anim_check()
		assert(not clips.contains("BROKEN") and not clips.contains("MISSING"))
		var rest: Transform3D = actor._model.transform
		var delay := roundi(actor.impact_delay*100)
		target.position = Vector3.BACK*actor.attack_reach
		fx.begin(10,10+delay,target)
		fx.sample(10+delay*.7)
		assert(fx.visible and not fx.landed and not actor._model.transform.is_equal_approx(rest))
		fx.stop_cast()
		assert(not fx.visible and actor._model.transform.is_equal_approx(rest))
		fx.begin(100,100+delay,target)
		fx.release(100+delay,target)
		fx.sample(100+delay)
		assert(fx.landed and fx.used > 0 and fx.used <= fx.pieces.instance_count)
		print(actor.species," contact ",delay," ticks, ",fx.used," pieces, ",clips)
		fx.sample(200+delay)
		assert(not fx.visible and actor._model.transform.is_equal_approx(rest))
		actor.free()
	target.free()
	print("STARTER_ANIMALS_OK")
	quit()
