extends RefCounted
## Actor factory for quest scenes. Models face +Z and stand on local y=0.
const CUTAWAY_GROUP := &"cutaway_npcs"
const ROSTER := "res://data/townsfolk.json"

const FIELD_MODELS := {
	"blaz":"famnit/blaz",
	"woodcutter_skinny":"sawmill/woodcutter_skinny", "woodcutter_fat":"sawmill/woodcutter_fat",
	"grip":"climber/climber_grip", "jernej":"beekeeper/beekeeper_jernej",
	"thommy":"thommy/thommy", "stefan":"explorer_camp/stefan_hartley"
}

# Standalone art uses raw GLBs, whose embedded PNGs have no mip chain.
# Filter before upload so distant fabric, shingles and wood avoid aliasing.
static func _filtered(tex: Texture2D, normal: bool, cache: Dictionary) -> Texture2D:
	if not tex is ImageTexture:
		return tex
	if cache.has(tex):
		return cache[tex]
	var image := tex.get_image()
	if image == null or image.has_mipmaps():
		return tex
	if image.is_compressed() and image.decompress() != OK:
		return tex
	if image.get_width()>512 or image.get_height()>512:
		image.shrink_x2()
	image.generate_mipmaps(normal)
	cache[tex] = ImageTexture.create_from_image(image)
	return cache[tex]

static func field_materials(model: Node3D) -> void:
	if DisplayServer.get_name()=="headless":
		return
	var cache := {}
	var paint := ShaderMaterial.new()
	paint.shader = preload("res://shaders/quest_cast.gdshader")
	for part in model.find_children("*","MeshInstance3D",true,false):
		for index in part.mesh.get_surface_count():
			if part.mesh.surface_get_format(index) & Mesh.ARRAY_FORMAT_COLOR:
				part.set_surface_override_material(index,paint)
			else:
				# Raw GLBs retain their painted fabrics, normal maps and metal.
				# Give the bright outdoor key light some headroom on pale canvas.
				var source := part.mesh.surface_get_material(index) as StandardMaterial3D
				if source:
					var cloth := source.duplicate() as StandardMaterial3D
					cloth.albedo_color *= Color(.64,.66,.69)
					cloth.albedo_texture = _filtered(source.albedo_texture,false,cache)
					if source.normal_enabled:
						cloth.normal_texture = _filtered(source.normal_texture,true,cache)
						cloth.normal_scale *= .68
					cloth.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
					part.set_surface_override_material(index,cloth)

static func create(key: String) -> Node3D:
	var path := "res://assets/models/townsfolk/"+key+".glb"
	var util := preload("res://scripts/glb_util.gd")
	if FIELD_MODELS.has(key):
		# Keep the embedded materials and the shared ground-level NPC pivot.
		var root := Node3D.new()
		var model := util.instantiate_raw("res://assets/models/"+FIELD_MODELS[key]+".glb") as Node3D
		root.add_child(model)
		field_materials(model)
		if key == "grip":
			model.rotation.y = PI
			model.position = Vector3(0,2.38,-.75)
		# A small soft contact shadow travels with relocated quest actors.
		var foot := MeshInstance3D.new()
		var disc := PlaneMesh.new()
		disc.size = Vector2(1.47,1.08)
		var umbra := ShaderMaterial.new()
		umbra.shader = preload("res://shaders/greenmarch_contact.gdshader")
		disc.material = umbra
		foot.mesh = disc
		foot.position.y = .036
		foot.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		root.add_child(foot)
		var anim := model.find_child("AnimationPlayer",true,false) as AnimationPlayer
		if anim and anim.has_animation("Idle"):
			anim.get_animation("Idle").loop_mode = Animation.LOOP_LINEAR
			anim.play("Idle")
		preload("res://scripts/quest_costumes.gd").new().attach(root,key)
		model.add_to_group(CUTAWAY_GROUP)
		return root
	var actor: Node3D = util.instantiate(path) if ResourceLoader.exists(path) else util.instantiate_raw(path)
	var paint := ShaderMaterial.new()
	paint.shader = preload("res://shaders/townsfolk.gdshader")
	if key == "elara":
		paint.shader = preload("res://shaders/quest_cast.gdshader")
	for part in actor.find_children("*","MeshInstance3D",true,false):
		part.material_override = paint
	var player: AnimationPlayer = actor.find_child("AnimationPlayer",true,false)
	player.get_animation("Idle").loop_mode = Animation.LOOP_LINEAR
	player.play("Idle")
	if key == "qadir":
		_bowl_smoke(actor.find_child("Doublet*",true,false))
	if key == "elara":
		preload("res://scripts/quest_costumes.gd").new().attach(actor,key)
	actor.add_to_group(CUTAWAY_GROUP)
	if key == "qadir":
		actor.set_meta("cutaway_radius",1.08)
	return actor

static func _bowl_smoke(base: Node3D) -> void:
	var smoke := MultiMeshInstance3D.new()
	smoke.name = "BowlSmoke"
	var mist := ShaderMaterial.new()
	mist.shader = preload("res://shaders/qadir_smoke.gdshader")
	mist.set_shader_parameter("vapor",preload("res://assets/worlds/island/vapor.png"))
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.use_custom_data = true
	batch.mesh = QuadMesh.new()
	batch.instance_count = 16
	for i in batch.instance_count:
		batch.set_instance_transform(i, Transform3D.IDENTITY)
		batch.set_instance_custom_data(i, Color(float(i)/batch.instance_count,0,0))
	smoke.multimesh = batch
	smoke.material_override = mist
	smoke.custom_aabb = AABB(Vector3(-.4,-.1,-.5),Vector3(1.3,1.6,1.0))
	smoke.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	smoke.visibility_range_end = 48
	smoke.position = Vector3(-.686,.834,.205)
	base.add_child(smoke)

static func gesture(actor: Node3D, clip: String) -> void:
	var player: AnimationPlayer = actor.find_child("AnimationPlayer",true,false)
	if not player:
		return
	if clip == "Talk" and not player.has_animation(clip):
		clip = "Inspect" if player.has_animation("Inspect") else "Ponder"
	if not player.has_animation(clip):
		return
	player.clear_queue()
	player.play(clip,.15)
	if clip != "Idle":
		player.queue("Idle")
