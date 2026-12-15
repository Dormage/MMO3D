extends RefCounted
## Bake only the dense, non-solid grass and fern surfaces into spatial batches.
## Keep coordinates local to the original node: the wind shader uses both local
## height and world position. Never cut a triangle or change its winding.
const CELL_M := 13.0

class Cell:
	var indices := PackedInt32Array()
	var vertices := PackedInt32Array()

static func bake(plant: MeshInstance3D, surfaces: Array[int], graveyard := false, marsh := false) -> void:
	var source := plant.mesh as ArrayMesh
	if not source or surfaces.is_empty() or (not marsh and surfaces.size() == source.get_surface_count()):
		return
	var started := Time.get_ticks_msec()
	var desert := plant.name == &"SM_flora_desert"
	var city := String(plant.name).begins_with("Flora_")
	var step := 36.0 if city else 48.0 if desert else 24.0 if marsh else (29.0 if graveyard else CELL_M)
	var canopy := ArrayMesh.new()
	var tiles := {}
	var total := 0
	for s in source.get_surface_count():
		var arrays := source.surface_get_arrays(s)
		var mat := source.surface_get_material(s)
		if s not in surfaces:
			canopy.add_surface_from_arrays(source.surface_get_primitive_type(s),arrays)
			canopy.surface_set_material(canopy.get_surface_count()-1,mat)
			continue
		var faces: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		var positions: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var cells := {}
		var clear_spawn := marsh and plant.name == &"SM_Vegetation"
		for i in range(0,faces.size(),3):
			var point := plant.global_transform * positions[faces[i]]
			if clear_spawn and point.x*point.x + point.z*point.z < 36.0:
				continue
			var key := Vector2i(floori(point.x/step),floori(point.z/step))
			if not cells.has(key):
				cells[key] = Cell.new()
			var cell: Cell = cells[key]
			cell.indices.append(faces[i])
			cell.indices.append(faces[i+1])
			cell.indices.append(faces[i+2])
		total += faces.size()/3
		var remap := PackedInt32Array()
		remap.resize(positions.size())
		remap.fill(-1)
		for key in cells:
			var cell: Cell = cells[key]
			for i in cell.indices.size():
				var v := cell.indices[i]
				if remap[v] < 0:
					remap[v] = cell.vertices.size()
					cell.vertices.append(v)
				cell.indices[i] = remap[v]
			for v in cell.vertices:
				remap[v] = -1
			var out := []
			out.resize(Mesh.ARRAY_MAX)
			out[Mesh.ARRAY_INDEX] = cell.indices
			for channel in Mesh.ARRAY_INDEX:
				if arrays[channel] == null:
					continue
				var src = arrays[channel]
				var stride: int = src.size()/positions.size()
				var dst = src.slice(0,0)
				dst.resize(cell.vertices.size()*stride)
				if stride == 1:
					for j in cell.vertices.size():
						dst[j] = src[cell.vertices[j]]
				else:
					for j in cell.vertices.size():
						for k in stride:
							dst[j*stride+k] = src[cell.vertices[j]*stride+k]
				out[channel] = dst
			if not tiles.has(key):
				tiles[key] = ArrayMesh.new()
			var tile: ArrayMesh = tiles[key]
			tile.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,out)
			tile.surface_set_material(tile.get_surface_count()-1,mat)
	if marsh:
		var first: Vector2i = tiles.keys()[0]
		plant.mesh = tiles[first]
		plant.lod_bias = 0.53
		tiles.erase(first)
	else:
		plant.mesh = canopy
	for key in tiles:
		var patch := MeshInstance3D.new()
		patch.name = "VegetationPatch_%d_%d" % [key.x,key.y]
		patch.mesh = tiles[key]
		# Bridge clearings push vertices up to 2.6 m. Two additional local
		# offsets near the northwest bridge can shift plants another 9 m.
		var bounds := plant.global_transform * patch.mesh.get_aabb()
		var near_bridge := bounds.intersects(AABB(Vector3(-46,-100,-25),Vector3(26,200,30)))
		patch.extra_cull_margin = 13.0 if near_bridge else 3.2
		if marsh:
			patch.name = ("Flora_Patch_%d_%d" if city else "DunePatch_%d_%d" if desert else "MarshPatch_%d_%d") % [key.x,key.y]
			patch.extra_cull_margin = 0.6
			patch.lod_bias = 0.53
		elif graveyard:
			patch.name = "GravePatch_%d_%d" % [key.x,key.y]
			patch.extra_cull_margin = 0.4
			patch.lod_bias = 0.42
			if plant.name == &"SM_Props":
				patch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		else:
			patch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		plant.add_child(patch)
	print(("CITY_COVER" if city else "DUNE_COVER" if desert else "MARSH_COVER" if marsh else ("GRAVE_COVER" if graveyard else "ISLAND_COVER"))+" tiles=%d triangles=%d ms=%d" % [tiles.size(),total,Time.get_ticks_msec()-started])
