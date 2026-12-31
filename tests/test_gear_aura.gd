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
	var last_rear := -0.105 # Arming sword pommel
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
			var ends: PackedVector3Array = peer._weapon.get_meta("aura_ends")
			var tip := ends[0].y
			_check(ends[1].y < last_rear, "Rear glow must grow past the pommel with each tier")
			_check(is_equal_approx(-ends[1].y - 0.105, (tip - 0.815) * 0.65), "Arming sword rear ratio")
			last_rear = ends[1].y
			_check(peer._trail._light_tip.is_equal_approx(ends[0]), "Swing trail must follow the front")
			if tier >= 4:
				var dust: CPUParticles3D = peer._weapon.get_node("Stardust")
				_check(dust.emission_points.has(ends[1]), "Missing rear sparks")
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
	var guard: MeshInstance3D = peer._shield.get_node("Relief")
	_check(guard.get_active_material(0).get_shader_parameter("vertex_tint"), "Lost shield colours in stealth")
	_check(player._shield.get_node("Relief").get_active_material(0) == guard.mesh.surface_get_material(0), "Stealth changed another shield")
	veil.free()
	_check(guard.get_active_material(0) == guard.mesh.surface_get_material(0), "Shield finish not restored")
	_check(ward.layers != 0, "Missing ward after stealth")
	_check(peer._weapon.get_node("Filaments").layers != 0, "Stealth did not restore blade")
	peer.apply_inventory({"main_hand":["arming_sword",1]})
	_check(peer._pivot.find_children("*","CPUParticles3D",true,false).is_empty(), "Orphan sparks")
	_check(peer._pivot.find_children("*","MultiMeshInstance3D",true,false).is_empty(), "Orphan glows")
	for slot in ["chest","legs","boots"]:
		var body: ShaderMaterial = peer._sk.get_node("Body").material_override
		_check(body.get_shader_parameter(slot + "_tier") == 0.0, "Stale suit lights")
	var designs := {}
	for kind in ["round_shield","tower_shield","aspis","kite_shield"]:
		for rank in range(1,7):
			var gear := {"main_hand":["arming_sword",2],"off_hand":[kind,rank]}
			peer.apply_inventory(gear)
			portrait.dress(gear)
			var plate: Mesh = peer._shield.get_node("Relief").mesh
			_check(plate == player._shield.get_node("Relief").mesh, "Repeated shield geometry")
			_check(plate.get_surface_count()==1 and not designs.has(plate), "Missing distinct tier "+kind+str(rank))
			designs[plate] = true
			_check(not peer._weapon.has_node("Stardust"), "Shield tier leaked into sword")
			var aura = peer._shield.get_node_or_null("Ward")
			if rank == 1:
				_check(aura == null,"Common shield ward")
			elif kind in ["round_shield", "aspis"]:
				_check(aura.mesh is QuadMesh and aura.mesh.material.shader == preload("res://shaders/shield_ward.gdshader"), kind)
				_check(aura.mesh.size.x * 0.794 > (0.8 if kind == "round_shield" else 0.95), "Ward must surround the shield")
				_check(aura.mesh.material.get_shader_parameter("solar") == (kind == "aspis"), "Wrong rotating seal")
			else:
				_check(aura.multimesh.instance_count == 64, kind)
				# The headless renderer does not retain MultiMesh transforms.
				# Stardust uses the same perimeter as the ward.
				if rank < 4:
					continue
				var crown: Vector2 = peer._shield.get_meta("shield_outline")[0]
				var first: Vector3 = peer._shield.get_node("Stardust").emission_points[0]
				_check(is_equal_approx(first.y,crown.y+.016), "Ward used a different tier's crown")

	var span := 0.0
	for tier in range(1, 7):
		peer.apply_inventory({"main_hand":["scythe", tier]})
		await process_frame
		var weapon: Node3D = peer._weapon
		if tier == 1:
			physical_tip = peer._trail._local_tip
			_check(not weapon.has_node("Filaments"), "Unenchanted scythe has glow")
			continue
		_check(peer._trail._local_tip.is_equal_approx(physical_tip), "Scythe steel changed")
		var arc: PackedVector3Array = weapon.get_meta("aura_arc", PackedVector3Array())
		_check(not arc.is_empty(), "Missing scythe curve")
		if arc.is_empty():
			continue
		var light: MultiMeshInstance3D = weapon.get_node("Filaments")
		var vertices: PackedVector3Array = light.multimesh.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
		_check(arc[-1].y < arc[0].y and -arc[-1].z > span, "Scythe must curl back and grow")
		span = -arc[-1].z
		for point in arc:
			_check(light.custom_aabb.has_point(point), "Hook outside culling bounds")
			var nearest := INF
			for vertex in vertices:
				nearest = minf(nearest, vertex.distance_to(point))
			_check(nearest < 0.04, "Blade light leaves the scythe arc")
			if tier >= 4:
				_check(weapon.get_node("Stardust").emission_points.has(point), "Missing hook sparks")
		peer._trail.set_active(true)
		peer._trail.sample_swing(0.5, 0.016)
		_check(not peer._trail._points.is_empty() and peer._trail._points[-1].tip.is_equal_approx(
				weapon.transform * arc[-1]), "Scythe trail must lead with the curved tip")
		peer._trail.set_active(false)

	for bow: String in ["great_bow", "recurve_bow"]:
		var recurve := bow == "recurve_bow"
		var nock := Vector3(0, 0.725, -0.085) if recurve else Vector3(0, 0.85, -0.055)
		var shoulder := Vector3(0, 0.39, 0.085) if recurve else Vector3(0, 0.36, 0.04)
		var previous := nock.y
		for tier in range(1, 7):
			peer.apply_inventory({"main_hand":[bow, tier]})
			await process_frame
			var weapon: Node3D = peer._weapon
			if tier == 1:
				_check(not weapon.has_node("Filaments"), bow + " unenchanted glow")
				continue
			var ends: PackedVector3Array = weapon.get_meta("aura_ends")
			var arc: PackedVector3Array = weapon.get_meta("aura_arc", PackedVector3Array())
			var light: MultiMeshInstance3D = weapon.get_node("Filaments")
			var vertices: PackedVector3Array = light.multimesh.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
			_check(ends[0].y > previous, bow + " glow must grow with tier")
			previous = ends[0].y
			_check((ends[0].z > nock.z) == recurve, bow + " tips curve the wrong way")
			_check(not arc.is_empty() and arc[0] == ends[1] and arc[-1] == ends[0], bow + " limb tips")
			for point in arc:
				_check(light.custom_aabb.has_point(point), bow + " limb outside culling bounds")
				if tier >= 4:
					_check(weapon.get_node("Stardust").emission_points.has(point), bow + " missing sparks")
			for marker in [shoulder, nock, ends[0]]:
				for side in [-1, 1]:
					var expected := Vector3(0, marker.y * side, marker.z)
					var nearest := INF
					for vertex in vertices:
						nearest = minf(nearest, vertex.distance_to(expected))
					_check(nearest < 0.035, "%s T%d glow misses %s" % [bow, tier, expected])

	var cam := portrait.preview.get_camera_3d()
	var bounds := Rect2(Vector2.ZERO, portrait.preview.size)
	for item in player.LOADOUTS:
		if item.id == "unarmed":
			continue
		var key: String = item.weapon.trim_prefix("weapon_")
		portrait.dress({"main_hand":[key,6], "off_hand":["aspis_shield",6]})
		await process_frame
		var ends: PackedVector3Array = player._weapon.get_meta("aura_ends")
		var filaments: MultiMeshInstance3D = player._weapon.get_node("Filaments")
		var material: ShaderMaterial = filaments.multimesh.mesh.surface_get_material(0)
		_check(ends.size() == 2, key + " needs two glow ends")
		_check(filaments.custom_aabb.has_point(ends[1]), key + " rear glow outside culling bounds")
		if player._is_bow:
			_check(is_equal_approx(ends[1].y, -ends[0].y), key + " asymmetric bow")
		else:
			_check(is_equal_approx(ends[1].y, material.get_shader_parameter("rear_tip")), key + " rear tip")
			var rear: float = material.get_shader_parameter("rear_extension")
			var front: float = material.get_shader_parameter("extension")
			_check(rear >= front * 0.5 and rear < front, key + " invalid rear length")
		var outline := ends.duplicate()
		if key == "scythe" or player._is_bow:
			outline.append_array(player._weapon.get_meta("aura_arc"))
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
			for endpoint in outline:
				var pos := cam.unproject_position(player._weapon.to_global(endpoint))
				_check(bounds.has_point(pos), "%s clips at %s" % [key, pos])
	# Drag the winged bow setup through a full turn in both directions.
	portrait.dress({"main_hand":["recurve_bow",6], "back":["relic_black_dragon",6]})
	await process_frame
	var start := player.transform
	var framing := cam.get_camera_projection()
	var camera_pose := cam.get_camera_transform()
	for direction in [-1, 1]:
		for i in 12:
			var drag := InputEventMouseMotion.new()
			drag.button_mask = MOUSE_BUTTON_MASK_LEFT
			drag.relative.x = direction * TAU / 12.0 / .015
			portrait.gui_input.emit(drag)
			await process_frame
			var turn := Basis(Vector3.UP, direction * TAU * (i+1) / 12.0)
			_check(player.basis.is_equal_approx(turn * start.basis), "Portrait rotation")
			_check(player.position.is_equal_approx(start.origin), "Portrait pivot drift")
			_check(cam.get_camera_projection() == framing, "Portrait zoom changed during drag")
			_check(cam.get_camera_transform().is_equal_approx(camera_pose), "Portrait camera moved")
	print("Gear aura: 6 tiers, 4 shields, %d loadouts x 12 angles, %d failures" % [player.LOADOUTS.size(), failures])
	quit(int(failures > 0))
