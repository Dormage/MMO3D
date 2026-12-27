extends SceneTree
## godot --headless --path . --script tests/test_gear_aura.gd -- --temporary-bag
var failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(ok: bool, label: String) -> void:
	if not ok:
		push_error(label)
		failures += 1


func _run() -> void:
	var portrait := preload("res://scripts/hero_portrait.gd").new()
	root.add_child(portrait)
	portrait.build()
	var player := portrait.mannequin
	var peer = load("res://player.tscn").instantiate()
	peer.preview_only = true
	peer.set_meta("peer_id", 2)
	root.add_child(peer)
	var physical_tip: Vector3 = peer._trail._local_tip
	var last := 0.0
	for tier in range(1, 7):
		var worn := {"main_hand":["arming_sword", tier], "off_hand":["round_shield", tier],
				"chest":["plate_chest", tier], "helmet":["plate_helmet", tier],
				"legs":["plate_legs", tier], "boots":["plate_boots", tier], "back":["cape", tier]}
		portrait.dress(worn)
		peer.apply_inventory(worn)
		await process_frame
		for actor in [player, peer]:
			_check(actor._trail._local_tip.is_equal_approx(physical_tip), "Changed measured sword tip")
			_check(actor._trail._tier == tier, "Stale trail tier")
			_check(actor._shield.has_node("Ward") == (tier > 1), "Shield lights")
			_check(actor._weapon.has_node("Filaments") == (tier > 1), "Blade light")
			_check(actor._weapon.has_node("Stardust") == (tier >= 4), "Spark threshold")
			if tier >= 4:
				_check(not actor._weapon.get_node("Stardust").local_coords, "Sparks follow weapon")
			if tier > 1:
				var count: int = actor._weapon.get_node("Filaments").multimesh.instance_count
				_check(count == [0,1,1,2,3,3][tier-1], "Strand count")
		if tier > 1:
			var tip: float = peer._weapon.get_meta("aura_ends")[0].y
			_check(tip > last, "Blade extension must increase")
			last = tip
			if tier >= 4:
				_check(is_equal_approx(tip, 0.815 + [0.50, 1.12, 1.72][tier-4]), "Light blade length")
				_check(peer._weapon.get_node("Filaments").custom_aabb.has_point(Vector3.UP * tip), "Tip outside culling bounds")
	_check(last > 2.3, "Tier 6 glow shorter than the equipped hero")
	var ward = peer._shield.get_node("Ward")

	var veil := preload("res://scripts/stealth_view.gd").new()
	peer.add_child(veil)
	veil.apply(peer._pivot)
	for fx in peer._pivot.find_children("*","GeometryInstance3D",true,false):
		if fx is CPUParticles3D or fx is MultiMeshInstance3D:
			_check(fx.layers == 0, "Stealth leaked gear effects")
	_check(ward.layers == 0, "Stealth leaked shield ward")
	veil.free()
	_check(ward.layers != 0, "Missing ward after stealth")
	_check(peer._weapon.get_node("Filaments").layers != 0, "Stealth did not restore blade")
	peer.apply_inventory({"main_hand":["arming_sword",1]})
	_check(peer._pivot.find_children("*","CPUParticles3D",true,false).is_empty(), "Orphan sparks")
	_check(peer._pivot.find_children("*","MultiMeshInstance3D",true,false).is_empty(), "Orphan glows")
	for slot in ["chest","legs","boots"]:
		var body: ShaderMaterial = peer._sk.get_node("Body").material_override
		_check(body.get_shader_parameter(slot + "_tier") == 0.0, "Stale suit lights")
	for kind in ["round","tower","aspis","kite"]:
		peer.apply_inventory({"main_hand":["arming_sword",2],"off_hand":[kind+"_shield",6]})
		var aura = peer._shield.get_node("Ward")
		if kind in ["round", "aspis"]:
			_check(aura.mesh is QuadMesh and aura.mesh.material.shader == preload("res://shaders/shield_ward.gdshader"), kind)
			_check(aura.mesh.size.x * 0.794 > (0.8 if kind == "round" else 0.95), "Ward must surround the shield")
		else:
			_check(aura.multimesh.instance_count == 64, kind)
		_check(not peer._weapon.has_node("Stardust"), "Shield tier leaked into sword")

	var cam := portrait.preview.get_camera_3d()
	var bounds := Rect2(Vector2.ZERO, portrait.preview.size)
	for item in player.LOADOUTS:
		var key: String = item.weapon.trim_prefix("weapon_")
		portrait.dress({"main_hand":[key,6], "off_hand":["aspis_shield",6]})
		await process_frame
		for i in 12:
			var spin := InputEventMouseMotion.new()
			spin.button_mask = MOUSE_BUTTON_MASK_LEFT
			spin.relative.x = TAU / 12.0 / 0.015
			portrait._spin(spin)
			await process_frame
			var disc := player._shield.get_node("Ward") as MeshInstance3D
			var radius: float = disc.mesh.size.x * 0.45
			for j in 16:
				var point := Vector3.RIGHT.rotated(Vector3.BACK, TAU*j/16.0) * radius
				var screen := cam.unproject_position(disc.to_global(point))
				_check(bounds.has_point(screen), "%s shield clips at %s" % [key, screen])
			for endpoint: Vector3 in player._weapon.get_meta("aura_ends"):
				var pos := cam.unproject_position(player._weapon.to_global(endpoint))
				_check(bounds.has_point(pos), "%s clips at %s" % [key, pos])
	print("Gear aura: 6 tiers, 4 shields, %d loadouts x 12 angles, %d failures" % [player.LOADOUTS.size(), failures])
	quit(int(failures > 0))
