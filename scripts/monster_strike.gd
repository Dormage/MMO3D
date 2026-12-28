extends Node3D
## Shared clock for authored attacks. X is caster-right, Z points toward the victim.
## Label, primary, highlight, authored contact fraction, offline windup, seal lobes.
var motion: Array
var spell_fx: Node3D
const LanternStrike := preload("res://scripts/lantern_strike.gd")
var lantern: LanternStrike
var local_nova := false
var role := "attack"
var ward: MeshInstance3D
# Only for offline play and impacts received without the corresponding windup.
# Normal online casts supply the full reach, including the caster's radius.
const NOVA_SKILL := {
	"orivane":"lantern_corona",
	"prismarch":"faultline_crown", "azure_dragon":"tempest_break",
	"eclipse_seraph":"crown_of_totality", "ossivar":"bone_cathedral",
	"kharoz":"eclipse_nova", "vorrakh":"eclipse_nova", "veyl":"shared_tithe",
}
const NOVA_REACH := {
	"lantern_corona":6.,
	"faultline_crown":5., "tempest_break":6., "crown_of_totality":6.,
	"bone_cathedral":7., "eclipse_nova":6., "shared_tithe":6.,
}
var nova_range := 0.

var seal_tween: Tween
var sealed := false
var tether: Node3D

func contract_holder(hero: Node3D) -> void:
	if not tether and hero:
		tether = preload("res://scripts/veyl_chain.gd").new()
		actor.add_child(tether)
		if ward:
			tether.remaining = ward.material_override.get_shader_parameter("remaining")
	if tether:
		tether.holder = hero
		tether.visible = hero != null
		tether.set_process(hero != null)


func sun_seal(active: bool, restored := false, remaining := 1.) -> void:
	if active and not ward:
		ward = MeshInstance3D.new()
		var shell := SphereMesh.new()
		shell.radius = 3.13
		shell.height = 8.44
		ward.mesh = shell
		var material := ShaderMaterial.new()
		material.shader = preload("res://shaders/sun_seal.gdshader")
		material.set_shader_parameter("contract",actor.species=="veyl")
		material.set_shader_parameter("maw",actor.species=="vorrakh")
		ward.material_override = material
		ward.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		actor.add_child(ward)
		ward.position.y = 3.57
	if active:
		ward.material_override.set_shader_parameter("remaining",clampf(remaining,0.,1.))
		if tether:
			tether.remaining = clampf(remaining,0.,1.)
	if not ward or sealed == active:
		return
	sealed = active
	if seal_tween:
		seal_tween.kill()
	ward.show()
	var mat := ward.material_override as ShaderMaterial
	mat.set_shader_parameter("king",actor.species=="kharoz")
	mat.set_shader_parameter("fracture",0.)
	seal_tween = ward.create_tween()
	if active:
		ward.scale = Vector3.ONE*.2
		seal_tween.tween_property(ward,"scale",Vector3.ONE,.32).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	else:
		seal_tween.tween_property(ward,"scale",Vector3.ONE*(.04 if restored else 1.48),.37)
		if not restored:
			seal_tween.parallel().tween_method(func(t:float): mat.set_shader_parameter("fracture",t),0.,1.,.37)
		seal_tween.tween_callback(ward.hide)

const BossAudio := preload("res://scripts/boss_skill_audio.gd")
var skill_audio: BossAudio
var bell: AudioStreamPlayer3D
var tolled := false
# Offline reach, interval and power. Online combat uses the server item builds.
const WILDLIFE := {
	"bee":[1.55,1.8,9],
	"bear":[1.95,2.6,25],
	"bear_cub":[1.45,2.1,8],
	"piglet":[1.45,1.9,7],
	"mole":[1.55,2.2,10],
	"elephant_calf":[1.8,2.1,12],
	"mama_elephant":[2.55,2.7,21],
	"papa_elephant":[2.85,3.0,28],
	"duck":[1.45,1.8,6],
	"lamb":[1.55,2.1,9],
	"deer":[1.95,2.5,17],
	"peacock":[1.65,2.1,13],
	"wolf":[1.85,1.9,20]
}
## Monsters whose attacks live in scripts/moves and whose clips come from
## tools/monster_moves.py, which reads this table: seconds from the hit to rest.
const PACE := {
	"sun_scarab":.95,"sirocco":.95,"dune_reaver":.75,
	"gloamstalker":.8,"cinderclasp":.9,"khepra":.95,"siltmaw":.95,"pyre_herald":.95,"slagback":.95,
	"giltwatch":.95,"gloomfang":.95,"road_breaker":.95,"road_bowyer":.95,"road_hexer":.95,"road_knife":.9,"road_warden":.95,
	"mire_harrower":.95,"knellwing":.95,"cinder_eye":.95,"vesper_owl":.95,"spire_drake":.95,"tideclaw":.95,
	"ice_queen":.56,"crystal_crocodile":.88,"crystal_serpent":.8,
}
## Skills that use the second, stronger attack.
const STRONG := ["flurry","bonk","life_fracture","impale","firebolt","gbow_confident_shot","shatter","rbow_silencing_arrow","gouge","rend","dstaff_entangling_roots"]
const MOVES := {
	"duck": ["Paddle Splash","49bbdf","dcffff",.5,0.45,5],
	"lamb": ["Woolly Ram","e4b058","fff2c9",.5,0.65,5],
	"deer": ["Briar Toss","9cc44c","ffe399",.5,0.8,5],
	"peacock": ["Prism Peck","229ec2","a8f157",.5,0.6,5],
	"wolf": ["Fang Snap","7f9ec1","e9faff",.5,0.55,5],
	"piglet": ["Snout Rush","e99773","ffdfac",.5,0.5,5],
	"mole": ["Burrow Uppercut","905832","ffcf82",.5,0.7,5],
	"elephant_calf": ["Trunk Flick","62cbe3","d2fffa",.5,0.6,5],
	"mama_elephant": ["Ivory Sweep","d9b786","fff7dc",.5,0.85,5],
	"papa_elephant": ["Earth Stamp","b27740","ffe5ae",.5,1.0,5],
	"khepra": ["Funeral Shroud","c868ff","ffe1a4",.5,1.2,6],
	"siltmaw": ["Dune Breach","41dec9","ffe1a4",.5,.9,6],
	"vorrakh": ["Solar Maw","ff4406","ffda54",46./66.,1.55,12],
	"veyl": ["Usurer’s Chain","19ffc4","ffad38",46./66.,1.55,8],
	"kharoz": ["Sunfire Verdict","ff4a0a","ffdf54",46./66.,1.55,12],
	"ossivar": ["Marrow Requiem","16dabf","fff2c4",50./70.,1.65,12],
	"giltwatch": ["Midnight Chime","ffaf31","39ffde",.5,1.45,12],
	"bee": ["Needle Dive","ffac18","fff5a2",.5,.45,6],
	"bear": ["Timber Swipe","d97936","fff4d8",.5,.85,3],
	"bear_cub": ["Scramble Pounce","bb873d","f6d884",.5,.55,4],
	"gloomfang": ["Feral Pounce","a52afa","ff69bc",.5,.85,6],
	"road_breaker": ["Roadquake","ff692a","ffd581",.5,1.05,5],
	"road_bowyer": ["Split Feather","87ec85","ffedbf",.5,1.15,5],
	"road_hexer": ["Violet Spiral","b33afe","ffbaf8",.5,1.4,5],
	"road_knife": ["Crosscut","16debe","e5fff9",.5,0.55,5],
	"road_warden": ["Shield Rush","ffb334","fff2ab",.5,0.85,5],
	"vesperion": ["Requiem of Glass","42ffe3","ffce65",64./84.,2.15,12],
	"cinderclasp": ["Amber Vice","ff7430","fff0a1",.5,.62,6],
	"gloamstalker": ["Undertow","1fffe1","ff619a",.5,.72,4],
	"veilbloom": ["Pollen Lance","de67ff","fff4a8",.65,1.30,8],
	"knellwing": ["Last Toll","39f6e1","ffdd88",.5,1.30,8],
	"bilewraith": ["Crossed Venom","6fe00c","e6ff6a",33./54.,1.1,5],
	"mire_harrower": ["Rending Grasp","d31546","ffe2bb",.5,.95,4],
	"pyre_herald": ["Furnace Spiral","ff3809","ffdc6b",.5,1.35,8],
	"cinder_eye": ["Cinder Gaze","ff3609","ffe785",.5,1.15,7],
	"ice_queen": ["Winter's Crown","58caff","edffff",.5,.95,6],
	"vampire_countess": ["Crimson Edge","f0142f","ff8f86",.5,.85,3],
	"crystal_crocodile": ["Ruby Snap","ff3028","ffd599",.5,.62,8],
	"crystal_serpent": ["Triple Fang","b637ff","ffc761",.5,.72,3],
	"sun_scarab": ["Solar Ram","ffc223","43ffd6",.5,.75,3],
	"opal_cobra": ["Opal Fang","12e6c0","b06bff",.5,.75,3],
	"sirocco": ["Mirage Vortex","ff9837","59ffff",.5,.75,3],
	"glass_stinger": ["Glass Needle","a43cff","4d9dff",.5,1.3,3],
	"maw_of_dust": ["Golden Maw","f59a12","ffe27a",.5,.75,8],
	"dune_reaver": ["Scissor Sands","ff982d","ff47f5",.5,.76,4],
	"cloudhart": ["Skyfall Antlers","ff1a12","ff5040",.5,.75,8],
	"vesper_owl": ["Twilight Dive","d672ff","ffcc47",.5,.75,3],
	"spire_drake": ["Spire Snap","4ccfff","fff5cf",.5,.75,3],
	"tideclaw": ["Reef Crusher","ff7247","ffde70",.5,.75,3],
	"aurora_ray": ["Aurora Volley","8d67ff","39faff",.5,1.3,3],
	"aetherling": ["Psychic Howl","8a14ff","e02cff",.5,1.3,5],
	"golem1": ["Fault Line","ff6822","ffdf83",.5,.79,5],
	"golem2": ["Amethyst Bloom","ae42ff","ffcbfa",.5,.79,8],
	"slagback": ["Scalding Bite","ff4906","ffcb67",.5,.65,6],
	"cindermaw": ["Caldera Fist","ff3e06","ffcb43",.5,.79,7],
	"golem3": ["Storm Hammer","2174ff","97ffff",.5,.79,4],
	"orivane": ["Gilded Shear","ff8a24","65fff6",.625,1.,8],
	"prismarch": ["Prism Break","40ffea","ff8aff",2./3.,1.2,7],
	"azure_dragon": ["Thunder Breath","2985ff","c5ffff",30./54.,1.,6],
	"eclipse_seraph": ["Eclipse Verdict","ffc768","fff4d6",48./68.,1.59,12]
}
var actor
var move: Array
var start := -1.0
var impact := -1.0
var landed := false
var local_clock := 0.0
var contact := 0.0
var recovery := 0.0
var length_m := 0.0
var height := 0.0
var pieces: MultiMesh
var used := 0
var seal: MeshInstance3D
var ink: ShaderMaterial
var primary: Color
var accent: Color
var origin := Vector3.ZERO
var dest := Vector3.ZERO
var aim: Node3D
var fireball_center := Vector3.ZERO

func _ready() -> void:
	actor = get_parent()
	move = MOVES[actor.species]
	motion = preload("res://scripts/creature_motion.gd").PROFILES.get(actor.species,[.5,1.3] if PACE.has(actor.species) else [])
	actor.impact_delay = move[4]
	actor.attack_duration = actor._player.get_animation(actor._clips.attack).length
	contact = actor.attack_duration * move[3]
	recovery = minf(.68,actor.attack_duration-contact)
	top_level = true
	set_physics_process(false)
	hide()

static func shard_material() -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.vertex_color_use_as_albedo = true
	return mat

func _build() -> void:
	if actor.species in BossAudio.STYLES:
		skill_audio = BossAudio.new()
		add_child(skill_audio)
		skill_audio.setup(actor.species)
	# Common motes and ground mark. Individual bosses may add other batches.
	var shard := ArrayMesh.new()
	var verts := PackedVector3Array()
	for i in 4:
		var a := Vector3(cos(i*PI/2),0,sin(i*PI/2))
		var b := Vector3(cos((i+1)*PI/2),0,sin((i+1)*PI/2))
		if actor.species=="vorrakh":
			a.y = -.42
			b.y = -.42
		verts.append_array([a,Vector3.UP*.5,b,b,Vector3.DOWN*.5,a])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	shard.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
	var mat := shard_material()
	mat.albedo_color = Color.WHITE if actor.species=="veyl" else Color(1.65,1.65,1.65)
	shard.surface_set_material(0,mat)
	pieces = MultiMesh.new()
	pieces.mesh = shard
	pieces.transform_format = MultiMesh.TRANSFORM_3D
	pieces.use_colors = true
	pieces.instance_count = 104 if actor.species in ["veyl","vesperion"] else 128
	var batch := MultiMeshInstance3D.new()
	batch.multimesh = pieces
	batch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(batch)
	seal = MeshInstance3D.new()
	seal.mesh = PlaneMesh.new()
	ink = ShaderMaterial.new()
	ink.shader = preload("res://scripts/monster_seal.gdshader")
	ink.set_shader_parameter("lobes",float(move[5]))
	seal.material_override = ink
	seal.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(seal)
	if ResourceLoader.exists("res://scripts/moves/"+actor.species+".gd"):
		spell_fx = load("res://scripts/moves/"+actor.species+".gd").new()
		add_child(spell_fx)
	elif actor.species in LanternStrike.STYLES:
		lantern = LanternStrike.new()
		add_child(lantern)
		lantern.setup(self)
	elif actor.species=="veilbloom":
		spell_fx = preload("res://scripts/veilbloom_whirl.gd").new()
		add_child(spell_fx)
	elif actor.species=="maw_of_dust":
		spell_fx = preload("res://scripts/maw_charge.gd").new()
		add_child(spell_fx)
	elif actor.species=="bilewraith":
		spell_fx = preload("res://scripts/bile_blades.gd").new()
		add_child(spell_fx)
	elif actor.species=="cloudhart":
		spell_fx = preload("res://scripts/antler_slam.gd").new()
		add_child(spell_fx)
	elif actor.species=="cindermaw":
		spell_fx = preload("res://scripts/cindermaw_brawl.gd").new()
		add_child(spell_fx)
	elif actor.species in ["golem1","golem2","golem3"]:
		spell_fx = preload("res://scripts/golem_brawl.gd").new()
		add_child(spell_fx)
	elif actor.species=="vampire_countess":
		spell_fx = preload("res://scripts/crimson_blades.gd").new()
		add_child(spell_fx)
	elif actor.species=="opal_cobra":
		spell_fx = preload("res://scripts/cobra_strike.gd").new()
		add_child(spell_fx)
	elif actor.species=="glass_stinger":
		spell_fx = preload("res://scripts/glass_sting.gd").new()
		add_child(spell_fx)
	elif actor.species=="aetherling":
		spell_fx = preload("res://scripts/psychic_howl.gd").new()
		add_child(spell_fx)
	elif actor.species=="aurora_ray":
		spell_fx = preload("res://scripts/aurora_volley.gd").new()
		add_child(spell_fx)
	elif actor.species=="vesperion":
		spell_fx = preload("res://scripts/vesperion_requiem.gd").new()
		add_child(spell_fx)
	elif actor.species=="vorrakh":
		pieces.instance_count = 80
		spell_fx = preload("res://scripts/vorrakh_fx.gd").new()
		add_child(spell_fx)
	elif actor.species=="veyl":
		spell_fx = preload("res://scripts/veyl_tithe.gd").new()
		add_child(spell_fx)
	elif actor.species=="kharoz":
		pieces.instance_count = 132
		spell_fx = preload("res://scripts/kharoz_sun.gd").new()
		add_child(spell_fx)
	elif actor.species=="ossivar":
		pieces.instance_count = 152
		spell_fx = preload("res://scripts/ossivar_requiem.gd").new()
		add_child(spell_fx)
	elif actor.species=="orivane":
		spell_fx = preload("res://scripts/orivane_corona.gd").new()
		add_child(spell_fx)
	elif actor.species=="prismarch":
		pieces.instance_count = 208
		spell_fx = preload("res://scripts/prismarch_break.gd").new()
		add_child(spell_fx)
	elif actor.species=="azure_dragon":
		pieces.instance_count = 64
		spell_fx = preload("res://scripts/azure_storm.gd").new()
		add_child(spell_fx)
	elif actor.species=="eclipse_seraph":
		pieces.instance_count = 84
		spell_fx = preload("res://scripts/seraph_verdict.gd").new()
		add_child(spell_fx)

func _aim_at(point: Vector3) -> void:
	var direction: Vector3 = point-actor.global_position
	length_m = maxf(.45,Vector2(direction.x,direction.z).length())
	height = point.y-actor.global_position.y
	global_position = actor.global_position
	rotation.y = atan2(direction.x,direction.z)
	actor.rotation.y = rotation.y+actor.yaw_offset
	origin = Vector3(0,actor.model_height*.55,actor.body_radius*.65)
	dest = Vector3(0,height+.87,length_m)

func begin(first: float, last: float, target: Node3D, skill := "", radius := 0.) -> void:
	if actor._dead or not is_instance_valid(target):
		return
	if NOVA_SKILL.has(actor.species):
		role = "nova" if skill == NOVA_SKILL[actor.species] else "attack"
		# Use the confirmed cast duration so crossing half HP mid-swing never
		# swaps clips on one client. Reap hits at frame 24 of 40.
		if actor.species=="orivane" and role=="attack" and last-first < 90.:
			role = "reap"
		if role == "nova":
			nova_range = radius if radius > 0 else NOVA_REACH[skill] + actor.body_radius
		actor.attack_duration = actor._player.get_animation(actor._clips[role]).length
		contact = actor.attack_duration * move[3]
		if role=="reap":
			contact = 24./30.
		if actor.species in ["azure_dragon","orivane"] and role=="nova":
			contact = 66./30. # Tempest Break has its own 86-frame take.
		if actor.species=="eclipse_seraph" and role=="nova":
			contact = 72./30.
		if actor.species=="ossivar" and role=="nova":
			contact = 69./30.
		if actor.species in ["kharoz","veyl","vorrakh"] and role=="nova":
			contact = 60./30.
		recovery = minf(.68,actor.attack_duration-contact)
	elif actor.species in ["cindermaw","golem1","golem2","golem3"]:
		role = "attack"
		if skill == "bonk_t5":
			role = "spin" if actor.species == "cindermaw" else "smash"
		# They rest 1.15 s after a punch and longer after the skill, so both can play out.
		recovery = .9 if role == "attack" else 1.05
	elif actor.species in ["aurora_ray","glass_stinger","aetherling"]:
		role = "charge" if skill.begins_with("gbow_confident_shot") else "attack"
		recovery = 1.
	elif PACE.has(actor.species):
		role = "attack"
		for word: String in STRONG:
			if skill.begins_with(word):
				role = "charge"
		actor.attack_duration = actor._player.get_animation(actor._clips[role]).length
		contact = actor.attack_duration*move[3]
		recovery = PACE[actor.species]
	elif actor.species == "opal_cobra":
		role = "charge" if skill.begins_with("flurry") else "attack"
		# The charge is a longer clip, keyed finely enough to rattle.
		actor.attack_duration = actor._player.get_animation(actor._clips[role]).length
		contact = actor.attack_duration*move[3]
		recovery = .95
	elif actor.species == "vampire_countess":
		role = "smash" if skill.begins_with("harvest") else "attack"
		recovery = .7 # Her next swing can start this soon.
	elif actor.species == "vesperion":
		nova_range = radius if radius > 0 else actor.attack_reach + actor.body_radius
	if not pieces:
		_build()
	if actor.species in ["knellwing","vesperion"] and not bell:
		bell = AudioStreamPlayer3D.new()
		bell.stream = load("res://assets/audio/requiem.wav" if actor.species == "vesperion" else "res://assets/audio/last_toll.wav")
		bell.max_distance = 16
		bell.volume_db = -7
		bell.position.y = .8
		add_child(bell)
	if skill_audio:
		skill_audio.reset()
	tolled = false
	start = first
	impact = last
	aim = target
	landed = false
	primary = Color("ac3aff") if actor.eclipsed() else Color(move[1])
	accent = Color("ff508e") if actor.eclipsed() else Color(move[2])
	if role=="reap":
		primary = Color("c560ff")
	if actor.species == "vesperion":
		if actor.health*2 <= actor.base_health:
			primary = Color("ff2457")
		# Quick weapon skills must not turn the toll into a squeal.
		bell.pitch_scale = clampf(215.0 / maxf(1,last-first),.7,1.6)
		bell.max_distance = 36
	ink.set_shader_parameter("tone",primary)
	_aim_at(aim.global_position)
	show()
	actor.combat_pose(role,(impact-start)*.01+recovery,true)

func begin_local(target: Node3D) -> void:
	local_clock = 0
	begin(0,actor.impact_delay*100,target,NOVA_SKILL[actor.species] if local_nova else "")
	set_physics_process(true)

func _physics_process(delta: float) -> void:
	local_clock += delta*100
	sample(local_clock)

func release(tick: float, target: Node3D, skill := "") -> void:
	if landed and impact==tick:
		return
	if not visible or impact != tick:
		var delay:float = 2.4 if skill=="crown_of_totality" else actor.impact_delay
		if actor.species=="vesperion":
			delay = 1.65 if actor.health*2<=actor.base_health else 2.15
		if actor.species=="orivane" and actor.health*2<=actor.base_health:
			delay = .8
		if skill in ["lantern_corona","tempest_break"]:
			delay = 2.2
		if actor.species=="ossivar":
			delay = 1.25 if actor.health*2<=actor.base_health else 1.65
		if skill=="bone_cathedral":
			delay = 2.3
		if actor.species in ["kharoz","veyl","vorrakh"]:
			delay = (1.1 if actor.health*2<=actor.base_health else 1.55) + (.45 if skill==NOVA_SKILL[actor.species] else 0.)
		if actor.species in ["ossivar","veyl","vorrakh","vesperion","prismarch"] and not actor._dead and is_instance_valid(target):
			# A late observer must see the cut immediately, without an idle blend.
			actor._player.stop(true)
		begin(tick-delay*100,tick,target,skill)
	if visible and is_instance_valid(target):
		_aim_at(target.global_position)
		if not landed and role in ["attack","spin","smash","charge"]:
			var sound: String = actor.species+"_"+role
			const Sounds := preload("res://scripts/monster_attack_audio.gd")
			Sounds.contact(actor,sound if Sounds.PAIRS.has(sound) else actor.species)
		if skill_audio and not landed:
			var center: bool = role=="nova" or actor.species=="vesperion"
			skill_audio.impact(role,global_position if center else to_global(dest))
		if spell_fx and not landed:
			spell_fx.impact(role=="nova")
		landed = true

func stop_cast() -> void:
	if skill_audio:
		skill_audio.reset()
	if actor.species in ["ossivar","veyl","vorrakh","vesperion"] and spell_fx:
		spell_fx.cancel()
	elif actor.species in ["azure_dragon","kharoz"] and spell_fx:
		spell_fx.silence_charge()
	elif PACE.has(actor.species) and spell_fx:
		spell_fx.rest()
	elif actor.species in ["cloudhart","cindermaw","golem1","golem2","golem3","aurora_ray","glass_stinger","vampire_countess","opal_cobra","aetherling"] and spell_fx:
		spell_fx.rest()
	if actor.boss_motion:
		actor.boss_motion.sample(0.,0.,false)
	if actor.species in WILDLIFE:
		actor._model.rotation = Vector3.ZERO
	if actor.species in WILDLIFE or actor.species in ["gloomfang","maw_of_dust"]:
		actor._model.position = Vector3.UP*actor.foot_offset
	if bell and not landed:
		bell.stop()
	hide()
	set_physics_process(false)
	aim = null
	if not actor._dead and actor._player.current_animation == actor._clips[role]:
		actor._emote_time = 0
		actor._play_idle()

func sample(now: float) -> void:
	if not visible:
		return
	var t := (now-impact)*.01
	if actor._dead or t >= recovery:
		stop_cast()
		return
	var p := clampf((now-start)/maxf(1,impact-start),0,1)
	if skill_audio and not landed:
		skill_audio.windup(p,(impact-start)*.01)
	if actor.species=="vesperion" and not tolled:
		# Join the score on the current beat, even after a late windup.
		bell.play(2.15*p+maxf(0.,t)*bell.pitch_scale)
		tolled = true
	var r := clampf(t/recovery,0,1) if landed else 0.0
	if not landed and is_instance_valid(aim):
		_aim_at(aim.global_position)
	# Keep mesh and strike geometry on one timeline. Slow near anticipation,
	# accelerate into contact, then let the follow-through lose momentum.
	var phase := p
	if not motion.is_empty():
		var hold:float = motion[0]
		var release := clampf((p-hold)/(1.-hold),0.,1.)
		phase = .52*smoothstep(0.,hold,p)+.48*pow(release,motion[1])
		r = 1.-pow(1.-r,1.55)
	if actor._player.current_animation == actor._clips[role]:
		actor._emote_time = maxf(.05,recovery-t)
		# Boss takes already contain the anticipation and acceleration.
		actor._player.seek(lerpf(contact,actor.attack_duration-.001,r) if landed else contact*phase,true)
	if actor._model_sleeping:
		return
	if actor.boss_motion:
		actor.boss_motion.sample(p,r,role=="nova" or actor.species=="vesperion")
	used = 0
	var ground := Vector3(0,height+.08,length_m)
	seal.visible = actor.species not in WILDLIFE
	seal.position = ground
	seal.scale = Vector3.ONE*(.68+actor.body_radius*.38)*(1+.46*r)
	if role=="nova":
		seal.position = Vector3.UP*.13
		seal.scale = Vector3.ONE*nova_range/.89
	ink.set_shader_parameter("phase",p+r)
	if lantern:
		seal.scale *= 1.55
		lantern.sample(origin,dest,p,r,landed)
	if spell_fx:
		spell_fx.sample(p,r,role=="nova",ground)
	else:
		_pattern(phase,r,ground)
	if landed and not spell_fx and actor.species not in WILDLIFE:
		_burst(r)
	pieces.visible_instance_count = used

func impact_seconds() -> float:
	return (impact-start)*.01

func _line(a: Vector3,b: Vector3,width: float,color: Color) -> void:
	var axis := b-a
	if axis.length_squared()<.000001 or width<.0001:
		return
	var side := axis.cross(Vector3.UP if absf(axis.normalized().y)<.95 else Vector3.RIGHT).normalized()
	var basis := Basis(side*width,axis,side.cross(axis).normalized()*width)
	pieces.set_instance_transform(used,Transform3D(basis,(a+b)*.5))
	pieces.set_instance_color(used,color)
	used += 1

func _rad(a: float) -> Vector3:
	return Vector3(cos(a),0,sin(a))

func _burst(r: float) -> void:
	for i in 20:
		var v := _rad(i*2.4)*(.5+fposmod(i*.738,1.0))+Vector3.UP*(.2+sin(i*4.1))
		var point := dest+v*r-Vector3.UP*r*r
		_line(point,point+v*.34*(1-r),.046*(1-r),accent if i%3 else primary)

func _pattern(p: float,r: float,ground: Vector3) -> void:
	var fade := 1-r
	var travel := smoothstep(.36,1,p)
	var up := Vector3.UP
	var x := Vector3.RIGHT
	var z := Vector3.BACK
	match actor.species:
		"duck":
			# Wings scoop water into two crossing sprays.
			actor._model.rotation.z = .29*sin(TAU*p)*fade
			actor._model.position = up*(.16*sin(PI*p))+z*maxf(0.,length_m-.68)*travel*fade
			for i in 18:
				var f := travel*(.48+.52*(i%9)/8.)
				var side := 1. if i%2 else -1.
				var drop := ground*f+x*side*(.35-.64*f+r*.55)+up*(.23+(.32+.045*(i%6))*sin(PI*f)+.36*sin(PI*r))
				_line(drop,drop+(up*(1.-2.*f)+z)*.086,.041*travel*fade,primary if i%3 else accent)
		"lamb":
			# Compress, spring forward and scatter tufts of wool.
			var jump := smoothstep(.44,1.,p)
			actor._model.position = up*(.31*sin(PI*jump)-.09*sin(PI*p))+z*maxf(.12,length_m-.56)*jump*fade
			actor._model.rotation.x = (.29*jump-.13*sin(PI*p))*fade
			for i in 13:
				var a := i*2.4+r
				var tuft := ground+up*.62+(x*cos(a)+up*sin(a))*(.13+.54*r)+z*.16*sin(3.*a)
				_line(tuft,tuft+up*.075+x*.07*cos(a),.069*jump*fade,accent if i%3 else primary)
		"deer":
			# Twin antler tracks sweep upward and toss leaves.
			actor._model.rotation.x = .18*sin(PI*p)-.19*travel*fade
			actor._model.position.z = maxf(.18,length_m-.83)*travel*fade
			for side in [-1.,1.]:
				var last := Vector3.ZERO
				for i in 11:
					var f := maxf(0.,travel-(10-i)*.062)
					var tip := ground+x*float(side)*(.24+.14*f)+up*(.37+1.12*f)-z*.43*pow(2.*f-1.,2.)
					if i: _line(last,tip,.004*i*fade,accent)
					last = tip
			for i in 10:
				var leaf := ground+up*(1.17+.55*sin(PI*r)) + _rad(i*2.4)*(.3+r*.78)
				_line(leaf,leaf+_rad(i+7.*r)*.14,.056*travel*fade,primary)
		"peacock":
			# Fan flashes outward before a narrow forward peck.
			actor._model.rotation.y = .32*sin(PI*p)
			actor._model.position.z = maxf(.11,length_m-.49)*travel*fade
			for i in 13:
				var a := (i-6)*.19
				var ray := x*sin(a)+up*cos(a)
				var eye := (up*.51-z*.38+ray*1.04).lerp(ground+up*.78+ray*(.14+.7*r),travel)
				_line(eye,eye-ray*.16-z*.22*travel,.039*fade,primary)
				_line(eye,eye+ray*.064,.069*fade,accent)
		"wolf":
			# Low stalking lunge, then two rows of snapping fangs.
			var snap := smoothstep(.56,1.,p)
			actor._model.position = z*(maxf(.1,length_m-.72)*snap-.17*sin(PI*p))*fade+up*(.21*sin(PI*snap)-.11*sin(PI*p))
			actor._model.rotation.z = (.15*sin(PI*p)-.14*snap)*fade
			for i in 7:
				var center := ground+up*.7+x*(i-3)*.116-z*absf(i-3)*.06
				for side in [-1.,1.]:
					var tooth := center+up*float(side)*(.39-.34*snap)+x*r*(i-3)*.11
					_line(tooth,tooth+up*float(side)*(.13+.09*(i%2))-z*.12,.052*travel*fade,primary if i%2 else accent)
		"piglet":
			var rush := smoothstep(.44,1.,p)
			actor._model.position = z*(maxf(.08,length_m-.56)*rush-.16*sin(PI*p))*fade
			actor._model.rotation.x = (.22*sin(PI*p)-.15*rush)*fade
			for i in 10:
				var skid: Vector3 = actor._model.position+x*(.23+.045*(i%5))*(-1. if i%2 else 1.)+up*(.07+.04*(i%4))
				_line(skid,skid-z*(.12+.48*rush),.032*fade,primary if i%3 else accent)
		"mole":
			var dig := sin(PI*p)
			actor._model.position = -up*.46*dig+z*maxf(0.,length_m-.58)*travel*fade
			actor._model.rotation.x = (.52*dig-.38*travel)*fade
			for i in 19:
				var lift := (i%6+3)*.12
				var dirt := ground+_rad(i*2.4)*(.16+.65*r)+up*lift*(.32*travel+sin(PI*r))
				_line(dirt,dirt+up*.13+_rad(i)*.08,.085*fade,primary if i%4 else accent)
		"elephant_calf":
			actor._model.rotation.x = (.16*sin(PI*p)-.13*travel)*fade
			for i in 16:
				var f := travel*(.45+.55*i/15.)
				var drop := up*(.55+.58*sin(PI*f)+.18*sin(i*3.)-.38*r)+z*lerpf(.72,length_m,f)+x*(i%5-2)*(.05+.18*r)
				_line(drop,drop+up*.06+z*.09,.046*fade,accent if i%2 else primary)
		"mama_elephant":
			actor._model.rotation.y = (.29*sin(PI*p)-.23*travel)*fade
			for i in 18:
				var a := lerpf(-.85,.85,travel)-i*.044
				var tip := (z*cos(a)+x*sin(a))*maxf(1.6,length_m)+up*(.81+.28*a*a)
				_line(tip,tip+(z*sin(a)-x*cos(a))*.13,.066*fade*(1.-i/19.),accent if i<5 else primary)
		"papa_elephant":
			var rear := sin(PI*p)
			actor._model.rotation.x = -.24*rear
			actor._model.position.y = .29*rear
			for i in 24:
				var spoke := _rad(i*TAU/24.)
				var base := ground+spoke*(.24+1.48*r)
				_line(base,base+spoke*.23+up*(.09+.39*sin(PI*r)),.086*fade*travel,primary if i%3 else accent)
		"bee":
			# Hover back, flip the abdomen toward the victim and sting.
			var thrust := smoothstep(.5,1.,p)*fade
			var lift := sin(PI*p)*.28
			var body: Vector3 = up*(actor.foot_offset+lift)+z*((length_m-.38)*thrust-.18*sin(PI*p))
			actor._model.position = body
			actor._model.rotation.y = PI*smoothstep(.15,.83,p)*(1.-smoothstep(.05,.95,r))
			var tip := body+up*.22+z*.37*thrust
			_line(tip,tip+z*.33*thrust,.055*thrust,accent)
			for i in 12:
				var a := i*TAU/12.+p*2.
				var mote := tip-z*(i*.07*thrust)+(.12+.26*r)*(up*sin(a)+x*cos(a))
				_line(mote,mote-z*(.04+thrust*.22),.027*fade,primary if i%2 else accent)
		"bear":
			# Broad diagonal rake, with three distinct claw trails.
			var sweep := smoothstep(.43,1.,p)
			actor._model.rotation.y = (.45*sin(PI*p)-.37*sweep)*fade
			actor._model.position.z = maxf(0.,length_m-1.15)*sweep*fade
			for claw in 3:
				var last := Vector3.ZERO
				for j in 10:
					var f := maxf(0.,sweep-(9-j)*.066)
					var point := dest+x*(.8-1.6*f)+up*(.68-.98*f-claw*.115)-z*(.41*pow(2*f-1,2))
					if j>0:
						_line(last,point,.044*fade*j/9.,accent if j>6 else primary)
					last = point
		"bear_cub":
			# A short two-paw hop and a fan of kicked-up dirt.
			var hop := smoothstep(.31,1.,p)
			actor._model.position = up*(.38*sin(PI*hop)-.07*sin(PI*p))+z*maxf(0.,length_m-.52)*hop*fade
			actor._model.rotation.x = (-.26*sin(PI*hop)+.12*hop)*fade
			for i in 14:
				var side := -1. if i%2 else 1.
				var dust := ground+x*side*(.14+.66*r)+up*sin(PI*r)*(.12+.06*(i%5))+z*(i%7-3)*.07
				_line(dust,dust+x*side*.12+up*.06,.047*hop*fade,primary if i%3 else accent)
