extends RefCounted
## Each contact pairs a physical transient with the creature's own accent.
## Paths are relative to assets/audio. Boss directors own their own mixes.
const PAIRS := {
	"veilbloom":["creatures/veilbloom",1.0,"skills/coif_cleanse",1.42],
	"gloamstalker":["creatures/gloamstalker",1.0,"skills/tunic_vanish",.81],
	"gloamstalker_charge":["creatures/gloamstalker",.86,"skills/shoes_blink",0.8],
	"cinderclasp":["creatures/cinderclasp",1.0,"skills/firebolt",1.58],
	"cinderclasp_charge":["creatures/cinderclasp",.86,"skills/firebolt",1.1],
	"bee":["creatures/bee",1.0,"azure_bolt",1.95],
	"bear":["creatures/bear",1.0,"vorrakh_inhale",1.28],
	"bear_cub":["creatures/bear_cub",1.0,"skills/black_dragon_rend",1.85],
	"wolf":["creatures/wolf",1.0,"rimefang_howl",1.64],
	"peacock":["creatures/peacock",1.0,"skills/chood_focus",1.47],
	"deer":["creatures/deer",1.0,"skills/dstaff_entangling_roots",1.31],
	"lamb":["creatures/lamb",1.0,"skills/lboots_dash",1.56],
	"duck":["creatures/duck",1.0,"skills/flurry",1.85],
	"papa_elephant":["creatures/papa_elephant",1.0,"skills/black_dragon_landing",.83],
	"mama_elephant":["creatures/mama_elephant",1.0,"skills/waraxe_blood_rush",.88],
	"elephant_calf":["creatures/elephant_calf",1.0,"skills/bonk",1.32],
	"mole":["creatures/mole",1.0,"skills/dstaff_entangling_roots",1.59],
	"piglet":["creatures/piglet",1.0,"vorrakh_inhale",1.95],
	"black_dragon_brood_fire":["creatures/black_dragon_brood_fire",1.0,"skills/black_dragon_breath",1.48],
	"black_dragon_brood_frost":["creatures/black_dragon_brood_frost",1.0,"rimefang_paw",1.45],
	"black_dragon_brood_thunder":["creatures/black_dragon_brood_thunder",1.0,"azure_bolt",1.34],
	"khepra":["creatures/khepra",1.0,"skills/life_fracture",.92],
	"khepra_charge":["creatures/khepra",.86,"skills/life_fracture",0.7],
	"siltmaw":["creatures/siltmaw",1.0,"skill_crush",1.13],
	"siltmaw_charge":["creatures/siltmaw",.86,"skills/black_dragon_landing",1.15],
	"pyre_herald":["creatures/pyre_herald",1.0,"skills/firebolt",.83],
	"pyre_herald_charge":["creatures/pyre_herald",.86,"skills/black_dragon_breath",1.25],
	"slagback":["creatures/slagback",1.0,"skills/firebolt",1.32],
	"slagback_charge":["creatures/slagback",.86,"skills/firebolt",0.86],
	"cindermaw":["creatures/cindermaw",1.0,"skills/firebolt",.93],
	"golem1":["creatures/golem1",1.0,"skill_crush",.8],
	"golem2":["creatures/golem2",1.0,"skill_shatter",.79],
	"golem3":["creatures/golem3",1.0,"azure_bolt",.84],
	"giltwatch":["creatures/giltwatch",1.0,"skills/gbow_confident_shot",1.1],
	"giltwatch_charge":["creatures/giltwatch",.86,"skills/robe_time_skip",1],
	"gloomfang":["creatures/gloomfang",1.0,"skills/black_dragon_rend",1.29],
	"gloomfang_charge":["creatures/gloomfang",.86,"rimefang_howl",1.3],
	"road_breaker":["creatures/road_breaker",1.0,"veyl_rattle",1.58],
	"road_breaker_charge":["creatures/road_breaker",.86,"skill_crush",0.95],
	"road_bowyer":["creatures/road_bowyer",1.0,"legacy/weapons/recurve_bow_attack",1.03],
	"road_bowyer_charge":["creatures/road_bowyer",.86,"skills/gbow_confident_shot",1],
	"road_hexer":["creatures/road_hexer",1.0,"impacts/curse_staff_flesh",.95],
	"road_hexer_charge":["creatures/road_hexer",.86,"skills/life_fracture",1.25],
	"road_knife":["creatures/road_knife",1.0,"impacts/scimitar_flesh",1.31],
	"road_knife_charge":["creatures/road_knife",.86,"skills/flurry",1.1],
	"road_warden":["creatures/road_warden",1.0,"impacts/arming_sword_armor",1.02],
	"road_warden_charge":["creatures/road_warden",.86,"shield_clang",0.72],
	"mire_harrower":["creatures/mire_harrower",1.0,"skills/gouge",.95],
	"mire_harrower_charge":["creatures/mire_harrower",.86,"skills/black_dragon_rend",1.05],
	"bilewraith":["creatures/bilewraith",1.0,"skills/harvest",1.14],
	"knellwing":["creatures/knellwing",1.0,"skills/black_dragon_wingstorm",1.61],
	"knellwing_charge":["creatures/knellwing",.86,"last_toll",1.1],
	"cinder_eye":["creatures/cinder_eye",1.0,"skills/firebolt",1.56],
	"cinder_eye_charge":["creatures/cinder_eye",.86,"skills/black_dragon_breath",1.6],
	"cloudhart":["creatures/cloudhart",1.0,"skills/dstaff_entangling_roots",.84],
	"vesper_owl":["creatures/vesper_owl",1.0,"skills/black_dragon_wingstorm",1.84],
	"vesper_owl_charge":["creatures/vesper_owl",.86,"skills/shoes_blink",1.12],
	"spire_drake":["creatures/spire_drake",1.0,"skill_shatter",1.45],
	"spire_drake_charge":["creatures/spire_drake",.86,"skill_shatter",0.95],
	"tideclaw":["creatures/tideclaw",1.0,"impacts/s_staff_flesh",.83],
	"tideclaw_charge":["creatures/tideclaw",.86,"skills/black_dragon_landing",1.4],
	"aurora_ray":["creatures/aurora_ray",1.0,"skill_shatter",1.34],
	"aurora_ray_charge":["creatures/aurora_ray",.86,"azure_bolt",.9],
	"aetherling":["creatures/aetherling",1.0,"skills/shoes_blink",1.28],
	"aetherling_charge":["creatures/aetherling",.8,"azure_bolt",.74],
	"ice_queen":["creatures/ice_queen",1.0,"skill_shatter",1.16],
	"ice_queen_charge":["creatures/ice_queen",.86,"skill_shatter",0.86],
	"vampire_countess":["creatures/vampire_countess",1.0,"skills/harvest",1.11],
	"vampire_countess_smash":["creatures/vampire_countess",.88,"skill_shatter",.92],
	"crystal_crocodile":["creatures/crystal_crocodile",1.0,"skill_shatter",.98],
	"crystal_crocodile_charge":["creatures/crystal_crocodile",.86,"skills/rend",0.9],
	"crystal_serpent":["creatures/crystal_serpent",1.0,"skill_shatter",1.64],
	"crystal_serpent_charge":["creatures/crystal_serpent",.86,"skill_shatter",1.3],
	"sun_scarab":["creatures/sun_scarab",1.0,"impacts/mace_armor",1.5],
	"sun_scarab_charge":["creatures/sun_scarab",.86,"skills/firebolt",0.78],
	"opal_cobra":["creatures/opal_cobra",1.0,"skills/tunic_vanish",1.8],
	"opal_cobra_charge":["creatures/opal_cobra",.86,"azure_bolt",1.05],
	"opal_cobra_rattle":["creatures/opal_cobra",1.3,"veyl_rattle",1.5],
	"sirocco":["creatures/sirocco",1.0,"skills/black_dragon_wingstorm",1.32],
	"sirocco_charge":["creatures/sirocco",.86,"skills/black_dragon_wingstorm",0.92],
	"glass_stinger":["creatures/glass_stinger",1.0,"skill_shatter",1.85],
	"glass_stinger_charge":["creatures/glass_stinger",.86,"azure_bolt",1.2],
	"maw_of_dust":["creatures/maw_of_dust",1.0,"skills/dstaff_entangling_roots",.68],
	"dune_reaver":["creatures/dune_reaver",1.0,"impacts/trident_flesh",.97],
	"dune_reaver_charge":["creatures/dune_reaver",.86,"skill_shatter",1.25],
}

static func contact(actor: Node3D, species: String) -> void:
	if not PAIRS.has(species) or not actor.is_inside_tree():
		return
	var audio = actor.get_node("/root/GameAudio")
	if audio.closing or not audio.focused or not is_instance_valid(audio.hero):
		return
	if actor.global_position.distance_squared_to(audio.hero.global_position) > 30.*30.:
		return
	var pair: Array = PAIRS[species]
	var pitch: float = audio.variation.randf_range(.93,1.07)
	var gain := linear_to_db(audio.variation.randf_range(.92,1.08))
	for i in 2:
		var channel := "Contact" if i == 0 else "Accent"
		var voice := actor.get_node_or_null(channel) as AudioStreamPlayer3D
		if not voice:
			voice = AudioStreamPlayer3D.new()
			voice.name = channel
			voice.bus = &"Effects"
			voice.unit_size = 14.
			voice.max_distance = 42.
			actor.add_child(voice)
		var clip: String = pair[i*2]
		if clip.begins_with("impacts/"):
			clip += ["","_2","_3"][audio.variation.randi_range(0,2)]
		var path := "res://assets/audio/"+clip+".wav"
		if not audio.sounds.has(path):
			audio.sounds[path] = load(path)
		voice.stream = audio.sounds[path]
		voice.pitch_scale = pair[i*2+1]*pitch
		voice.volume_db = (-10. if i == 0 else -15.)+gain
		voice.play()
