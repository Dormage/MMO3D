extends Node
## Cull individual structures directly. Keep the small
## depth cutaway for foliage and other scenery without collision.
const LAYER := 1 << 19
const BATCH_LAYER := 1 << 17
const PATCH_LAYER := 1 << 18
const SPAN := 4.8
const CUT := preload("res://shaders/view_cutaway.gdshader")
var view: SubViewport
var slice: Camera3D
var patch: MeshInstance3D
var blend: ShaderMaterial
var camera: Camera3D
var player: Node3D
var controller: Node3D
var original_mask: int

func setup(game: Node3D, eye: Camera3D, hero: Node3D) -> void:
	controller = game
	camera = eye
	player = hero
	process_priority = 90
	view = SubViewport.new()
	view.size = Vector2i(192,192)
	view.gui_disable_input = true
	view.render_target_update_mode = SubViewport.UPDATE_DISABLED
	view.positional_shadow_atlas_size = 0
	add_child(view)
	slice = Camera3D.new()
	original_mask = camera.cull_mask
	slice.cull_mask = original_mask & ~(LAYER | PATCH_LAYER | BATCH_LAYER)
	view.add_child(slice)
	slice.current = true
	camera.cull_mask = (original_mask | PATCH_LAYER | BATCH_LAYER) & ~LAYER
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
	if controller.free_cam or controller._free_return>0 or not camera.current:
		_clear()
		patch.hide()
		view.render_target_update_mode = SubViewport.UPDATE_DISABLED
		return
	var anchor := player.global_position + Vector3.UP*1.04
	var transform := camera.get_camera_transform()
	var local := transform.affine_inverse()*anchor
	var distance := -local.z
	if distance<2.0 or not camera.is_position_in_frustum(anchor):
		_clear()
		patch.hide()
		view.render_target_update_mode = SubViewport.UPDATE_DISABLED
		return
	var viewport_size := camera.get_viewport().get_visible_rect().size
	var center := camera.unproject_position(anchor)/viewport_size
	var near_plane := distance-1.15
	cutoff = near_plane
	scan_in -= _delta
	if scan_in <= 0.0:
		_scan(anchor, transform, distance)
		scan_in = .06
	slice.global_transform = transform
	var wide := merged
	blend.set_shader_parameter("wide",wide)
	if wide:
		var scale_factor := minf(1.0, 900.0/viewport_size.y)
		view.size = Vector2i((viewport_size*scale_factor).round())
		slice.set_perspective(camera.fov,camera.near,camera.far)
	else:
		view.size = Vector2i(192,192)
		var ratio := near_plane/distance
		var pixels := SPAN*viewport_size.y/(2.0*distance*tan(deg_to_rad(camera.fov)*.5))
		slice.set_frustum(SPAN*ratio,Vector2(local.x,local.y)*ratio,near_plane,distance+5.0)
		blend.set_shader_parameter("center",center)
		blend.set_shader_parameter("extent",Vector2.ONE*pixels/viewport_size)
	blend.set_shader_parameter("cut_depth",near_plane)
	blend.set_shader_parameter("strength",.96)
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	patch.visible = not wide

# Whole objects leave the main camera. A joined mesh can contain a whole
# street, so overlay its visible foreground surfaces only, in screen space.
var faded := {}
var scan_in := 0.0
var cutoff := 0.0
var merged := false

func _fade(mesh: MeshInstance3D, batch: bool) -> void:
	var parts := [mesh]
	parts.append_array(mesh.get_meta(&"obstruction_trim", []))
	var saved := {}
	for part in parts:
		if not is_instance_valid(part):
			continue
		saved[part] = [part.layers, part.material_overlay]
		part.layers = BATCH_LAYER if batch else LAYER
		if batch:
			part.material_overlay = blend
	faded[mesh] = {"parts":saved, "batch":batch, "misses":0}

func _restore(mesh: MeshInstance3D) -> void:
	var parts: Dictionary = faded[mesh].parts
	for part in parts:
		if is_instance_valid(part):
			part.layers = parts[part][0]
			if part.material_overlay == blend:
				part.material_overlay = parts[part][1]
	faded.erase(mesh)

func _clear() -> void:
	for mesh in faded.keys():
		_restore(mesh)
	merged = false
	scan_in = 0.0

func _exit_tree() -> void:
	_clear()
	if is_instance_valid(camera):
		camera.cull_mask = original_mask

func _source(hit: Dictionary) -> MeshInstance3D:
	var body: Object = hit.collider
	if body is StaticBody3D and body.has_meta(&"obstruction_mesh"):
		var source := body.get_meta(&"obstruction_mesh") as MeshInstance3D
		if is_instance_valid(source) and source.has_meta(&"obstruction_resolver"):
			return source.get_meta(&"obstruction_resolver").call(hit.position)
		return source
	return null

func _scan(anchor: Vector3, eye: Transform3D, distance: float) -> void:
	var space := player.get_world_3d().direct_space_state
	var ray := PhysicsRayQueryParameters3D.create(eye.origin, anchor, 2)
	var seen := {}
	# Sample the centre and two rings. Collect successive walls along each ray.
	for i in 17:
		var offset := Vector2.from_angle(i*PI/4.0) * (0.0 if i==0 else (1.0 if i<=8 else 2.12))
		ray.to = eye.origin.lerp(anchor + eye.basis.x*offset.x + eye.basis.y*offset.y, cutoff/distance)
		var excluded: Array[RID] = [controller.player.get_rid()]
		for step in 6:
			ray.exclude = excluded
			var hit := space.intersect_ray(ray)
			if hit.is_empty():
				break
			excluded.append(hit.rid)
			var mesh := _source(hit)
			if mesh == null or hit.position.y < player.global_position.y+.65 or not mesh.is_visible_in_tree():
				continue
			seen[mesh] = true
			if not faded.has(mesh):
				var bounds: AABB = mesh.global_transform * mesh.get_aabb()
				_fade(mesh,maxf(bounds.size.x,bounds.size.z)>30.0)
			faded[mesh].misses = 0
	merged = false
	for mesh in faded.keys():
		if not seen.has(mesh):
			faded[mesh].misses += 1
			if not is_instance_valid(mesh) or faded[mesh].misses >= 2:
				_restore(mesh)
				continue
		merged = merged or faded[mesh].batch

func pick(ray: PhysicsRayQueryParameters3D) -> Dictionary:
	var space := player.get_world_3d().direct_space_state
	var original := ray.exclude
	var excluded := original.duplicate()
	var hit := space.intersect_ray(ray)
	while not hit.is_empty() and not faded.is_empty():
		var mesh := _source(hit)
		if mesh == null or not faded.has(mesh):
			break
		# Match the depth gate for region-wide batches. Keep distant streets selectable.
		if faded[mesh].batch and -(camera.get_camera_transform().affine_inverse()*hit.position).z >= cutoff:
			break
		excluded.append(hit.rid)
		ray.exclude = excluded
		hit = space.intersect_ray(ray)
	ray.exclude = original
	return hit
