extends SceneTree
## Bare hands: take the weapon off, punch, carry a shield and arm again.
## godot --headless --fixed-fps 60 --path . --script tests/test_unarmed.gd -- --region=island --temporary-bag
const Look := {"main_hand":["mace",2]}
var failures := 0

func _initialize() -> void:
	call_deferred("run")

func check(ok: bool, label: String) -> void:
	if not ok:
		failures += 1
		push_error(label)

func fist(hero: CharacterBody3D, side: String) -> float:
	var sk: Skeleton3D = hero._sk
	var hand := (sk.global_transform*sk.get_bone_global_pose(sk.find_bone(side+"Hand"))).origin
	return (hand-hero.global_position).dot(hero._pivot.global_basis.z.normalized())

## The farthest each hand gets in front of the body during one swing.
func punch(hero: CharacterBody3D) -> Dictionary:
	var reach := {"Left":-9.,"Right":-9.}
	var sample := func():
		for side in reach:
			reach[side] = maxf(reach[side],fist(hero,side))
	hero._sk.skeleton_updated.connect(sample)
	hero.play_attack()
	check(hero.get_anim_name()=="Punch","Bare hands punch")
	for i in 90:
		await process_frame
		if not hero._attacking: break
	hero._sk.skeleton_updated.disconnect(sample)
	check(not hero._attacking,"The punch ends")
	check(not hero._grip_pose.right,"The fist opens again")
	return reach

func run() -> void:
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 300:
		await physics_frame
		if game.equipment_panel: break
	var hero: CharacterBody3D = game.player
	var bag = root.get_node("RegionState").inventory
	check(hero.weapon_key()=="arming_sword","The sample bag holds a sword")
	bag.unequip(bag.item_intent("main_hand"))
	check(not bag.snapshot.slots.has("main_hand"),"The weapon comes off")
	check(hero.weapon_key().is_empty() and hero._weapon==null,"Nothing is held")
	check(not hero._holder.visible,"No weapon shows")
	check(not hero._grip_pose.right,"The hand is open")
	if game.equipment_panel: # Only with a display.
		game.equipment_panel._toggle()
		await process_frame
		await process_frame
		check(game.equipment_panel.panel.visible,"The bag opens with bare hands")
		game.equipment_panel._toggle()
	for i in 30: await process_frame
	var first := await punch(hero)
	var second := await punch(hero)
	check(absf(first.Left-first.Right)>.15 and (first.Left>first.Right)!=(second.Left>second.Right),"Fists take turns: %s %s"%[first,second])
	check(maxf(first.Left,first.Right)>.5,"The punch reaches out")
	var shield := ""
	for id in bag.snapshot.slots:
		if bag.snapshot.slots[id].key=="round_shield": shield = id
	bag.equip(bag.item_intent(shield))
	check(hero._shield!=null and hero._weapon==null,"A shield needs no weapon")
	for i in 2:
		var arm := await punch(hero)
		check(arm.Right>arm.Left,"The free hand strikes")
	hero.apply_inventory(Look)
	check(is_instance_valid(hero._weapon) and hero._holder.visible and hero._grip_pose.right,"Armed again")
	hero.play_attack()
	check(hero.get_anim_name()=="1H_Slash","The mace swings")
	hero.apply_inventory({})
	check(hero._weapon==null and not hero._attacking,"Disarmed during a swing")
	print("UNARMED_%s"%("OK" if failures==0 else "FAILED %d"%failures))
	quit(mini(failures,1))
