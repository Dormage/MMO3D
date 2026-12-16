extends SceneTree
## Cold-cache helper for the desktop launcher. Use the same region loader
## as gameplay, without a player, network connection or monster population.

func _initialize() -> void:
	bake.call_deferred()

func bake() -> void:
	var state := root.get_node("RegionState")
	var scene := load(state.current_scene()) as PackedScene
	if scene == null:
		quit(1)
		return
	var region := scene.instantiate()
	for child in region.get_children():
		child.free()
	# Only build the static scenery. Collision and actors belong to the game.
	root.add_child(region)
	quit(0 if region.travel_asset() != region.glb_path else 1)
