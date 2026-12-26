extends SceneTree
## Target outlines must survive a target that is freed without warning.
## --headless --fixed-fps 60 --script tests/test_target_outline.gd
var failures := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	if not ok:
		push_error(message)
		failures += 1

func shells(actor: Node) -> int:
	var count := 0
	for child in actor.get_children():
		if child.has_meta("target_outline") and not child.is_queued_for_deletion(): count += 1
	return count

func run() -> void:
	var stage = load("res://tests/combat_feel.tscn").instantiate()
	root.add_child(stage)
	for i in 20: await process_frame
	var combat = stage.combat
	var hud = combat.hud
	stage.clear()
	for i in 4: await process_frame
	var ids := [stage.spawn("road_breaker",Vector3(0,0,-1)),stage.spawn("road_breaker",Vector3(2,0,-1)),stage.spawn("road_breaker",Vector3(-2,0,-1))]
	var actors: Array = ids.map(func(id): return stage.net.monsters.actors[id])
	stage.heroes[1].target = ids[0]
	for i in 30: await physics_frame
	check(shells(actors[0])>0,"Target has no outline")
	# Freed outright: its outline shells go with it.
	stage.net.monsters.actors.erase(ids[0])
	stage.monsters.erase(ids[0])
	actors[0].free()
	for i in 30: await physics_frame
	check(hud.outlines.is_empty(),"Outline of a freed target was kept")
	stage.heroes[1].target = ids[1]
	for i in 30: await physics_frame
	check(shells(actors[1])>0,"Outlines stopped after a target was freed")
	stage.heroes[1].target = ids[2]
	for i in 30: await physics_frame
	check(shells(actors[1])==0,"Previous target kept its outline")
	check(shells(actors[2])>0,"New target has no outline")
	check(hud.outlines.size()==1,"More than one outlined target")
	# Everyone fights back, yet only the target wears the marker.
	hud.foes = ids.slice(1)
	stage.foes = ids.slice(1)
	for i in 30: await physics_frame
	var glow: Color = hud.Tuning.target_glow
	var marked: Array = hud.rings.keys().filter(func(actor): return hud.rings[actor].material_override.get_shader_parameter("marked"))
	check(hud.rings.size()==2,"A fighting monster lost its ring")
	check(marked==[actors[2]],"The marker is not on the target alone")
	check(hud.outlines[actors[2]].material.get_shader_parameter("tint")==glow,"Target outline has the wrong colour")
	check(hud.rings[actors[1]].material_override.get_shader_parameter("tint")!=glow,"A bystander wears the target colour")
	check(hud.mark_pop()==0.,"The marker never settles")
	stage.heroes[1].target = ids[1]
	var popped := 0.
	for i in 20:
		await physics_frame
		popped = maxf(popped,hud.mark_pop())
	check(popped>.5,"Changing target does not flash the marker")
	check(hud.marks(actors[1]) and not hud.marks(null) and not hud.marks(stage.player),"Wrong actors are marked")
	print("TARGET_OUTLINE_","PASS" if failures==0 else "FAIL")
	quit(mini(failures,1))
