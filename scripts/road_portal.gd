extends Node3D
## Road gates share a double-sided carved frame and a spinning veil. Terrain
## fitting affects only the presentation and pick proxy, never travel coordinates.
const Frame := preload("res://scripts/road_portal_frame.gd")
const CLICK_LAYER := 16
const PALETTE := {
	"town": ["a99882","69eacb"],
	"pines": ["827d71","89ead1"],
	"graveyard": ["675d73","bc94ff"],
	"desert": ["d8a775","34e0ed"],
	"sobioor": ["705157","ffa269"],
	"ruins2": ["96836f","82ddfb"],
	"wetlands": ["6b796b","81f1ba"],
	"island": ["c7c1bd","66cdff"],
	"cave2": ["514269","dc90ff"],
}

static var _frame: ArrayMesh
static var _disc: ArrayMesh
var portal_id := ""
var link_id := ""
var target := ""
var target_name := ""
var site := Vector3.ZERO
var approach := Vector3.ZERO
var arrival := Vector3.INF
var body: StaticBody3D
var label: Label3D
var visual: Node3D

func _ready() -> void:
	if not _frame:
		var builder := Frame.new()
		_frame = builder.frame()
		_disc = builder.disc()
	var palette: Array = PALETTE.get(RegionState.current_id(),["837a90","b88aff"])
	var jewel := Color(palette[1])
	visual = Node3D.new()
	visual.name = "Visual"
	add_child(visual)

	var stone := ShaderMaterial.new()
	stone.shader = preload("res://shaders/road_portal_frame.gdshader")
	stone.set_shader_parameter("masonry",preload("res://assets/worlds/graveyard/textures/rock_granite_light.png"))
	stone.set_shader_parameter("stone",Color(palette[0]))
	stone.set_shader_parameter("jewel",jewel)
	var frame := MeshInstance3D.new()
	frame.name = "portal"
	frame.mesh = _frame
	frame.material_override = stone
	visual.add_child(frame)

	var veil := ShaderMaterial.new()
	veil.shader = preload("res://shaders/dragon_lair_portal.gdshader")
	veil.set_shader_parameter("portal_texture",preload("res://assets/worlds/dragon_lair/dragon_lair_lair_portal.png"))
	veil.set_shader_parameter("tint",jewel.lerp(Color.WHITE,.43))
	var surface := MeshInstance3D.new()
	surface.name = "surface"
	surface.mesh = _disc
	surface.position = Frame.CENTER
	surface.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	surface.material_override = veil
	visual.add_child(surface)
	if DisplayServer.get_name() != "headless":
		_add_sparks(jewel)

	body = StaticBody3D.new()
	body.name = "ClickProxy"
	body.collision_layer = CLICK_LAYER
	body.collision_mask = 0
	body.set_meta("road_portal", self)
	add_child(body)
	var hit := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = Vector3(3.6, 3.6, 0.9)
	hit.shape = shape
	hit.position = Frame.CENTER
	body.add_child(hit)

	label = Label3D.new()
	label.name = "RoadLabel"
	label.position = Vector3(0, 4.85, 0)
	label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	label.no_depth_test = true
	label.font_size = 40
	label.pixel_size = 0.008
	label.outline_size = 10
	label.outline_modulate = Color(0.05, 0.03, 0.09, 0.9)
	label.modulate = Color(0.86, 0.76, 1.0)
	label.text = ""
	visual.add_child(label)

	var light := OmniLight3D.new()
	light.name = "PortalGlow"
	light.position = Vector3(0, 1.5, 0)
	light.light_color = jewel
	light.light_energy = 0.66
	light.omni_range = 5.5
	light.shadow_enabled = false
	visual.add_child(light)


func _add_sparks(tint: Color) -> void:
	var dust := ShaderMaterial.new()
	dust.shader = preload("res://shaders/sanctum_motes.gdshader")
	dust.set_shader_parameter("tint",tint)
	dust.set_shader_parameter("style",1.)
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE*.62
	quad.material = dust
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.use_custom_data = true
	batch.mesh = quad
	batch.instance_count = 28
	for i in batch.instance_count:
		batch.set_instance_transform(i,Transform3D(Basis.IDENTITY,Vector3.UP*.4))
		batch.set_instance_custom_data(i,Color(i/28.,fmod(i*.618,1.),fmod(i*.413,1.)))
	batch.custom_aabb = AABB(Vector3(-2.2,0,-1.4),Vector3(4.4,4.,2.8))
	var sparks := MultiMeshInstance3D.new()
	sparks.multimesh = batch
	sparks.visibility_range_end = 35
	sparks.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	visual.add_child(sparks)

# Wait until the map bodies and the final yaw are in the physics space. A
# level foundation sinks into the uphill side and extends down on the low side.
func _physics_process(_delta: float) -> void:
	set_physics_process(false)
	var space := get_world_3d().direct_space_state
	var floor_y := -INF
	# Sample the elliptical rim as well as the road centre. On a stair the
	# uphill lip can be a whole tread above the centre of the portal.
	for i in 17:
		var angle := TAU*i/16
		var p := global_position if i == 16 else to_global(Vector3(2*cos(angle),0,sin(angle)))
		var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(p+Vector3.UP*1.35,p-Vector3.UP*2.5,1))
		if not hit.is_empty():
			floor_y = maxf(floor_y,hit.position.y - global_position.y)
	if not is_finite(floor_y):
		return
	visual.position.y = floor_y-.09
	body.position.y = visual.position.y

func configure(id: String, link: String, to_region: String, to_name: String,
		portal_site: Vector3, portal_approach: Vector3, portal_arrival: Vector3) -> void:
	portal_id = id
	link_id = link
	target = to_region
	target_name = to_name
	site = portal_site
	approach = portal_approach
	arrival = portal_arrival
	if label != null:
		label.text = "Road to " + to_name
