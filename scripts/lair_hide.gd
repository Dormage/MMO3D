extends RefCounted

# body glow, reflected edge, phase family, base / armour / sail / horn strengths
const COLORS := {
	"Void":[Vector3(.34,.17,.72),Vector3(.64,.74,1),0,[.28,.51,.82,1.14]],
	"Fire":[Vector3(1,.125,.014),Vector3(1,.62,.09),1,[.56,1.05,1.7,2.1]],
	"Frost":[Vector3(.04,.81,1),Vector3(.58,1,1),2,[.57,1.1,1.55,2.05]],
	"Thunder":[Vector3(1,.63,.025),Vector3(1,1,.54),3,[.5,1.02,1.52,2.0]]
}

# Runtime GLTFDocument textures bypass the editor's mip generation.
# Prepare once per shared mesh to suppress specular crawl on small scales.
static func prepare(root: Node3D) -> void:
	for mesh: MeshInstance3D in root.find_children("*","MeshInstance3D",true,false):
		if mesh.mesh.has_meta("lair_filtered"):
			continue
		for i in mesh.mesh.get_surface_count():
			var base := mesh.mesh.surface_get_material(i) as StandardMaterial3D
			if not base:
				continue
			for key in ["albedo_texture","normal_texture","roughness_texture"]:
				var texture := base.get(key) as ImageTexture
				if texture:
					var pixels := texture.get_image()
					if pixels and not pixels.has_mipmaps() and pixels.generate_mipmaps()==OK:
						texture.set_image(pixels)
		mesh.mesh.set_meta("lair_filtered",true)

static func dress(root: Node3D, element: String) -> void:
	prepare(root)
	var palette: Array = COLORS[element]
	var result: Array[ShaderMaterial] = []
	for mesh: MeshInstance3D in root.find_children("*","MeshInstance3D",true,false):
		if element != "Void":
			mesh.layers = 2
		for i in mesh.mesh.get_surface_count():
			var base := mesh.mesh.surface_get_material(i) as StandardMaterial3D
			if not base:
				continue
			var part := ["Scales","Plates","Membrane","Horn"].find(base.resource_name.get_slice("_",base.resource_name.count("_")))
			if part < 0:
				continue
			var mat := ShaderMaterial.new()
			mat.shader = preload("res://shaders/lair_scales.gdshader")
			mat.set_shader_parameter("hide_map",base.albedo_texture)
			mat.set_shader_parameter("relief",base.normal_texture)
			mat.set_shader_parameter("polish",base.roughness_texture)
			mat.set_shader_parameter("ember",palette[0])
			mat.set_shader_parameter("crest",palette[1])
			mat.set_shader_parameter("element",palette[2])
			mat.set_shader_parameter("plate",palette[3][part])
			mat.set_shader_parameter("section",part)
			mesh.set_surface_override_material(i,mat)
			result.append(mat)
	root.set_meta("lair_hide",result)
