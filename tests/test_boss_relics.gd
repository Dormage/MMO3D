extends SceneTree
## godot --headless --path . --fixed-fps 60 --script tests/test_boss_relics.gd -- --temporary-bag
const Catalog := preload("res://scripts/item_catalog.gd")
const Relic := preload("res://scripts/boss_relic.gd")
var failures := 0

func _initialize() -> void:
	_run.call_deferred()

func _check(ok: bool, reason: String) -> void:
	if not ok:
		push_error(reason)
		failures += 1

func _run() -> void:
	var catalog := Catalog.new()
	var local := preload("res://scripts/local_inventory.gd").new(catalog,"")
	var portrait := preload("res://scripts/hero_portrait.gd").new()
	root.add_child(portrait)
	portrait.build()
	var peer = load("res://player.tscn").instantiate()
	peer.preview_only = true
	root.add_child(peer)
	var base := catalog.look(local.state.slots)
	var attrs := Catalog.stats(base,catalog.rows)
	for boss in local.BOSSES:
		var key := "relic_"+str(boss)
		var trophy := local._mint(local.state,key,6)
		_check(catalog.target(trophy,{})=="back",key+" slot")
		_check(catalog.icon(trophy).get_width()==512,key+" icon")
		var src := local._free(local.state.slots)
		local.state.slots[src] = trophy
		var cmd := {"rev":local.state.rev,"action":"drop","src":src,"uid":trophy.uid}
		_check(local.request(cmd)!="",key+" binding")
		cmd.action = "equip"
		_check(local.request(cmd)=="",key+" equip")
		var worn := catalog.look(local.state.slots)
		_check(worn.back == [key,6],key+" snapshot")
		_check(attrs==Catalog.stats(worn,catalog.rows),key+" changed stats")
		portrait.dress(worn)
		peer.apply_inventory(worn)
		await process_frame
		var instance: MeshInstance3D = peer._sk.find_child("BossRelic",true,false)
		var copy: MeshInstance3D = portrait.mannequin._sk.find_child("BossRelic",true,false)
		_check(instance.mesh == copy.mesh and instance.mesh.get_surface_count()==2,key+" mesh")
		_check(instance.get_surface_override_material(0)!=copy.get_surface_override_material(0),key+" shared stealth shader")
		_check(peer._levitating()==(boss=="black_dragon"),key+" flight")
		peer.apply_server_position(Vector3(.05,0,0),1./60.,true)
		_check(peer._current_clip==("Idle" if boss=="black_dragon" else "Walk"),key+" stride")
		peer.global_position = Vector3.ZERO
		if boss == "black_dragon":
			for frame in 75:
				peer.apply_server_position(Vector3(0,0,.05*frame),1./60.,true)
				await process_frame
			_check(peer.global_position.is_equal_approx(Vector3(0,0,3.7)),"Flight changed the authoritative path")
			var joint := instance.get_parent() as BoneAttachment3D
			_check(joint.global_position.y>1.8,"Missing hover")
			var seal := peer._sk.find_child("FlightSeal",true,false) as MeshInstance3D
			await physics_frame
			await process_frame
			_check(seal.visible and seal.global_position.distance_to(peer.global_position)<.08,"Flight seal left the floor")
			peer.set_meta("veiled",true)
			await physics_frame
			await process_frame
			_check(not seal.visible,"Stealth exposed the flight seal")
			peer.remove_meta("veiled")
			peer.hide()
			await physics_frame
			await process_frame
			_check(not seal.visible,"Hidden player exposed a seal")
			peer.show()
			await physics_frame
			await process_frame
			_check(seal.visible,"Flight seal did not return")
			peer.play_attack("",0.,true)
			await process_frame
			_check(peer._attacking,"Hover blocked attack")
			peer.stop_skill()
			peer.apply_inventory({"main_hand":["arming_sword",1],"back":["cape",4]})
			_check(not is_instance_valid(seal),"Seal survived removal")
			_check(not peer._levitating(),"Hover persisted after changing cape")
			_check(not peer._sk.find_child("BossRelic",true,false),"Wing mesh survived removal")
	peer.apply_inventory(base)
	portrait.dress(base)
	peer.free()
	portrait.free()
	print("Boss relics: ",local.BOSSES.size()," checked, ",failures," failures")
	quit(1 if failures else 0)
