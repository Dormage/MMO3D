extends SceneTree
## godot --headless --path . --script tests/test_armor_combinations.gd -- --temporary-bag --offline
## Add --exhaustive to test the full product instead of every pair of slots.
const SLOTS := ["helmet", "chest", "legs", "boots"]
var actor
var checked := 0

func _initialize() -> void:
	_run.call_deferred()

# Compare the actual rendered parts to each item worn by itself. Ignore node
# creation order and instance IDs, since each helmet gets its own materials.
func _appearance() -> Dictionary:
	var sk: Skeleton3D = actor._sk
	var outfit: ShaderMaterial = sk.get_node("Body").material_override
	var result := {"helmet": {"hair": sk.get_node("Hair").visible}}
	for slot in ["chest", "legs", "boots"]:
		var dye = outfit.get_shader_parameter("torso" if slot == "chest" else slot)
		result[slot] = {"dye": dye}
		if dye.a > 0.5:
			for suffix in ["_tier", "_metal", "_edge"]:
				result[slot][suffix] = outfit.get_shader_parameter(slot + suffix)
	for joint in sk.get_children():
		var slot: String = joint.get_meta("gear_slot", "")
		if not slot in SLOTS:
			continue
		var bone: String = joint.bone_name if joint is BoneAttachment3D else joint.name
		if result[slot].has(bone):
			result[slot]["duplicate"] = bone
		var part: MeshInstance3D = joint if joint is MeshInstance3D else joint.get_child(0)
		var values := [part.visible, part.has_node("Aureole"), part.has_node("Stardust")]
		if part.material_overlay:
			values.append(part.material_overlay.get_shader_parameter("tier"))
			values.append(part.material_overlay.get_shader_parameter("tint"))
			values.append(part.material_overlay.get_shader_parameter("family"))
			values.append(part.material_overlay.get_shader_parameter("accent"))
		if slot == "helmet":
			values.append(part.mesh.get_aabb())
			for i in part.mesh.get_surface_count():
				values.append(part.get_active_material(i).albedo_color)
			if joint.has_node("Crest"):
				values.append(joint.get_node("Crest").mesh)
		else:
			values.append(part.mesh)
		result[slot][bone] = values
	return result

func _run() -> void:
	actor = load("res://player.tscn").instantiate()
	actor.preview_only = true
	actor.set_meta("peer_id", 2)
	root.add_child(actor)
	var catalog: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/equipment.json"))
	var options := {}
	var reference := {}
	for slot in SLOTS:
		options[slot] = []
		reference[slot] = []
		for key in catalog:
			if catalog[key].slot != slot:
				continue
			for tier in catalog[key].tiers:
				var entry := [key, int(tier)]
				options[slot].append(entry)
				actor.apply_inventory({slot: entry})
				reference[slot].append(_appearance()[slot])
		actor.apply_inventory({})
		options[slot].append([])
		reference[slot].append(_appearance()[slot])
		if options[slot].size() != 25:
			push_error("Update armor coverage for " + slot)
			quit(1)
			return

	var n: int = options.helmet.size()
	var exhaustive := "--exhaustive" in OS.get_cmdline_user_args()
	for h in n:
		for c in n:
			# With odd n, the four columns h, c, h+c, h+2c cover every
			# ordered pair once. The longer run independently varies all four.
			for k in (n*n if exhaustive else 1):
				var choices := [h, c, floori(float(k)/n) if exhaustive else (h+c)%n,
						k%n if exhaustive else (h+2*c)%n]
				var worn := {}
				for i in SLOTS.size():
					var slot: String = SLOTS[i]
					var item: Array = options[slot][choices[i]]
					if not item.is_empty():
						worn[slot] = item
				actor.apply_inventory(worn)
				var actual := _appearance()
				for i in SLOTS.size():
					var slot: String = SLOTS[i]
					if actual[slot] != reference[slot][choices[i]]:
						push_error("Mismatched %s in %s" % [slot, worn])
						quit(1)
						return
				checked += 1
			if exhaustive:
				await process_frame
		await process_frame
	print("ARMOR combinations=", checked, " failures=0")
	actor.free()
	quit()
