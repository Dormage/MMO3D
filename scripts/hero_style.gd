extends RefCounted
## The wire format uses four bits per field, in this order. Never reorder a
## published choice. Zero represents the original town adventurer.
const FRAME := 0
const BUILD := 1
const FACE := 2
const HAIR := 3
const EXTRA := 4
const DYE := 5
const SKIN := 6
const EYES := 7
const OPTIONS := [
	["Male", "Female", "Them"],
	["Classic", "Lean", "Broad", "Stout"],
	["Resolute", "Sunny", "Freckled", "War paint", "Wood elf"],
	["Windswept", "Willow bob", "High ponytail", "Twin buns", "Storm crest", "Twin braids"],
	["None", "Brass glasses", "Eyepatch", "Moustache", "Forked beard"],
	["Chestnut", "Raven", "Honey", "Copper", "Moon silver", "Mulberry", "Sea glass", "Rose"],
	["Peach", "Porcelain", "Golden", "Umber", "Ebony"],
	["Moss", "Azure", "Amber", "Amethyst", "Hazel"],
]
const COLORS := [
	["884a32","272039","efb555","bd4826","dddfea","653f91","25968e","df6685"],
	["e5a181","ffe0c4","bf7748","85442f","532e28"],
	["548555","4189d1","db8e26","9950c5","864727"]
]
const LIBRARY := "res://assets/models/player/hero_styles.glb"
static var pieces := {}
static var coats := {}

static func value(code: int, field: int) -> int:
	return (code >> (4*field)) & 15

static func change(code: int, field: int, index: int) -> int:
	var shift := 4*field
	return (code & ~(15 << shift)) | (index << shift)

static func valid(code: int) -> bool:
	for field in OPTIONS.size():
		if value(code,field) >= OPTIONS[field].size():
			return false
	return code >= 0 and code <= 0x7fffffff

static func swatch(field: int, index: int) -> Color:
	return Color(COLORS[field-DYE][index])

static func _load_pieces() -> void:
	if pieces.has("Hair1"):
		return
	var loader := preload("res://scripts/glb_util.gd")
	var model := loader.instantiate(LIBRARY) if ResourceLoader.exists(LIBRARY) else loader.instantiate_raw(LIBRARY)
	if not model:
		return
	for piece: MeshInstance3D in model.find_children("*","MeshInstance3D",true,false):
		pieces[String(piece.name)] = piece.mesh
	model.free()

static func _surface(source: Mesh, index: int, bind := false) -> ArrayMesh:
	var a := source.surface_get_arrays(index)
	if bind:
		var uv := PackedVector2Array()
		for p: Vector3 in a[Mesh.ARRAY_VERTEX]:
			uv.append(Vector2(p.x,p.y))
		a[Mesh.ARRAY_TEX_UV2] = uv
	var result := ArrayMesh.new()
	result.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,a)
	return result

static func _part(body: MeshInstance3D, key: String) -> MeshInstance3D:
	var sk := body.get_parent()
	var node := sk.get_node_or_null(key) as MeshInstance3D
	if node == null:
		node = MeshInstance3D.new()
		node.name = key
		node.skin = body.skin
		node.skeleton = body.skeleton
		sk.add_child(node)
	return node

static func _paint(node: MeshInstance3D, shader: Shader) -> ShaderMaterial:
	if not node.material_override is ShaderMaterial:
		var mat := ShaderMaterial.new()
		mat.shader = shader
		node.material_override = mat
	return node.material_override as ShaderMaterial

static func _texture(original: Mesh, index: int) -> Texture2D:
	var mat := original.surface_get_material(index) as StandardMaterial3D
	return mat.albedo_texture

# Share meshes. All pigment and equipment parameters belong to the actor.
static func apply(body: MeshInstance3D, code: int) -> void:
	if not valid(code):
		code = 0
	if not body.has_meta("original"):
		body.set_meta("original",body.mesh)
	var source: Mesh = body.get_meta("original")
	if code & 0xfffff:
		_load_pieces()
		if not pieces.has("Hair1"):
			code = 0
	if not pieces.has("Face0_0"):
		pieces["Face0_0"] = _surface(source,1)
		pieces["Hair0"] = _surface(source,2)
	var frame := value(code,FRAME)
	var coat := "Coat%d_%d" % [frame,value(code,BUILD)]
	if not coats.has(coat):
		coats[coat] = _surface(source if coat=="Coat0_0" else pieces[coat],0,true)
	body.mesh = coats[coat]
	preload("res://scripts/armor_workshop.gd").refit(body.get_parent(),value(code,BUILD))
	if not body.material_override:
		var outfit := ShaderMaterial.new()
		outfit.shader = preload("res://shaders/outfit.gdshader")
		for region in ["torso","legs","boots"]:
			outfit.set_shader_parameter(region, Color.TRANSPARENT)
		outfit.set_shader_parameter("costume", _texture(source,0))
		body.material_override = outfit
	# Keep the original painted textures for every unchanged feature. Choosing
	# glasses or a different build must never change hair or eye colour.
	var face := _part(body,"Face")
	var expression := value(code,FACE)
	face.mesh = pieces["Face%d_%d" % [frame,expression]]
	if expression == 0 and value(code,SKIN) == 0:
		face.material_override = source.surface_get_material(1)
	else:
		var paint := _paint(face,preload("res://shaders/hero_skin.gdshader"))
		paint.set_shader_parameter("atlas",_texture(source,1))
		paint.set_shader_parameter("face",expression)
		paint.set_shader_parameter("tone",swatch(SKIN,value(code,SKIN)))
	var eyes := body.get_parent().get_node("Eyes") as MeshInstance3D
	if value(code,EYES) == 0:
		eyes.material_override = null
	else:
		var iris := _paint(eyes,preload("res://shaders/hero_eyes.gdshader"))
		iris.set_shader_parameter("atlas",_texture(eyes.mesh,0))
		iris.set_shader_parameter("tint",swatch(EYES,value(code,EYES)))
	for field in [HAIR,EXTRA]:
		var part := "Hair" if field==HAIR else "Extra"
		var index := value(code,field)
		if field == EXTRA and index == 0:
			var old := body.get_parent().get_node_or_null(part) as MeshInstance3D
			if old:
				old.mesh = null
			continue
		var piece := _part(body,part)
		piece.mesh = pieces[part+str(index)]
		if field == HAIR and index == 0 and value(code,DYE) == 0:
			piece.material_override = source.surface_get_material(2)
			continue
		var mat := _paint(piece,preload("res://shaders/hero_locks.gdshader"))
		mat.set_shader_parameter("dye",swatch(DYE,value(code,DYE)))
		mat.set_shader_parameter("painted",field==HAIR and index==0)
		mat.set_shader_parameter("original",_texture(source,2))
	cover(body,body.get_meta("helmet",false))

static func cover(body: MeshInstance3D, helmet: bool) -> void:
	body.get_parent().get_node("Hair").visible = not helmet
