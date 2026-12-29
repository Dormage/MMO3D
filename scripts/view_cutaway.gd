extends Node
## A small, depth-clipped second view reveals the player through foreground
## scenery. Buildings, trim and vegetation keep their materials and shadows.
# Solid house shells can cross the near plane and leave a wall inside the
# reveal. Keep these on the main camera only. Walkable decks and gates stay
# in both views so the floor below the player is always present.
const SHELL_LAYER := 1 << 19
const PATCH_LAYER := 1 << 18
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

func _process(_delta: float) -> void:
	if not is_instance_valid(camera) or not is_instance_valid(player):
		return
	var anchor := player.global_position + Vector3.UP*1.04
	var transform := camera.get_camera_transform()
	var local := transform.affine_inverse()*anchor
	var distance := -local.z
	if controller.free_cam or controller._free_return>0 or not camera.current or distance<2.0 or not camera.is_position_in_frustum(anchor):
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
	var near_plane := distance-CLEARANCE
	var ratio := near_plane/distance
	var pixels := SPAN*viewport_size.y/(2.0*distance*tan(deg_to_rad(camera.fov)*.5))
	slice.global_transform = transform
	slice.set_frustum(SPAN*ratio,Vector2(local.x,local.y)*ratio,near_plane,distance+5.0)
	blend.set_shader_parameter("center",center)
	blend.set_shader_parameter("extent",Vector2.ONE*pixels/viewport_size)
	blend.set_shader_parameter("cut_depth",near_plane)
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
