extends RefCounted
## Secondary motion baked once per species. Joint names follow the imported rigs.
## Windup hold, release exponent, emission style, selected material names.
const PROFILES := {
	"duck":[0.46,2.1,"",[]],
	"lamb":[0.65,2.6,"",[]],
	"deer":[0.68,2.8,"",[]],
	"peacock":[0.57,2.4,"",[]],
	"wolf":[0.62,2.8,"",[]],
	"piglet":[0.52,2.4,"",[]],
	"mole":[0.66,2.9,"",[]],
	"elephant_calf":[0.46,2.1,"",[]],
	"mama_elephant":[0.63,2.5,"",[]],
	"papa_elephant":[0.72,3.0,"",[]],
	"bee":[.61,2.7,"",[]],
	"bear":[.72,2.3,"",[]],
	"bear_cub":[.49,1.8,"",[]],
	"slagback":[.5,1.3,"ember",["Mantle"]],
	"pyre_herald":[.5,1.3,"ember",["Garnet","Sulphur"]],
	"cindermaw":[.5,1.3,"ember",["Mantle","Sulphur"]],
	"siltmaw":[.5,1.3,"ember",["Embers"]],
	"khepra":[.5,1.3,"gem",["Citrine"]],
	"golem1":[.5,1.3,"ember",["Soul"]],
	"golem2":[.5,1.3,"gem",["Amethyst","Orchid"]],
	"golem3":[.5,1.3,"gem",["Ice"]],
	"ice_queen":[.5,1.3,"gem",["Glacier","Heart of ice"]],
	"aetherling":[.5,1.3,"spirit",["Heart","Aether"]],
	"cloudhart":[.5,1.3,"spirit",["Soul"]],
	"spire_drake":[.5,1.3,"gem",["Soul"]],
	"aurora_ray":[.5,1.3,"spirit",["Soul"]],
	"tideclaw":[.5,1.3,"gem",["Soul"]],
	"vesper_owl":[.5,1.3,"spirit",["Soul"]],
	"crystal_crocodile":[.5,1.3,"gem",["Garnet","Vermilion"]],
	"crystal_serpent":[.5,1.3,"gem",["Orchid","Fuchsia"]],
	"vampire_countess":[.5,1.3,"gem",["Ruby","Garnet"]],
	"knellwing":[.5,1.3,"spirit",["Ghost wick"]],
	"sun_scarab":[.5,1.3,"gem",["Inlay"]],
	"glass_stinger":[.5,1.3,"gem",["Glaze"]],
	"opal_cobra":[.5,1.3,"gem",["Inlay","Soul"]],
	"maw_of_dust":[.52,1.3,"ember",["Soul"]],
	"sirocco":[.5,1.3,"spirit",["Soul"]],
	"dune_reaver":[.5,1.3,"gem",["Amethyst","Orchid"]],
	"cinder_eye":[.5,1.3,"ember",["Corona","Ember"]],
	"mire_harrower":[.5,1.3,"gem",["Scarlet"]],
	"bilewraith":[.5,1.3,"spirit",["Phosphor","Vitriol"]],
	"gloomfang":[.5,1.3,"spirit",["Blight","Gaze"]],
	"giltwatch":[.5,1.3,"gem",["Sun"]],
	"road_breaker":[.5,1.3,"",[]],
	"road_warden":[.5,1.3,"",[]],
	"road_hexer":[.5,1.3,"spirit",["Witchlight"]],
	"road_bowyer":[.5,1.3,"",[]],
	"road_knife":[.5,1.3,"",[]],
}

const Strike := preload("res://scripts/monster_strike.gd")
const Gait := preload("res://scripts/creature_gait.gd")
# Their attack clips already carry the whole body.
const AUTHORED := ["cindermaw","golem1","golem2","golem3","aurora_ray","glass_stinger","vampire_countess","opal_cobra","aetherling"]

static var libraries := {}
static var surfaces := {}

static func install(species:String,model:Node,player:AnimationPlayer,clips:Dictionary,contact:float) -> void:
	if not PROFILES.has(species):
		return
	if not libraries.has(species):
		var library := AnimationLibrary.new()
		var motions := _motions(species)
		for role in ["idle","walk","run","attack"]:
			var source: String = clips.walk if role=="run" and Gait.LEGS.has(species) and not Gait.LEGS[species].has("run") else clips[role]
			var clip := layered_clip(species,model,player,source,{} if role!="idle" and Strike.PACE.has(species) or species in AUTHORED and role=="attack" else motions,role,contact,_offset)
			if role in ["walk","run"] and Gait.LEGS.has(species):
				clip = Gait.bake(species,model,player,clip,role)
			library.add_animation(role,clip)
		libraries[species] = library
	player.add_animation_library("Motion",libraries[species])
	for role in ["idle","walk","run","attack"]:
		clips[role] = "Motion/"+role
	if species == "bear_cub":
		var rig := model.find_children("*","Skeleton3D",true,false)[0] as Skeleton3D
		for bone in ["Head","EarL","EarR"]:
			rig.set_bone_pose_scale(rig.find_bone(bone),Vector3.ONE*1.16)
	var profile:Array = PROFILES[species]
	for part:MeshInstance3D in model.find_children("*","MeshInstance3D",true,false):
		for i in part.mesh.get_surface_count():
			var base := part.get_active_material(i) as StandardMaterial3D
			if not base or base.resource_name.get_slice(".",0) not in profile[3] or base.albedo_texture:
				continue
			var key := species+"/"+base.resource_name
			if not surfaces.has(key):
				var mat := ShaderMaterial.new()
				mat.shader = preload("res://shaders/creature_lustre.gdshader")
				mat.set_shader_parameter("tint",base.albedo_color)
				mat.set_shader_parameter("radiance",base.emission.srgb_to_linear()*base.emission_energy_multiplier)
				mat.set_shader_parameter("metal",base.metallic)
				mat.set_shader_parameter("finish",["gem","ember","spirit"].find(profile[2]))
				surfaces[key] = mat
			part.set_surface_override_material(i,surfaces[key])

# Bake on a private copy so authored position tracks, events and timing survive.
static func layered_clip(species:String,model:Node,player:AnimationPlayer,original:String,
		motions:Dictionary,role:String,contact:float,offset:Callable) -> Animation:
	var source := player.get_animation(original)
	var rig:Skeleton3D = model.find_children("*","Skeleton3D",true,false)[0]
	var path := player.get_node(player.root_node).get_path_to(rig)
	var clip := source.duplicate() as Animation
	for bone in motions:
		var index := rig.find_bone(bone)
		if index < 0:
			push_warning(species+" missing "+bone)
			continue
		var track_path := NodePath(str(path)+":"+bone)
		var src := source.find_track(track_path,Animation.TYPE_ROTATION_3D)
		var track := clip.find_track(track_path,Animation.TYPE_ROTATION_3D)
		if track>=0: clip.remove_track(track)
		track = clip.add_track(Animation.TYPE_ROTATION_3D)
		clip.track_set_path(track,track_path)
		var rest := rig.get_bone_rest(index).basis.get_rotation_quaternion()
		var frames := ceili(clip.length*30.)
		for i in frames+1:
			var f := float(i)/frames
			var t := f*clip.length
			var q := source.rotation_track_interpolate(src,t) if src>=0 else rest
			var extra: Vector3 = offset.call(motions[bone],role,f,contact)
			clip.rotation_track_insert_key(track,t,(q*Quaternion.from_euler(extra)).normalized())
	return clip

# Each entry sets local swing in degrees, phase lag, cycles per stride and
# counter-motion during windup. Preserve the authored contact and end poses.
static func _offset(m:Array,role:String,f:float,contact:float) -> Vector3:
	var swing:Vector3 = m[0]
	var lag:float = m[1]
	if role=="attack":
		var u := minf(1.,f/contact)
		var recoil := clampf((f-contact)/(1.-contact),0.,1.)
		var brace := smoothstep(0,.55,u)*(1.-smoothstep(.65,1.,u))
		var swipe := Vector3.ZERO
		if m.size()>4:
			var reach := smoothstep(.5,1.,u)*(1.-smoothstep(.0,.8,recoil))
			swipe = m[4]*reach
		return (swipe+m[3]*brace+swing*(.46*sin(TAU*f-lag)*sin(PI*u)-.65*sin(PI*recoil)))*PI/180.
	var phase:float = TAU*f*(1 if role=="idle" else m[2])-lag
	var gain := .38 if role=="idle" else (1.15 if role=="run" else 1.)
	return swing*gain*(sin(phase)+.16*sin(phase*2.-.8))*PI/180.

static func _motions(key:String) -> Dictionary:
	var m := {}
	var x := Vector3.RIGHT
	var y := Vector3.UP
	var z := Vector3.BACK
	match key:
		"duck":
			m.Head = [z*6.,.2,2,x*18.,-x*12.]
			m.Jaw = [x*4.,.1,2,x*19.]
			m.Tail1 = [y*16.,.2,3,x*14.]
			m.WingL = [z*6.,.55,2,z*42.,-z*18.]
			m.WingR = [-z*6.,.55,2,-z*42.,z*18.]
		"lamb":
			m.Neck = [x*5.,.3,2,-x*14.,x*18.]
			m.Tail1 = [y*18.,0.,3,x*24.]
			for suffix in ["L","R"]:
				m["Ear"+suffix] = [x*13.,.6,2,x*28.,-x*16.]
				m["LegF"+suffix] = [x*2.,.1,1,x*19.,-x*24.]
		"deer":
			m.Head = [y*6.,.8,1,x*26.,-x*22.]
			m.Neck = [x*3.,.5,2,x*13.,-x*12.]
			m.LegFL = [x*2.,.4,1,-x*36.,x*10.]
			m.EarL = [y*11.,.7,2,z*26.]
			m.EarR = [-y*10.,1.4,2,-z*26.]
		"peacock":
			m.Crest = [x*13.,.7,2,-x*18.,x*26.]
			m.Neck = [y*4.,.4,1,-x*18.,x*24.]
			m.TailBase = [x*4.,.3,1,x*17.,-x*11.]
			m.TrainL = [z*4.,.6,2,z*17.,-z*8.]
			m.TrainR = [-z*4.,.6,2,-z*17.,z*8.]
		"wolf":
			m.Tail1 = [y*13.,.25,1,y*22.,-y*13.]
			m.Tail2 = [y*19.,.9,1,y*24.,-y*16.]
			m.Head = [z*4.,.1,1,y*21.,-y*17.]
			m.Jaw = [x*3.,.7,2,x*21.,-x*4.]
			for ear in ["EarL","EarR"]: m[ear] = [x*7.,.5,2,x*27.]
		"piglet":
			m.Head = [z*5.,.3,1,x*23.,-x*15.]
			m.Snout = [x*8.,.1,3,x*14.,-x*9.]
			m.Tail1 = [y*22.,.2,3,x*23.]
			for ear in ["EarL","EarR"]: m[ear] = [x*10.,.4,2,x*32.]
		"mole":
			m.Head = [y*9.,.1,2,x*19.,-x*21.]
			for side in [-1.,1.]:
				var paw := "L" if side<0 else "R"
				m["LegF"+paw] = [x*5.,side,1,x*25.,-x*45.+z*side*20.]
				m["PawF"+paw] = [z*side*8.,.4,1,x*30.,-x*33.]
		"elephant_calf","mama_elephant","papa_elephant":
			var calf := key=="elephant_calf"
			var sweep := key=="mama_elephant"
			m.Head = [y*3.,.1,1,y*27. if sweep else x*13.,-y*24. if sweep else -x*9.]
			m.Tail1 = [y*18.,.4,2,x*10.]
			for side in [-1.,1.]:
				m["EarL" if side<0 else "EarR"] = [y*side*12.,.35,2,y*side*30.]
			for i in 4:
				var axis := y if sweep else x
				m["Trunk"+str(i+1)] = [y*5.+x*3.,i*.62,1,axis*(17.-i*2.),-axis*(22. if calf else 11.)]
			if key=="papa_elephant":
				for leg in ["LegFL","LegFR"]: m[leg] = [x*2.,0.,1,-x*32.,x*6.]
		"bee":
			m.Abdomen = [x*9.,.7,2,x*32.]
			m.Stinger = [x*5.,1.,2,x*15.]
			m.AntennaL = [z*10.,.4,3,z*14.]
			m.AntennaR = [-z*10.,.8,3,-z*14.]
		"bear":
			m.Body = [y*4.,0.,1,y*29.-x*9.]
			m.Head = [-y*4.,.35,1,-y*18.]
			m.LegFR = [z*3.,.1,1,-z*26.-x*20.,-x*66.+z*24.]
			m.PawFR = [x*4.,.6,1,x*24.,x*34.]
		"bear_cub":
			m.Head = [z*8.,.45,1,x*13.+z*8.]
			m.EarL = [x*12.,.9,2,x*24.]
			m.EarR = [x*11.,1.4,2,x*24.]
			m.LegFL = [x*3.,.25,1,x*22.]
			m.LegFR = [x*3.,.35,1,x*22.]
		"crystal_crocodile":
			for i in 7: m["Tail"+str(i)] = [y*(4.+.55*i)+x, i*.64,1,-y*3.]
			m.Spine = [y*5.,0.,1,-y*12.]
			m.Skull = [x*4.-y*5.,.35,1,x*8.]
		"crystal_serpent":
			for head in ["Left","Crown","Right"]:
				var side := float(["Left","Crown","Right"].find(head)-1)
				for i in 4: m[head+str(i)] = [z*3.+x*1.6,i*.51+side*2.,1,z*side*3.-x*3.]
				m[head+"Jaw"] = [x*6.,side*2.,2,x*9.]
		"gloomfang","spire_drake","slagback":
			var hound := key=="gloomfang"
			var drake := key=="spire_drake"
			m.Tail = [y*(23. if hound else 15.)+x*(6. if drake else 3.),1.4,1,y*(-18. if hound else 13.)]
			m["Skull" if not drake else "Head"] = [x*(6. if hound else 3.)+z*2.,.28,2,-x*9.]
			m.Jaw = [x*(5. if drake else 3.),1.,2,x*11.]
		"aurora_ray","aetherling":
			var ray := key=="aurora_ray"
			for i in (3 if ray else 8):
				m[("Tail" if ray else "Curl")+str(i)] = [x*(9. if ray else 3.)+y*4.,i*.62,1,y*3.]
			for s in [-1,1]:
				var fin := "Wing"+str(s) if ray else ("Fin.L" if s==1 else "Fin.R")
				m[fin] = [z*s*11.+x*4.,.66,1,z*s*13.]
		"siltmaw":
			for i in range(1,12): m["Ring"+str(i)] = [y*1.6+x*.8,i*.57,1,x*-.8]
			m.Skull = [y*5.,.25,1,-x*11.]
		"glass_stinger":
			for i in 5: m["Hook"+str(i)] = [x*4.+y*3.,i*.7,1,-x*4.]
		"ice_queen","vampire_countess":
			var ice := key=="ice_queen"
			m.Torso = [y*(4. if ice else 8.),.2,1,-x*7.+y*9.]
			m.Head = [z*3.-y*4.,.52,1,x*6.]
			for side in [".L",".R"]:
				var s := 1. if side==".L" else -1.
				m["Train"+side] = [x*9.+z*s*5.,1.4+s*.42,1,x*12.]
				m["Drape"+side] = [z*s*7.,1.1,2,-z*s*13.]
			if ice: m.Diadem = [y*6.,.81,1,y*15.]
			else: m.Swarm = [y*16.,.48,1,y*27.]
		"golem1","golem2","golem3","cindermaw":
			var style := ["golem1","golem2","golem3","cindermaw"].find(key)
			m.Chest = [y*(7.-style)+z*(2.+style),.4,1,[-y*17.,-x*12.,y*16.,-x*16.][style]]
			m.Head = [x*3.-y*4.,.84,1,x*6.]
			for s in [-1,1]:
				var suffix := ".L" if s==1 else ".R"
				m["Forearm"+suffix] = [x*s*(5.+style),.8,1,x*(-7.-style*3.)]
				m["Fist"+suffix] = [z*s*6.,1.2,1,y*s*11.]
			if style==3: m.Cinders = [y*14.,1.,1,y*25.]
		"cloudhart":
			m.Head = [x*2.+y*4.,.68,2,x*0.]
		"vesper_owl","knellwing","mire_harrower":
			var owl := key=="vesper_owl"
			var bell := key=="knellwing"
			for s in [-1,1]:
				m["Wing"+str(s)] = [z*s*(13. if owl else 8.)+x*3.,.57,2 if owl else 1,z*s*(18. if bell else 12.)]
			if owl: m.Head = [y*16.+z*5.,.36,1,z*10.]
			elif bell:
				m.Bell = [z*8.,1.,1,-x*9.]
				m.Clapper = [z*18.,1.72,1,x*15.]
			else:
				m.Skull = [y*8.,.3,1,x*12.]
				for j in 12: m["Rag"+str(j)] = [x*9.,j*.49,1,x*16.]
		"tideclaw","sun_scarab","opal_cobra","dune_reaver":
			for s in [-1,1]:
				var side := ".L" if s==1 else ".R"
				match key:
					"tideclaw":
						m["Pincer"+str(s)] = [y*11.,s*1.5,2,y*s*16.]
						m["Arm"+str(s)] = [x*s*6.,.4,1,-x*12.]
					"sun_scarab":
						m["Fan"+str(s)] = [z*s*11.,.7,3,z*s*19.]
						m["Shell"+str(s)] = [z*s*4.,.15,1,z*s*7.]
					"opal_cobra":
						m["Hood"+str(s)] = [z*s*4.,1.,1,z*s*9.]
						m.Neck = [z*8.+y*6.,.45,1,-x*13.]
						m.Head = [z*-5.,.88,1,x*6.]
					"dune_reaver":
						m["Streamer"+side] = [x*12.+z*s*7.,1.+s*.44,2,x*17.]
						m["Pincer"+side] = [y*s*8.,.3,1,y*s*13.]
						m.Mandible = [x*6.,.56,2,x*13.]
		"maw_of_dust":
			for i in 8: m["Petal"+str(i)] = [x*6.,TAU*i/8.,2,x*9.]
			m.Neck = [y*3.,.2,1,x*0.]
		"sirocco":
			m.Orbit = [y*24.,.2,1,y*35.]
			m.Mask = [z*5.+y*8.,1.,1,-z*14.]
		"cinder_eye":
			m.Iris = [y*9.+x*3.,.35,1,x*-5.]
			m.Orbit = [z*16.,.2,1,z*28.]
			for i in 9: m["Wisp"+str(i)] = [x*8.+z*5.,i*.62,2,z*13.]
		"bilewraith":
			for i in 10: m["Bubble"+str(i)] = [z*13.,i*.76,1,y*18.]
			for s in [-1,1]: m["Arm"+str(s)] = [z*s*3.,s*.7,1,x*0.]
		"pyre_herald","khepra":
			var fire := key=="pyre_herald"
			m.Chest = [y*6.+x*3.,.29,1,-x*11.]
			m.Skull = [-y*4.,.68,1,x*9.]
			for s in [-1,1]:
				m[("Banner" if fire else "Linen")+str(s)] = [x*12.+z*s*6.,s*.87,2,x*15.]
			if fire: m.Shards = [y*14.,1.,1,y*24.]
			else: m.Tabard = [x*7.,.84,1,x*13.]
		"giltwatch":
			m.Mask = [y*11.,.68,1,-x*9.]
			for s in [-1,1]: m["Fan"+str(s)] = [z*s*10.,.15,1,z*s*20.]
		"road_breaker","road_bowyer","road_warden","road_hexer","road_knife":
			var style := ["road_breaker","road_bowyer","road_warden","road_hexer","road_knife"].find(key)
			var brace:Vector3 = [-x*12.+y*14.,y*-12.,x*9.,-x*8.,y*18.][style]
			m.Chest = [y*[6.,3.,5.,4.,9.][style]+z*2.,.21,1,brace]
			m.Head = [-y*3.+x*2.,.56,1,-brace*.52]
			m.Cape = [x*(5.+style)+z*3.,.8+style*.14,2,x*11.]
	return m
