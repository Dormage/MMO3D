extends RefCounted
## Secondary motion layered on the original boss performance. One cached take per
## rig, with independent materials so a cancelled spell leaves no residual light.
const FINISH := {
	"azure_dragon":[["Sapphire","Glacier"],"66cfff",Vector3(.32,.23,-.27)],
	"rimefang":[["Lagoon","Moonstone"],"9bfff2",Vector3(0.,-.48,.16)],
	"eclipse_seraph":[["Dawn","Moonlight"],"ffd289",Vector3(.19,.62,0.)],
	"ossivar":[["Electrum","Blackened bronze"],"3fffb6",Vector3(.15,-.38,.05)],
	"veyl":[["Inlay","Glaze"],"21ffc6",Vector3(.44,-.16,.19)],
	"kharoz":[["Inlay","Faience"],"ffaf33",Vector3(.16,.27,.11)],
	"vorrakh":[["Embers","Hammered orichalcum"],"ff6006",Vector3(.12,.48,.21)],
	"vesperion":[["Gilt","Verdigris"],"6affed",Vector3(.25,-.56,.0)],
}
static var takes := {}
var accents: Array[ShaderMaterial] = []

func _init(species:String,model:Node,player:AnimationPlayer,clips:Dictionary,contact:float) -> void:
	var role := "attack" if species=="vesperion" else "nova"
	# Both dragons have dedicated secondary motion baked into their GLBs.
	if species not in ["azure_dragon","rimefang"] and not takes.has(species):
		var library := AnimationLibrary.new()
		var clip := preload("res://scripts/creature_motion.gd").layered_clip(
			species,model,player,clips[role],_joints(species),role,contact,_offset)
		library.add_animation(role,clip)
		takes[species] = library
	if takes.has(species):
		player.add_animation_library("Boss",takes[species])
		clips[role] = "Boss/"+role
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
			if species=="rimefang":
				mat.shader = preload("res://shaders/rimefang_ice.gdshader")
				mat.set_shader_parameter("wing",base.resource_name.get_slice(".",0)=="Lagoon")
				part.set_surface_override_material(i,mat)
				accents.append(mat)
				continue
			mat.shader = preload("res://shaders/boss_inlay.gdshader")
			mat.set_shader_parameter("tint",base.albedo_color)
			mat.set_shader_parameter("paint",species=="vorrakh")
			mat.set_shader_parameter("radiance",base.emission.srgb_to_linear()*base.emission_energy_multiplier)
			mat.set_shader_parameter("metal",base.metallic)
			mat.set_shader_parameter("light",Color(finish[1]))
			mat.set_shader_parameter("direction",finish[2])
			part.set_surface_override_material(i,mat)
			accents.append(mat)

func sample(wind:float,recovery:float,big:bool) -> void:
	var power := smoothstep(.08,.98,wind)*(1.-smoothstep(.0,.68,recovery))
	for mat in accents:
		mat.set_shader_parameter("pulse",Vector2(wind+recovery,power*(1. if big else .54)))

# Each entry is [draw back, contact, delay] in local degrees and normalized time.
# The large casts hold their poses at different points in the imported take.
static func _offset(joint:Array,_role:String,phase:float,contact:float) -> Vector3:
	var t := phase/contact
	var lag:float = joint[2]
	var lift := smoothstep(lag,.40+lag,t)*(1.-smoothstep(.79+lag*.45,1.02,t))
	var r := maxf(0.,(phase-contact)/(1.-contact))
	var drive := smoothstep(.74+lag*.5,1.+lag*.34,t)*(1.-smoothstep(.07+lag,.84,r))
	var settle := sin(r*TAU)*(1.-r)*smoothstep(0.,.2,r)
	return (joint[0]*(lift+.15*settle)+joint[1]*drive)*PI/180.

static func _joints(species:String) -> Dictionary:
	var x := Vector3.RIGHT
	var y := Vector3.UP
	var z := Vector3.BACK
	var m := {}
	match species:
		"eclipse_seraph":
			m.Orrery = [z*42.,-z*17.,0.]
			m.Train = [x*13.,-x*9.,.17]
			m.Head = [-x*12.,x*7.,.08]
			for sign: int in [-1,1]:
				var fan := z*sign*22.-y*sign*14.
				m["Day" if sign>0 else "Night"] = [fan,-fan*.68,.03 if sign>0 else .14]
				m["Palm.L" if sign>0 else "Palm.R"] = [-x*27.,x*11.,.11]
		"ossivar":
			m.Mask = [-x*18.+z*8.,x*13.,.04]
			m.Jaw = [x*11.,x*20.,.13]
			for sign: int in [-1,1]:
				m["Arm"+str(sign)] = [z*sign*24.,-z*sign*7.,.02]
				m["Hand"+str(sign)] = [-x*23.+y*sign*18.,x*12.,.14]
		"kharoz":
			m.Dial = [z*51.,-z*10.,.03]
			m.Head = [-x*10.,x*9.,.06]
			for sign: int in [-1,1]:
				m["Wing"+str(sign)] = [z*sign*15.,-z*sign*9.,.1]
				m["Palm"+str(sign)] = [y*sign*22.,x*13.,.09]
		"veyl":
			# Weigh the two pans against each other, then snap level.
			m.Head = [z*11.,-z*5.,.04]
			for sign: int in [-1,1]:
				m["Arm"+str(sign)] = [z*14.,-z*5.,0.]
				m["Scale"+str(sign)] = [-z*14.,z*8.,.09]
				m["Claw"+str(sign)] = [y*sign*16.,-y*sign*12.,.14]
		"vorrakh":
			for i in 6:
				m["Coil"+str(i)] = [z*2.7*sin(i*1.12),x*1.25,i*.024]
			m.Mandible = [x*11.,-x*6.,.08]
			for side in [".L",".R"]:
				var whip := z*(17. if side==".L" else -17.)
				m["Pennant"+side] = [whip,-whip*.8,.18]
		"vesperion":
			m.Wheel0 = [z*34.,-z*22.,0.]
			m.Wheel1 = [-z*34.,z*22.,.09]
			for sign: int in [-1,1]:
				for i in 3:
					var fan := z*sign*(19.-i*9.)-y*sign*13.
					m["Arm"+str(sign)+"_"+str(i)] = [fan,-fan*.58,i*.105]
	return m
