extends Node3D
## Region-owned scenery and audio. No global environment or bus overrides.
var homes := preload("res://scripts/sky_gardens.gd").HOMES
const THEMES := {
	"prismarch": [Color("c4a0ff"),Color("e587fb"),preload("res://assets/worlds/island/prism_chimes.ogg")],
	"azure_dragon": [Color("93eaff"),Color("51dcb0"),preload("res://assets/worlds/island/dragon_spring.ogg")],
	"eclipse_seraph": [Color("ffcea1"),Color("fe682c"),preload("res://assets/worlds/island/eclipse_choir.ogg")]
}
var tracks := {}
var wind: AudioStreamPlayer
var player: Node3D
var rng := RandomNumberGenerator.new()

func _ready() -> void:
	name = "IslandAtmosphere"
	var current := preload("res://scripts/azure_aftershock.gd").new()
	add_child(current)
	current.survey(get_parent().get_node("RegionWorld"))
	# Both discharges share one terrain survey and one tree pass.
	var prism := preload("res://scripts/azure_aftershock.gd").new()
	prism.violet = true
	prism.terrain = current.terrain
	prism.trees = current.trees
	prism.bark = current.bark
	prism.coating = current.coating
	add_child(prism)
	var pines: bool = get_parent().region_id == "pines"
	if pines:
		homes = preload("res://scripts/island_sanctums.gd").HOMES
	else:
		add_child(preload("res://scripts/sky_crystals.gd").new())
	rng.seed = 638
	_vapor(Vector3(0,-14 if pines else -33,0),340 if pines else 730,Color.WHITE,true)
	wind = _track(preload("res://assets/worlds/island/highwind.ogg"))
	for key in THEMES:
		var theme: Array = THEMES[key]
		var home: Vector3 = homes[key]
		_vapor(home+Vector3.UP*0.52,21,theme[0])
		_leaves(home,theme[1])
		tracks[key] = _track(theme[2])
	for p in [Vector3(-35,0,-10),Vector3(-9,0,28),Vector3(-36,0,15)]:
		_vapor(p+Vector3.UP*0.36,17,Color("c2edff"))
	for p in [Vector3(-4,0,-3),Vector3(-28,0,0),Vector3(10,0,-21),Vector3(9,0,23)]:
		_leaves(p,Color("acd353"))

func _vapor(center: Vector3, width: float, color: Color, cloud := false) -> void:
	var plane := PlaneMesh.new()
	plane.size = Vector2.ONE*width
	if not cloud:
		plane.subdivide_width = 10
		plane.subdivide_depth = 10
	var mat := ShaderMaterial.new()
	if cloud and get_parent().region_id == "island":
		mat.shader = preload("res://shaders/aerie_clouds.gdshader")
		mat.set_shader_parameter("billows",preload("res://assets/worlds/island/aerie_cloud.png"))
	else:
		mat.shader = preload("res://shaders/island_vapor.gdshader")
		mat.set_shader_parameter("cloud",cloud)
		mat.set_shader_parameter("tint",color)
	mat.set_shader_parameter("vapor",preload("res://assets/worlds/island/vapor.png"))
	mat.render_priority = -4 if cloud else 1
	plane.material = mat
	var patch := MeshInstance3D.new()
	if cloud:
		patch.name = "CloudSea"
	patch.mesh = plane
	patch.position = center
	patch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if not cloud:
		patch.visibility_range_end = 46
		if get_parent().region_id == "island":
			patch.add_to_group(&"aerie_extra")
	patch.extra_cull_margin = 0.4
	add_child(patch)

func _leaves(center: Vector3, color: Color) -> void:
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in [0,1,2,2,3,0]:
		surface.add_vertex([Vector3(-0.15,0,0),Vector3(-0.02,0,0.07),
			Vector3(0.18,0,0),Vector3(-0.02,0,-0.07)][i])
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/island_leaves.gdshader")
	mat.set_shader_parameter("tint",color)
	surface.set_material(mat)
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.use_custom_data = true
	batch.mesh = surface.commit()
	batch.instance_count = 45
	for i in batch.instance_count:
		var pos := Vector3(rng.randf_range(-12,5),0,rng.randf_range(-8,8))
		batch.set_instance_transform(i,Transform3D(Basis.IDENTITY,pos))
		batch.set_instance_custom_data(i,Color(rng.randf(),rng.randf(),rng.randf(),1))
	batch.custom_aabb = AABB(Vector3(-14,-1,-11),Vector3(28,8,22))
	var grove := MultiMeshInstance3D.new()
	grove.multimesh = batch
	grove.position = center
	grove.visibility_range_end = 36
	grove.visibility_range_end_margin = 3
	grove.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(grove)

func _track(stream: AudioStream) -> AudioStreamPlayer:
	var sound := AudioStreamPlayer.new()
	sound.bus = &"Ambient"
	sound.stream = stream
	sound.volume_linear = 0.0
	add_child(sound)
	return sound

func _fade(sound: AudioStreamPlayer, gain: float, delta: float) -> void:
	if gain > 0.001 and not sound.playing:
		sound.play()
	if not sound.playing:
		return
	sound.volume_linear = lerpf(sound.volume_linear,gain,1.0-exp(-delta*2.6))
	if gain <= 0.001 and sound.volume_linear < 0.001:
		sound.stop()

func _process(delta: float) -> void:
	if not is_instance_valid(player):
		if get_tree().current_scene:
			player = get_tree().current_scene.get_node_or_null("Player")
		if not player:
			return
	var strongest := 0.0
	for key in THEMES:
		var d := player.global_position.distance_to(homes[key])
		var weight := 1.0-smoothstep(7.0,23.0,d)
		strongest = maxf(strongest,weight)
		_fade(tracks[key],weight*0.27,delta)
	_fade(wind,0.19-0.11*strongest,delta)

