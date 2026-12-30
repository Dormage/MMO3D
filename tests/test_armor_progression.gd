extends SceneTree
## godot --headless --path . --script tests/test_armor_progression.gd -- --temporary-bag --offline
const Armor := preload("res://scripts/armor_workshop.gd")
const FINISH := preload("res://shaders/armor_finish.gdshader")
const SLOTS := ["helmet","chest","legs","boots"]
var failures := 0

func _initialize() -> void:
	_run.call_deferred()

func _check(ok: bool, label: String) -> void:
	if not ok:
		push_error(label)
		failures += 1

func _pieces(sk: Skeleton3D) -> Dictionary:
	var parts := {}
	for joint in sk.get_children():
		var slot: String = joint.get_meta("gear_slot","")
		if not slot in SLOTS:
			continue
		var bone: String = joint.bone_name if joint is BoneAttachment3D else joint.name
		var tag := slot + "/" + bone
		_check(not parts.has(tag),"Duplicate " + tag)
		parts[tag] = joint
	return parts

func _check_light(parts: Dictionary, family: String, tier: int, label: String) -> void:
	var marks := {}
	for key: String in parts:
		var joint: Node3D = parts[key]
		var part: MeshInstance3D = joint if joint is MeshInstance3D else joint.get_child(0)
		var source := part.mesh
		var head := key=="helmet/Head"
		if head:
			if tier>=2:
				_check(part.material_overlay.shader==preload("res://shaders/armor_crown.gdshader"),label+" crown")
				_check(part.material_overlay.get_shader_parameter("family")==Armor.FAMILY[family],label+" crown motif")
			if tier<3:
				continue
			source = joint.get_node("Crest").mesh
		else:
			_check(not part.material_overlay,label+" full-piece overlay on "+key)
		var mat: ShaderMaterial = source.surface_get_material(0)
		_check(mat.get_shader_parameter("family")==Armor.FAMILY[family],label+" family "+key)
		_check(mat.get_shader_parameter("tier")==tier,label+" rank "+key)
		if tier==6:
			_check(mat.get_shader_parameter("accent")==Armor.STONE[family],label+" accent "+key)
		var data := source.surface_get_arrays(0)
		var uv: PackedVector2Array = data[Mesh.ARRAY_TEX_UV]
		var count := 0
		for i in uv.size():
			if uv[i].y>.5:
				count += 1
				if tier>=5:
					_check(data[Mesh.ARRAY_TEX_UV2][i].is_finite(),label+" phase "+key)
		# On the T3 hoods the separate crest consists solely of piping.
		if not (head and tier==3 and family in ["cloth","leather"]):
			_check(count<uv.size(),label+" fully luminous "+key)
		if count:
			marks[key.get_slice("/",0)] = true
		var points: PackedVector3Array = source.get_meta("light_points",PackedVector3Array())
		var glints := tier>=4 and (head or part.name==&"Shoulder")
		_check(part.has_node("Aureole")==glints and glints==(not points.is_empty()),label+" anchors "+key)
		_check(part.has_node("Stardust")== (glints and tier>=5),label+" sparks "+key)
		if glints:
			var cloud: MultiMesh = part.get_node("Aureole").multimesh
			_check(cloud.instance_count==points.size(),label+" glint count")
			# The headless dummy renderer returns identity for every instance.
			if DisplayServer.get_name()!="headless":
				for i in points.size():
					_check(cloud.get_instance_transform(i).origin.is_equal_approx(points[i]),label+" glint location")
			if tier>=5:
				var dust: CPUParticles3D = part.get_node("Stardust")
				_check(dust.local_coords and dust.emission_points==points,label+" detached sparks")
	if tier<3:
		_check(marks.is_empty(),label+" early inlays")
	else:
		for slot in SLOTS:
			# The T3 metal helms light only the imported clasp.
			if slot!="helmet" or tier>=4 or family in ["cloth","leather"]:
				_check(marks.has(slot),label+" missing illuminated details "+slot)

func _run() -> void:
	var rows: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/equipment.json"))
	var actors := []
	for i in 2:
		var actor = load("res://player.tscn").instantiate()
		actor.preview_only = true
		if i:
			actor.set_meta("peer_id", 2)
		root.add_child(actor)
		actors.append(actor)
	var player = actors[0]
	var peer = actors[1]
	var seen := {}
	var index := 0
	for family in Armor.DYES:
		for tier in range(1,7):
			var worn := {}
			for item in rows:
				if item.begins_with(family+"_") and rows[item].slot in SLOTS:
					worn[rows[item].slot] = [item,tier]
			var label := "%s T%d" % [family,tier]
			_check(worn.size()==4,label+" incomplete set")
			player.apply_inventory(worn)
			peer.set_look(index%3 + 16*(index%4))
			peer.apply_inventory(worn)
			index += 1
			await process_frame
			var parts := _pieces(player._sk)
			var other := _pieces(peer._sk)
			_check_light(parts,family,tier,label)
			_check(other.size()==parts.size(),label+" peer attachment count")
			var body: ShaderMaterial = player._sk.get_node("Body").material_override
			_check(body!=peer._sk.get_node("Body").material_override,label+" shared dye")
			for slot in ["chest","legs","boots"]:
				_check(body.get_shader_parameter(slot+"_tier")==tier,label+" "+slot)
				_check(body.get_shader_parameter(slot+"_edge")==Armor.trim(family,tier),label+" trim")
			_check(parts.has("helmet/Head"),label+" head")
			_check(parts.has("chest/LeftArm")==(tier>1 or family in ["mail","plate"]),label+" shoulder")
			_check(parts.has("legs/LeftSkirt")==(tier>=3 or family=="plate"),label+" skirt")
			for key in parts:
				var joint: Node3D = parts[key]
				if joint is MeshInstance3D:
					_check(joint.get_node(joint.skeleton)==player._sk,label+" unbound skirt")
					_check(joint.skin.get_bind_name(0)=="Hips" and joint.skin.get_bind_name(1)==String(joint.name).replace("Skirt","UpLeg"),label+" bind")
				else:
					_check(joint.bone_idx>=0,label+" missing bone")
				var piece: MeshInstance3D = joint if joint is MeshInstance3D else joint.get_child(0)
				if tier==1:
					_check(piece.material_overlay==null,label+" common glow")
				if key=="helmet/Head":
					_check(joint.has_node("Crest")==(tier>=3),label+" head decoration")
					if tier==1:
						for j in piece.mesh.get_surface_count():
							_check(not piece.mesh.surface_get_material(j).emission_enabled,label+" glowing stone")
					continue
				var match_piece: MeshInstance3D = other[key] if joint is MeshInstance3D else other[key].get_child(0)
				_check(piece.mesh==match_piece.mesh,label+" mesh not reused")
				_check(piece.mesh.get_surface_count()==1 and piece.get_active_material(0).shader==FINISH,label+" finish")
				if not seen.has(piece.mesh):
					seen[piece.mesh] = label
					for v: Vector3 in piece.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]:
						_check(v.is_finite(),label+" invalid vertex")
				_check(seen[piece.mesh]==label,label+" stale tier")
	var skirt: MeshInstance3D = peer._sk.get_node("LeftSkirt")
	var normal := skirt.get_active_material(0)
	var veil := preload("res://scripts/stealth_view.gd").new()
	peer.add_child(veil)
	var head: MeshInstance3D = _pieces(peer._sk)["helmet/Head"].get_child(0)
	var crown := head.material_overlay
	veil.apply(peer._pivot)
	_check(not head.material_overlay and head.get_node("Aureole").layers==0 and head.get_node("Stardust").layers==0,"Visible stealth light")
	_check(skirt.get_active_material(0).get_shader_parameter("vertex_tint"),"Lost stealth colours")
	_check(player._sk.get_node("LeftSkirt").get_active_material(0)==normal,"Stealth leaked")
	veil.free()
	_check(head.material_overlay==crown and head.get_node("Aureole").layers!=0 and head.get_node("Stardust").layers!=0,"Missing restored lights")
	_check(skirt.get_active_material(0)==normal,"Finish not restored")
	peer.apply_inventory({"legs":["plate_leggings",6],"chest":["cloth_robe",3],"boots":["mail_boots",1]})
	_check(peer._sk.get_node("LeftSkirt")==skirt,"Other slots replaced the skirt")
	var mixed := _pieces(peer._sk)
	_check(not mixed.has("helmet/Head") and not mixed.has("boots/LeftLeg"),"Stale helmet or boots")
	_check(mixed["chest/LeftArm"].get_child(0).mesh==Armor.cache["Shoulder_cloth_3"],"Mixed chest")
	# Local single-item swaps and whole loadout updates must agree. Changing
	# headgear must leave the other attachments intact, even across a refit.
	player.equip_item("helmet","cloth_hood",3)
	var before := _pieces(player._sk)
	var belt: MeshInstance3D = before["legs/Hips"].get_node("Belt")
	var plate: MeshInstance3D = before["chest/Spine2"].get_node("Gorget")
	var panel: MeshInstance3D = before["legs/LeftSkirt"]
	var hood: MeshInstance3D = before["helmet/Head"].get_child(0)
	_check(hood.material_overlay.get_shader_parameter("tier")==3,"Hood inherited plate tier")
	_check(before["helmet/Head"].get_node("Crest").mesh==Armor.cache["Crest_cloth_3"],"Wrong crest")
	for build in [3,1,2,0]:
		player.set_look(build<<4)
		_check(not player._sk.get_node("Hair").visible,"Hair visible after refit")
		_check(belt.scale.is_equal_approx(plate.scale),"Waist does not match chest")
		_check(is_equal_approx(panel.skin.get_bind_pose(0).basis.z.z,belt.scale.z),"Skirt does not match belt")
		_check((belt.scale.z>1.)==(build>=2),"Incorrect width after refit")
	player.equip_item("helmet","",1)
	var after := _pieces(player._sk)
	_check(player._sk.get_node("Hair").visible and not after.has("helmet/Head"),"Hair not restored")
	for tag in after:
		_check(before[tag]==after[tag],"Helmet swap replaced "+tag)
	peer.apply_inventory({})
	_check(_pieces(peer._sk).is_empty(),"Stale attachments")
	for actor in actors:
		actor.free()
	print("ARMOR sets=",index," failures=",failures)
	quit(int(failures>0))
