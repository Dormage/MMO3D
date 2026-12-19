extends ArrayMesh
## An area warning with fixed world axes. Keep local Y in metres when scaling
## the XZ footprint. Each caster owns one cached patch and ring of landings.
var bases := PackedVector3Array()
var anchor := Vector3.INF
var extent := 0.

func _floor_height(offset:Vector3,query:PhysicsRayQueryParameters3D,space:PhysicsDirectSpaceState3D) -> float:
	query.from = anchor+offset+Vector3.UP*3.5
	query.to = query.from-Vector3.UP*7.
	var hit := space.intersect_ray(query)
	return hit.position.y-anchor.y if hit else 0.

# Sample only when a new cast changes the centre or radius. A flat preview
# stage without collision just yields a plane, using the same UVs.
func fit(strike:Node3D,radius:float,count:int,ring:float) -> void:
	if is_equal_approx(extent,radius) and anchor.distance_squared_to(strike.global_position)<.01:
		return
	anchor = strike.global_position
	extent = radius
	var space := strike.get_world_3d().direct_space_state
	var query := PhysicsRayQueryParameters3D.new()
	query.collision_mask = strike.actor.ground_mask
	var grid := PlaneMesh.new()
	grid.subdivide_depth = 13
	grid.subdivide_width = 13
	var arrays := grid.get_mesh_arrays()
	var vertices:PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	for i in vertices.size():
		var v := vertices[i]
		if v.length_squared()<1.46:
			v.y = _floor_height(v*radius,query,space)
			vertices[i] = v
	arrays[Mesh.ARRAY_VERTEX] = vertices
	clear_surfaces()
	add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
	bases.resize(count)
	for i in count:
		var offset:Vector3 = strike._rad(i*TAU/count)*radius*ring
		offset.y = _floor_height(offset,query,space)+.07
		bases[i] = offset
