extends RefCounted
## Independent materials per boss so a cancelled spell leaves no residual light.
const FINISH := {
	"azure_dragon":[["Sapphire","Glacier"],"66cfff",Vector3(.32,.23,-.27)],
	"rimefang":[["Lagoon","Moonstone"],"9bfff2",Vector3(0.,-.48,.16)],
	"eclipse_seraph":[["Twilight","Pearl"]],
	"ossivar":[["Weathered ivory","Spirit","Witchlight","Venom"]],
	"veyl":[["Inlay","Glaze","Soul"]],
	"kharoz":[["Inlay","Basalt","Occultation"]],
	"vorrakh":[["Volcanic breccia","Fossil enamel","Hammered orichalcum","Solar plasma","Dyed linen"]],
	"vesperion":[["Vestments","Filigree","Porcelain","Rose glass","Wick"]],
}
var eyes: Array[ShaderMaterial] = []
var accents: Array[ShaderMaterial] = []

func _init(species:String,model:Node) -> void:
	var finish: Array = FINISH[species]
	for part:MeshInstance3D in model.find_children("*","MeshInstance3D",true,false):
		for i in part.mesh.get_surface_count():
			var base := part.get_active_material(i) as StandardMaterial3D
			if species=="rimefang" and base and base.albedo_texture:
				# A cold rim separates his dark legs from the unlit graveyard.
				var scales := base.duplicate() as StandardMaterial3D
				scales.rim_enabled = true
				scales.rim = .56
				scales.rim_tint = .3
				scales.emission_enabled = true
				scales.emission = Color("45588f")
				scales.emission_energy_multiplier = .34
				part.set_surface_override_material(i,scales)
				continue
			if not base or base.albedo_texture or base.resource_name.get_slice(".",0) not in finish[0]:
				continue
			var mat := ShaderMaterial.new()
			if species in ["kharoz","veyl","vorrakh","vesperion"]:
				match species:
					"kharoz": mat.shader = preload("res://shaders/kharoz_regalia.gdshader")
					"veyl": mat.shader = preload("res://shaders/veyl_regalia.gdshader")
					"vesperion": mat.shader = preload("res://shaders/vesperion_choir.gdshader")
					"vorrakh": mat.shader = preload("res://shaders/vorrakh_mantle.gdshader")
				mat.set_shader_parameter("layer",finish[0].find(base.resource_name.get_slice(".",0)))
				part.set_surface_override_material(i,mat)
				accents.append(mat)
				continue
			if species=="ossivar":
				mat.shader = preload("res://shaders/ossivar_soul.gdshader")
				var kind: int = finish[0].find(base.resource_name.get_slice(".",0))
				mat.set_shader_parameter("kind",kind)
				if kind==2:
					eyes.append(mat)
				part.set_surface_override_material(i,mat)
				accents.append(mat)
				continue
			if species=="eclipse_seraph":
				mat.shader = preload("res://shaders/seraph_wings.gdshader")
				mat.set_shader_parameter("day",base.resource_name.get_slice(".",0)=="Pearl")
				part.set_surface_override_material(i,mat)
				accents.append(mat)
				continue
			if species=="rimefang":
				mat.shader = preload("res://shaders/rimefang_ice.gdshader")
				mat.set_shader_parameter("wing",base.resource_name.get_slice(".",0)=="Lagoon")
				part.set_surface_override_material(i,mat)
				accents.append(mat)
				continue
			mat.shader = preload("res://shaders/boss_inlay.gdshader")
			mat.set_shader_parameter("tint",base.albedo_color)
			mat.set_shader_parameter("radiance",base.emission.srgb_to_linear()*base.emission_energy_multiplier)
			mat.set_shader_parameter("metal",base.metallic)
			mat.set_shader_parameter("light",Color(finish[1]))
			mat.set_shader_parameter("direction",finish[2])
			part.set_surface_override_material(i,mat)
			accents.append(mat)

	if not eyes.is_empty():
		_eye_light(model.find_children("*","Skeleton3D",true,false)[0])

func _eye_light(rig: Skeleton3D) -> void:
	var mask := rig.find_bone("Mask")
	var mount := BoneAttachment3D.new()
	rig.add_child(mount)
	mount.bone_idx = mask
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/ossivar_eyes.gdshader")
	accents.append(mat)
	eyes.append(mat)
	var plane := QuadMesh.new()
	plane.material = mat
	for side in [-1,1]:
		var halo := MeshInstance3D.new()
		halo.mesh = plane
		halo.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		halo.position = rig.get_bone_global_rest(mask).affine_inverse()*Vector3(.317*side,5.27,1.19)
		mount.add_child(halo)

func sample(wind:float,recovery:float,big:bool) -> void:
	var power := smoothstep(.08,.98,wind)*(1.-smoothstep(.0,.68,recovery))
	for mat in accents:
		mat.set_shader_parameter("pulse",Vector2(wind+recovery,power*(1. if big else .54)))
