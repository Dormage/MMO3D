extends Node
## A small, depth-clipped second view reveals the player through foreground
## scenery. Buildings, trim and vegetation keep their materials and shadows.
# Solid house shells can cross the near plane and leave a wall inside the
# reveal. Keep these on the main camera only. Walkable decks and gates stay
# in both views so the floor below the player is always present.
const SHELL_LAYER := 1 << 19
const PATCH_LAYER := 1 << 18
const HERO_LAYER := 1 << 17
var silhouette: SubViewport
var hero_camera: Camera3D
const NPC_GROUP := preload("res://scripts/townsfolk.gd").CUTAWAY_GROUP
# Match the fixed uniform storage in view_cutaway.gdshader.
const MAX_SPEAKERS := 64
var speakers := PackedVector4Array()
const SPAN := 5.2
const CLEARANCE := 1.15
const CUT := preload("res://shaders/view_cutaway.gdshader")
var view: SubViewport
var slice: Camera3D
var patch: MeshInstance3D
var blend: ShaderMaterial
var camera: Camera3D
var player: Node3D
var controller: Node3D
var original_mask: int
var _environment: Environment

func setup(game: Node3D, eye: Camera3D, hero: Node3D) -> void:
	speakers.resize(MAX_SPEAKERS)
	controller = game
	camera = eye
	player = hero
	process_priority = 90
	view = SubViewport.new()
	view.size = Vector2i(256,256)
	view.gui_disable_input = true
	view.render_target_update_mode = SubViewport.UPDATE_DISABLED
	view.positional_shadow_atlas_size = 0
	add_child(view)
	slice = Camera3D.new()
	original_mask = camera.cull_mask
	slice.cull_mask = original_mask & ~(PATCH_LAYER | SHELL_LAYER)
	view.add_child(slice)
	slice.current = true
	camera.cull_mask = original_mask | PATCH_LAYER | SHELL_LAYER
	patch = MeshInstance3D.new()
	patch.mesh = QuadMesh.new()
	patch.layers = PATCH_LAYER
	patch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	patch.extra_cull_margin = 100.0
	patch.position.z = -1
	blend = ShaderMaterial.new()
	blend.shader = CUT
	blend.render_priority = 100
	blend.set_shader_parameter("revealed",view.get_texture())
	patch.material_override = blend
	patch.hide()
	camera.add_child(patch)

# Render just the local character into a transparent mask. The regular
# cutaway also contains scenery and other players, so its alpha cannot
# distinguish the hero from the background.
func _setup_silhouette() -> void:
	silhouette = SubViewport.new()
	silhouette.size = view.size * 2
	silhouette.msaa_3d = Viewport.MSAA_2X
	silhouette.transparent_bg = true
	silhouette.gui_disable_input = true
	silhouette.positional_shadow_atlas_size = 0
	add_child(silhouette)
	hero_camera = Camera3D.new()
	hero_camera.cull_mask = HERO_LAYER
	hero_camera.environment = Environment.new()
	silhouette.add_child(hero_camera)
	hero_camera.current = true
	# Only the skinned body belongs in the outline. Equipment, particles
	# and weapon trails can extend well beyond the player's silhouette.
	var body: MeshInstance3D = player._sk.get_node("Body")
	body.layers |= HERO_LAYER
	blend.set_shader_parameter("hero_mask",silhouette.get_texture())

func _process(_delta: float) -> void:
	if not is_instance_valid(camera) or not is_instance_valid(player):
		return
	var anchor := player.global_position + Vector3.UP*1.04
	var transform := camera.get_camera_transform()
	var local := transform.affine_inverse()*anchor
	var distance := -local.z
	if controller.free_cam or controller._free_return>0 or not camera.current or distance<2.0 or not camera.is_position_in_frustum(anchor):
		if silhouette:
			silhouette.render_target_update_mode = SubViewport.UPDATE_DISABLED
		patch.hide()
		view.render_target_update_mode = SubViewport.UPDATE_DISABLED
		return

	# The main camera tonemaps the composite. Applying exposure twice made
	# the player nearly black under the roofs in the Bazaar.
	var env := camera.environment if camera.environment else camera.get_world_3d().environment
	if env != _environment:
		_environment = env
		slice.environment = env.duplicate() if env else null
		if slice.environment:
			slice.environment.tonemap_mode = Environment.TONE_MAPPER_LINEAR
			slice.environment.tonemap_exposure = 1.
			slice.environment.adjustment_enabled = false
			slice.environment.glow_enabled = false

	# Keep the frustum aligned with the actual hero during camera lag and shake.
	var viewport_size := camera.get_viewport().get_visible_rect().size
	var center := camera.unproject_position(anchor)/viewport_size
	# Keep both characters in the revealed view if a roof is in front
	# of them. Limit the extra pass to nearby, overlapping sight lines.
	var clearance := CLEARANCE
	var count := 0
	var overlap := false
	var world_to_view := transform.basis.inverse()
	for npc: Node3D in get_tree().get_nodes_in_group(NPC_GROUP):
		if not npc.is_visible_in_tree() or npc.is_queued_for_deletion() or npc.get_world_3d() != camera.get_world_3d():
			continue
		var p := npc.global_position
		var gap := player.global_position.distance_squared_to(p)
		if gap >= 36.0:
			continue
		var offset := world_to_view * (p - anchor + Vector3.UP)
		if offset.z < 0.0 or absf(offset.x) > 3.8 or absf(offset.y) > 4.2:
			continue
		# Union all blockers. A closer bystander must never cancel a
		# farther NPC's overlap or pull the near plane through them.
		var weight := 1.0 - smoothstep(.72,1.45,absf(offset.x))
		weight *= 1.0 - smoothstep(1.25,2.1,absf(offset.y))
		weight *= 1.0 - smoothstep(4.0,6.0,sqrt(gap))
		clearance = maxf(clearance,lerpf(CLEARANCE,offset.z + 1.1,weight))
		overlap = overlap or (absf(offset.x) <= 1.45 and absf(offset.y) <= 2.1)
		if count < MAX_SPEAKERS:
			speakers[count] = Vector4(p.x,p.y,p.z,npc.get_meta("cutaway_radius",.85))
			count += 1
	var near_plane := maxf(camera.near, distance-clearance)
	var ratio := near_plane/distance
	var pixels := SPAN*viewport_size.y/(2.0*distance*tan(deg_to_rad(camera.fov)*.5))
	slice.global_transform = transform
	slice.set_frustum(SPAN*ratio,Vector2(local.x,local.y)*ratio,near_plane,distance+5.0)
	blend.set_shader_parameter("center",center)
	blend.set_shader_parameter("extent",Vector2.ONE*pixels/viewport_size)
	blend.set_shader_parameter("cut_depth",near_plane)
	blend.set_shader_parameter("hero_depth",distance)
	blend.set_shader_parameter("overlap",overlap)
	if overlap:
		if not silhouette:
			_setup_silhouette()
		hero_camera.global_transform = transform
		hero_camera.set_frustum(slice.size,slice.frustum_offset,near_plane,distance+5.0)
		silhouette.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		blend.set_shader_parameter("outline_step",clampf(1.65/pixels,1.0/silhouette.size.x,.025))
	elif silhouette:
		silhouette.render_target_update_mode = SubViewport.UPDATE_DISABLED
	blend.set_shader_parameter("speaker_count",count)
	if count > 0:
		blend.set_shader_parameter("speakers",speakers)
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	patch.show()

func _exit_tree() -> void:
	if is_instance_valid(camera):
		camera.cull_mask = original_mask
		if is_instance_valid(patch):
			patch.queue_free()

func pick(ray: PhysicsRayQueryParameters3D) -> Dictionary:
	var space := player.get_world_3d().direct_space_state
	var hit := space.intersect_ray(ray)
	if hit.is_empty() or not patch.visible or not hit.collider.has_meta(&"obstruction_mesh"):
		return hit
	# Only see through scenery where the reveal dominates the foreground.
	# Start the second query at the slice so a distant part of the very same
	# joined city mesh can still take a click.
	var inverse := slice.global_transform.affine_inverse()
	var local: Vector3 = inverse*hit.position
	if -local.z >= slice.near or local.z >= 0.:
		return hit
	var projected := Vector2(local.x,local.y)*(slice.near/-local.z)
	if projected.distance_to(slice.frustum_offset) > slice.size*.375:
		return hit
	var start := ray.from
	var depth := -(inverse*start).z
	var end_depth := -(inverse*ray.to).z
	if end_depth <= slice.near:
		return {}
	ray.from = start.lerp(ray.to,(slice.near-depth)/(end_depth-depth))
	hit = space.intersect_ray(ray)
	ray.from = start
	return hit
