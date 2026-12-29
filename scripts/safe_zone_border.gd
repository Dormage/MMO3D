extends MeshInstance3D
## A glowing edge around the safe ground of this map: the zones drawn in the
## admin panel and the rings around portals. The server decides what is safe.

const STEP := .5
const HEIGHT := 1.5
const BUDGET := 3000 # Microseconds of work in one frame.
const BAND := .7
const TINT := Color("5dffc0")
const SHADER := "shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled;
uniform vec4 tint : source_color;
void fragment() {
	// Below zero is the band on the ground, above it the low curtain of light.
	float pulse = .85 + .15 * sin(TIME * 1.6 + UV.x * .9);
	float band = pow(1. + min(UV.y, 0.), 2.2) * .8;
	float wall = pow(1. - max(UV.y, 0.), 2.) * .5;
	ALBEDO = tint.rgb;
	ALPHA = (UV.y < 0. ? band : wall) * pulse;
}"
static var _shader: Shader
var _shown := {}

func _init() -> void:
	top_level = true
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if _shader == null:
		_shader = Shader.new()
		_shader.code = SHADER
	var paint := ShaderMaterial.new()
	paint.shader = _shader
	paint.set_shader_parameter("tint",TINT)
	material_override = paint
	hide()

## `area` comes from Wire.safe_zones. `near` is a point on the ground of this map.
func present(area: Dictionary, near: Vector3) -> void:
	show()
	if is_same(area,_shown):
		return
	# After an edit the old border stays until the new one is ready.
	if _shown.get("region") != area.region:
		mesh = null
	_shown = area
	global_transform = Transform3D.IDENTITY
	_build(area,near)

## Closed lines around every zone, and for each piece whether it is an outer
## edge. Pieces inside another zone are no border.
static func outlines(area: Dictionary) -> Array:
	var shapes: Array[PackedVector2Array] = []
	for zone: PackedVector2Array in area.zones:
		var line := PackedVector2Array()
		for i in zone.size():
			var a := zone[i]
			var b := zone[(i+1)%zone.size()]
			var pieces := maxi(1,ceili(a.distance_to(b)/STEP))
			for n in pieces:
				line.append(a.lerp(b,float(n)/pieces))
		shapes.append(line)
	var corners := maxi(12,ceili(TAU*area.radius/STEP*1.5))
	for ring: Vector2 in area.rings:
		var line := PackedVector2Array()
		for n in corners:
			line.append(ring+Vector2.from_angle(n*TAU/corners)*area.radius)
		shapes.append(line)
	var result := []
	for index in shapes.size():
		var line := shapes[index]
		var outer := []
		for i in line.size():
			var middle := (line[i]+line[(i+1)%line.size()])*.5
			outer.append(not _covered(area,middle,index))
		result.append({"line":line,"outer":outer})
	return result

static func contains(area: Dictionary, point: Vector2) -> bool:
	return _covered(area,point,-1)

static func _covered(area: Dictionary, point: Vector2, own: int) -> bool:
	for i in area.zones.size():
		if i != own and Geometry2D.is_point_in_polygon(point,area.zones[i]):
			return true
	for i in area.rings.size():
		# Two rings at the same spot are one ring.
		if i+area.zones.size() < own and area.rings[i].distance_to(area.rings[own-area.zones.size()]) < .05:
			return true
		# Only inset the outline test, never a player's position.
		var radius: float = area.radius if own < 0 else area.radius-.05
		if i+area.zones.size() != own and point.distance_to(area.rings[i]) <= radius:
			return true
	return false

## Lay the border on the ground, a little in every frame.
func _build(area: Dictionary, near: Vector3) -> void:
	var lines := outlines(area)
	var started := Time.get_ticks_usec()
	var space := get_world_3d().direct_space_state
	var ground := get_world_3d().navigation_map
	var query := PhysicsRayQueryParameters3D.new()
	query.collision_mask = 1 # terrain only
	var vertices := PackedVector3Array()
	var uvs := PackedVector2Array()
	var indices := PackedInt32Array()
	for shape: Dictionary in lines:
		var line: PackedVector2Array = shape.line
		var inward := -1. if Geometry2D.is_polygon_clockwise(line) else 1.
		var count := line.size()
		var feet := PackedVector3Array()
		var walkable := []
		var last := near.y
		for at in line:
			if Time.get_ticks_usec()-started > BUDGET:
				await get_tree().physics_frame
				if not is_same(area,_shown):
					return
				started = Time.get_ticks_usec()
			# The walkable ground near the last height, not a roof above it.
			var spot := NavigationServer3D.map_get_closest_point(ground,Vector3(at.x,last,at.y))
			var close := Vector2(spot.x,spot.z).distance_to(at) < 2.
			if close:
				last = spot.y
			query.from = Vector3(at.x,last+2.5,at.y)
			query.to = query.from+Vector3.DOWN*8.
			var hit := space.intersect_ray(query)
			feet.append(Vector3(at.x,(hit.position.y if hit else last)+.07,at.y))
			walkable.append(close)
		for i in count:
			var next := (i+1)%count
			# Nobody can cross the edge inside a wall or off the map.
			if not shape.outer[i] or not (walkable[i] or walkable[next]):
				continue
			var start := vertices.size()
			for n: int in [i,next]:
				var along := (line[(n+1)%count]-line[(n+count-1)%count]).normalized()
				var side := Vector3(-along.y,0,along.x)*inward*BAND
				var foot := feet[n]
				var x := float(i if n==i else i+1)
				vertices.append_array([foot+side,foot,foot,foot+Vector3.UP*HEIGHT])
				uvs.append_array([Vector2(x,-1),Vector2(x,-.001),Vector2(x,0),Vector2(x,1)])
			for n: int in [start,start+2]:
				indices.append_array([n,n+1,n+4,n+4,n+1,n+5])
	if vertices.is_empty():
		mesh = null
		return
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_INDEX] = indices
	var strip := ArrayMesh.new()
	strip.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
	mesh = strip
