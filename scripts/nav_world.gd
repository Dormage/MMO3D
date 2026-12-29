extends Node3D
## Navigation bake for the top-down RPG.  Builds a filtered, world-space walk
## mesh from the visible terrain top (slope <= ~42 deg), removes water, void,
## buildings, solid props and tree trunks, then bakes a NavigationMesh with
## Recast.  The visible terrain and collision are never modified.

const Marsh := preload("res://scripts/wetland_spans.gd")
const LAYOUT := "res://map_layout.json"
## Overridden by an authored world (see town_map.gd) before build() runs.
var layout_path := LAYOUT
const CityGates := preload("res://scripts/city_gates.gd")
const GRID := 163
const HALF := 81.5
const MAX_SLOPE_Y := 0.72          # cos(44 deg)
const CELL := 0.25
## Cells of water to keep clear around every shoreline.  Widening this to 2
## removed a wetland bridge approach (19 -> 18 passes), so the shoreline stays
## tight and the player controller vetoes the final step into water instead.
const WATER_PAD := 1
## Clearance used by continuous obstacle tests. Recast rounds erosion up
## to whole cells, so request the same single cell explicitly when baking.
const AGENT_RADIUS := 0.10
const BAKE_RADIUS := CELL
## Trunks, boulders, walls and gravestones. See tools/build_graveyard_obstacles.py.
const GRAVE_OBSTACLES := "res://assets/worlds/graveyard/obstacles.json"
const NAV_CACHE_VERSION := 2
const STITCH_CACHE_META := "_mmo3d_stitch_cache"
const STITCH_CACHE_VERSION := 1

var region: NavigationRegion3D
var navmesh: NavigationMesh
var source_faces := 0
var bake_ms := 0
var polygons := 0
var vertices := 0
var nav_cells := 0
var _water: PackedByteArray
# Supplied by the region: below this height is water, not ground.
var water_level := 0.0
var has_water := false
# Set before build(): identifies the map so its baked navmesh can be reused.
var cache_id := ""
var spawn_anchor := Vector3.ZERO
## Objects whose names start with this are a hand-authored navmesh: when any
## exist, they ARE the walkable surface and nothing is guessed from meshes.
var nav_marker_prefix := "NAV_"
## Path of the authored navmesh file, if this map uses one.  It is part of the
## cache key so editing the file invalidates the baked result automatically.
var marker_file := ""
var marker_obstacles: Array[PackedVector3Array] = []
## The map being baked, so walkable collision can be read directly.
var _map: Node3D = null
## How far apart two navmesh islands may be and still be stitched at runtime.
## The bake leaves seams of 0.25-0.9 m where it could not merge contours, which
## is what made a staircase 0.94 m from the main island unreachable.
var edge_connection_margin := 1.0
## Stitch navmesh pieces that the bake left within this distance of each other.
## The baker splits contours at cell resolution, so a staircase 0.94 m from the
## main floor ends up an island that no path can enter.  A link bridges a step,
## never a cliff: the rise limit keeps vertical gaps out.
@export var stitch_max_gap := 1.3
@export var stitch_max_rise := 0.9
var supplied_water := PackedByteArray()
var _rects: Array = []             # [center Vector2, half Vector2, yaw]
var _circles: Array = []           # [center Vector2, radius]
var _bridge_segs: Array = []       # [Vector2 a, Vector2 b]
## 1 m blocker cells covered by a Solid_* concave shape.  Keyed by grid index
## packed into one int so lookup is a dictionary hit rather than an array scan.
## Whether to carve Solid_* geometry into the blocker grid.  Off for maps whose
## solid meshes cover the whole layout: the town ships one material per mesh, so
## every building and rampart counts as solid and a 1 m carve eats the streets.
var carve_solids := true
var _solid_cells := {}
var _solid_cell_count := 0


var _dbg_slope := 0
var _dbg_blocked := 0
var _dbg_low := 0
var _load_perf_enabled := false
var _stitch_cache_dirty := false


func _load_stamp() -> int:
	return Time.get_ticks_usec() if _load_perf_enabled else 0


func _load_phase(phase: String, started: int) -> int:
	var now := _load_stamp()
	if _load_perf_enabled:
		print("LOAD_PHASE region=%s phase=%s ms=%.3f" % [
			cache_id, phase, float(now - started) / 1000.0])
	return now


func build(map: Node3D) -> void:
	var t0 := Time.get_ticks_msec()
	_load_perf_enabled = OS.get_environment("PERF_LOG") == "1"
	var started := _load_stamp()
	var phase := started
	_map = map
	# Applied first, and on every load: a cached navmesh returns before the bake
	# block below, which silently skipped this and made the margin look inert.
	var env_m := OS.get_environment("EDGE_MARGIN")
	if not env_m.is_empty():
		edge_connection_margin = float(env_m)
	var mrid: RID = get_world_3d().navigation_map if is_inside_tree() else map_rid()
	if mrid.is_valid():
		if cache_id in ["town","island","pines","graveyard"]:
			# Distinguish nearby contour edges in dense terrain meshes.
			var prior := NavigationServer3D.map_get_merge_rasterizer_cell_scale(mrid)
			NavigationServer3D.map_set_merge_rasterizer_cell_scale(mrid,0.01)
			tree_exiting.connect(func():
				if mrid in NavigationServer3D.get_maps():
					NavigationServer3D.map_set_merge_rasterizer_cell_scale(mrid,prior)
			,CONNECT_ONE_SHOT)
		NavigationServer3D.map_set_edge_connection_margin(mrid, edge_connection_margin)
		print("NAV_EDGE margin=%.2f" % edge_connection_margin)
	var markers := map.find_children("%s*" % nav_marker_prefix, "MeshInstance3D", true, false)
	if not markers.is_empty():
		_build_from_markers(markers, map, t0)
		_load_phase("nav.total", started)
		return
	_load_layout()
	_collect_obstacles(map)
	phase = _load_phase("nav.layout_obstacles", phase)
	if carve_solids and cache_id not in ["island","pines"]:
		_collect_solid_footprints(map)
	phase = _load_phase("nav.solid_footprints", phase)
	var terrain := _find_terrain(map)
	if terrain == null:
		push_error("nav: Terrain not found")
		return
	var faces := PackedVector3Array()
	var surfaces := terrain.mesh.get_surface_count()
	var vale := map.find_child("PinesLoam",true,false) as MeshInstance3D if cache_id=="pines" else null
	var count_surfaces := surfaces if cache_id=="ruins2" else mini(6,surfaces)
	for index in range(count_surfaces + int(vale != null)):
		var ground := vale if index == count_surfaces else terrain
		var s := 0 if index == count_surfaces else index
		if cache_id=="ruins2" and terrain.mesh.surface_get_material(s).resource_name=="GT_M_water":
			continue
		var arr := ground.mesh.surface_get_arrays(s)
		if arr.is_empty():
			continue
		var vs: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
		var idx = arr[Mesh.ARRAY_INDEX]
		var xf := ground.global_transform
		var count: int = vs.size() if idx == null else idx.size()
		for k in range(0, count - 2, 3):
			var a := xf * vs[k if idx == null else idx[k]]
			var b := xf * vs[(k + 1) if idx == null else idx[k + 1]]
			var c := xf * vs[(k + 2) if idx == null else idx[k + 2]]
			var n := (b - a).cross(c - a)
			if n.length_squared() < 1.0e-10:
				continue
			n = n.normalized()
			if absf(n.y) < MAX_SLOPE_Y:
				_dbg_slope += 1
				continue
			var cen := (a + b + c) / 3.0
			if cache_id=="ruins2" and (CityGates.inside(cen) or absf(n.y)<0.84):
				continue
			if cache_id == "wetlands" and _under_marsh_deck(cen):
				continue
			# The shore wall stands where the ground crosses this height
			# (wetland_landscape.gd _shore), so keep a body's width from it.
			if cache_id == "wetlands" and minf(a.y,minf(b.y,c.y)) <= 0.065 and not Marsh.on_span(cen,2.4):
				continue
			# Keep routes on graded trails instead of cutting across the steep
			# plateau shoulders where a player capsule slides back downhill.
			if cache_id in ["island","pines"] and (absf(n.y) < 0.85 or (cache_id=="pines" and _under_rail(cen))):
				continue
			if cen.y < -4.0:
				_dbg_low += 1
				continue
			# The water mask only knows the meshes it recognised; narrow creeks
			# slipped through and were baked as floor, which is how a path could
			# walk the river beside a perfectly good bridge.  Nothing at or below
			# the waterline is standable, so drop it whether or not it was masked.
			if has_water and cen.y <= water_level + 0.12:
				_dbg_low += 1
				continue
			# Test the vertices as well as the centre.  A triangle is much
			# smaller than the 1 m blocking cell, so testing only the centre let
			# walls sit inside walkable polygons and paths ran through buildings.
			if _blocked(cen.x, cen.z) or _blocked(a.x, a.z) \
					or _blocked(b.x, b.z) or _blocked(c.x, c.z):
				_dbg_blocked += 1
				continue
			# rcMarkWalkableTriangles keeps only triangles whose winding yields
			# an upward normal in Recast's own convention, which is the OPPOSITE
			# sign to cross(b-a, c-a) here.  Emitting the natural winding gave a
			# 0-polygon bake from 97k triangles; swapping the last two vertices
			# of every upward face is what finally produced a mesh.
			if n.y <= 0.0:
				faces.append(a); faces.append(b); faces.append(c)
			else:
				faces.append(a); faces.append(c); faces.append(b)
	phase = _load_phase("nav.terrain_faces", phase)
	# Bridges and stair runs sit outside the terrain mesh, so the bake would
	# never cross the water.  They were given layer-1 collision by name, but
	# recast reads geometry, not collision, so add their faces explicitly.
	var walk_extra := 0
	# On the island these extra bodies include rubble and roofs with overlapping
	# top faces. Only the raised spans supplement the continuous terrain.
	if cache_id == "pines":
		preload("res://scripts/island_crossings.gd").new().add_navigation(faces)
	if cache_id == "wetlands":
		faces.append_array(Marsh.faces(true))
	if cache_id=="ruins2":
		faces.append_array(CityGates.ramps())
	var extra_bodies := [] if cache_id in ["island","pines","wetlands","ruins2"] else map.find_children("Walkable_*", "StaticBody3D", true, false)
	for node in extra_bodies:
		var sb := node as StaticBody3D
		if sb == null or (sb.collision_layer & 1) == 0:
			continue
		for cs in sb.get_children():
			if not (cs is CollisionShape3D):
				continue
			var shape := (cs as CollisionShape3D).shape
			if not (shape is ConcavePolygonShape3D):
				continue
			var wf: PackedVector3Array = (shape as ConcavePolygonShape3D).get_faces()
			for k in range(0, wf.size() - 2, 3):
				var a := wf[k]
				var b := wf[k + 1]
				var c := wf[k + 2]
				var n := (b - a).cross(c - a)
				if n.length_squared() < 1.0e-10:
					continue
				n = n.normalized()
				if absf(n.y) < MAX_SLOPE_Y:
					continue
				# Walkable bodies skip the blocker grid, which is how a patch of
				# floor got baked straight across the river and paths walked on
				# water.  Anything at or below the waterline inside the water
				# footprint is riverbed, not deck; bridge decks sit above it and
				# are kept.
				var wcen := (a + b + c) / 3.0
				if has_water and wcen.y <= water_level + 0.12:
					continue
				if n.y <= 0.0:
					faces.append(a); faces.append(b); faces.append(c)
				else:
					faces.append(a); faces.append(c); faces.append(b)
				walk_extra += 1
	if walk_extra > 0:
		print("NAV_WALKABLE surfaces faces=%d" % walk_extra)
	phase = _load_phase("nav.walkable_faces", phase)
	source_faces = faces.size() / 3
	# Causeway decks are thin layer-1 boxes above the terrain.  Recast cannot
	# parse boxes from a face soup, so add their top quads explicitly.
	var bridge_mesh := _add_bridge_mesh(map)
	phase = _load_phase("nav.bridge_faces", phase)
	navmesh = NavigationMesh.new()
	navmesh.cell_size = CELL
	navmesh.cell_height = 0.10
	navmesh.agent_radius = BAKE_RADIUS
	navmesh.agent_height = 1.70
	navmesh.agent_max_climb = 0.5 # Five 10 cm voxels, as previously floored by Recast.
	navmesh.agent_max_slope = 42.0
	navmesh.region_min_size = 1.0
	navmesh.edge_max_error = 1.2
	if cache_id in ["island","pines","wetlands","cave2"]:
		navmesh.agent_radius = 0.5
	if cache_id=="ruins2":
		navmesh.cell_size = 0.5
		navmesh.agent_radius = 0.5
		navmesh.region_min_size = 6
		navmesh.detail_sample_distance = 4
		navmesh.edge_max_error = 1.5
	elif cache_id in ["wetlands","pines"]:
		navmesh.region_min_size = 5.0
		navmesh.edge_max_error = 1.5
		navmesh.detail_sample_distance = 3.0
	else:
		navmesh.detail_sample_distance = 1.0
	navmesh.detail_sample_max_error = 1.0
	navmesh.filter_low_hanging_obstacles = cache_id not in ["island","pines"]
	navmesh.filter_ledge_spans = false
	navmesh.filter_walkable_low_height_spans = true
	# Reuse a previous bake when nothing that fed it has changed.  Baking costs
	# 12 s on the foliage maps and ran on every single load.
	_mask_water(map)
	phase = _load_phase("nav.water_mask", phase)
	if _nav_cache_load():
		_load_phase("nav.total", started)
		return
	phase = _load_phase("nav.cache_check", phase)
	var src := NavigationMeshSourceGeometryData3D.new()
	src.add_faces(faces, Transform3D.IDENTITY)
	if cache_id in ["wetlands","ruins2","island","pines"]:
		# Rasterize actual vertical prop faces at Recast resolution.
		for body in map.find_children("Solid_*","StaticBody3D",true,false):
			for cs in body.get_children():
				if cs is CollisionShape3D and cs.shape is ConcavePolygonShape3D:
					var obstacles := PackedVector3Array()
					var triangles: PackedVector3Array = cs.shape.get_faces()
					for k in range(0,triangles.size(),3):
						var a := triangles[k]
						var b := triangles[k+1]
						var c := triangles[k+2]
						if cache_id=="ruins2" and CityGates.clearance((a+b+c)/3):
							continue
						if absf((b-a).cross(c-a).normalized().y)<0.68 and (cache_id!="wetlands" or not Marsh.on_span((a+b+c)/3,2.25)):
							obstacles.append_array([a,b,c])
					if not obstacles.is_empty():
						src.add_faces(obstacles,cs.global_transform)
	if cache_id=="wetlands":
		src.add_faces(Marsh.faces(false,true),Transform3D.IDENTITY)
	if cache_id=="ruins2":
		# The cistern rim is classified as a low step by the general collision pass.
		var rim := PackedVector3Array()
		for i in 16:
			var t := TAU*i/16.0
			rim.append(Vector3(-11+4.3*cos(t),0,-13.6+4.3*sin(t)))
		src.add_projected_obstruction(rim,1,4,false)
	if bridge_mesh != null and bridge_mesh.get_surface_count() > 0:
		src.add_mesh(bridge_mesh, Transform3D.IDENTITY)
	phase = _load_phase("nav.source_geometry", phase)
	NavigationServer3D.bake_from_source_geometry_data(navmesh, src)
	phase = _load_phase("nav.bake", phase)
	bake_ms = Time.get_ticks_msec() - t0
	polygons = navmesh.get_polygon_count()
	vertices = navmesh.get_vertices().size()
	nav_cells = _area_cells()
	region = NavigationRegion3D.new()
	region.name = "NavigationRegion3D"
	region.navigation_mesh = navmesh
	add_child(region)
	print("NAV_FILTER slope=%d blocked=%d low=%d" % [_dbg_slope, _dbg_blocked, _dbg_low])
	print("NAV_BAKE source_tris=%d bake_ms=%d polygons=%d vertices=%d approx_cells=%d cell=%.2f" % [
		source_faces, bake_ms, polygons, vertices, nav_cells, navmesh.cell_size])
	_load_phase("nav.attach", phase)
	_stitch_islands()
	phase = _load_stamp()
	_nav_cache_save()
	_load_phase("nav.cache_write", phase)
	_load_phase("nav.total", started)


func _load_layout() -> void:
	# An authored world can pass an empty path: it ships no obstacle layout,
	# so carve from the collision bodies instead of a JSON file.
	if String(layout_path).is_empty():
		return
	var d: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(layout_path))
	_water = PackedByteArray(); _water.resize(GRID * GRID); _water.fill(0)
	for w in d.get("water_mask", []):
		_water[int(w)] = 1
	# Solid building footprints are carved as oriented rectangles.  The gate
	# keeps its central 3.6 m passage open; only the two jambs are cut.
	for b in d.get("bridges", []):
		_bridge_segs.append([Vector2(float(b["ax"]), -float(b["az"])),
			Vector2(float(b["bx"]), -float(b["bz"]))])
	for b in d.get("buildings", []):
		var cx := float(b["x"])
		var cz := -float(b["z"])
		var yaw := float(b.get("yaw", 0.0))
		var fp: Array = b.get("footprint", [4.0, 4.0])
		var hw := float(fp[0]) * 0.5 + AGENT_RADIUS
		var hd := float(fp[1]) * 0.5 + AGENT_RADIUS
		if String(b.get("id", "")) == "village_gate":
			var open_half := 1.8
			for sx: float in [-1.0, 1.0]:
				var jamb_half: float = (hw - open_half) * 0.5
				var ox: float = sx * (open_half + jamb_half)
				_rects.append([Vector2(cx + ox, cz), Vector2(jamb_half, hd), yaw])
		else:
			_rects.append([Vector2(cx, cz), Vector2(hw, hd), yaw])


func _collect_obstacles(map: Node3D) -> void:
	# Every layer-2 static box (buildings, walls, barrels, boulders...) is a
	# walk obstacle.  Use the actual collision shape so the bake agrees with
	# the controller, not a hand-maintained prop list.
	for n in map.find_children("*", "StaticBody3D", true, false):
		var body := n as StaticBody3D
		if body.collision_layer & 2 == 0:
			continue
		var is_prop := String(body.name).begins_with("Solid_")
		var pad := 0.15 if is_prop else AGENT_RADIUS
		for c in body.find_children("*", "CollisionShape3D", true, false):
			var cs := c as CollisionShape3D
			var sh := cs.shape
			if sh is BoxShape3D:
				var box := sh as BoxShape3D
				var xf := cs.global_transform
				_rects.append([Vector2(xf.origin.x, xf.origin.z),
					Vector2(box.size.x * xf.basis.get_scale().x * 0.5 + pad,
						box.size.z * xf.basis.get_scale().z * 0.5 + pad),
					xf.basis.get_euler().y])
	# Tree trunks are visual-only; they get NavigationObstacle3D avoidance in
	# game_controller.gd.  Do not carve them into the static bake.
	# Gate barrier body is disabled while open; do not carve its centre.
	print("NAV_CUTOUTS rects=%d trunk_circles=%d" % [_rects.size(), _circles.size()])


## Carve Solid_* bodies into the blocker grid.
##
## The box-based collector above never fires on this map: every solid body is a
## ConcavePolygonShape3D, so nothing was ever carved and the baked mesh ran
## straight through buildings.  Collision was correct, which is why the player
## could feel walls the navmesh did not know about.
##
## Faces are filtered to a height band because the packages contain duplicate
## geometry far below the playable surface (one bridge exists again at y=-37);
## rasterising that would carve a hole in the middle of the island.
func _collect_solid_footprints(map: Node3D) -> void:
	const BAND_LO := -2.0
	const BAND_HI := 20.0
	var marked := 0
	var skipped := 0
	for node in map.find_children("Solid_*", "StaticBody3D", true, false):
		var body := node as StaticBody3D
		if body == null or (body.collision_layer & 2) == 0:
			continue
		for c in body.find_children("*", "CollisionShape3D", true, false):
			var cs := c as CollisionShape3D
			if cs == null or not (cs.shape is ConcavePolygonShape3D):
				continue
			var wf: PackedVector3Array = (cs.shape as ConcavePolygonShape3D).get_faces()
			var xf := cs.global_transform
			for k in range(0, wf.size() - 2, 3):
				var a := xf * wf[k]
				var b := xf * wf[k + 1]
				var c2 := xf * wf[k + 2]
				var ymin := minf(a.y, minf(b.y, c2.y))
				var ymax := maxf(a.y, maxf(b.y, c2.y))
				if ymax < BAND_LO or ymin > BAND_HI:
					skipped += 1
					continue
				# Only steep faces block.  Flat plates are floors and plazas: the
				# town ships one material per mesh, so "solid" covers whole
				# building and rampart meshes including their ground plates.
				# Rasterising those erased 80% of the town's walkable area.
				var nrm := (b - a).cross(c2 - a)
				var nl := nrm.length()
				if nl < 1.0e-6:
					continue
				if absf(nrm.y / nl) > 0.55:
					continue
				# The lair's 35 m vault is overhead, not an obstacle at ankle
				# height.  The coarse 2D pass projects ceilings and door lintels
				# straight down; that cut the safe-room doorway and the south
				# fringe of the arena out of the navmesh.  Only faces that reach
				# a walking agent's height can block a walking agent.
				if cache_id.begins_with("dragon_lair") and ymin > 2.25:
					skipped += 1
					continue
				var minx := minf(a.x, minf(b.x, c2.x))
				var maxx := maxf(a.x, maxf(b.x, c2.x))
				var minz := minf(a.z, minf(b.z, c2.z))
				var maxz := maxf(a.z, maxf(b.z, c2.z))
				# One metre cells, matching _blocked()'s indexing.
				for gx in range(int(floor(minx + HALF)), int(ceil(maxx + HALF)) + 1):
					for gz in range(int(floor(minz + HALF)), int(ceil(maxz + HALF)) + 1):
						if cache_id != "sobioor" and (gx < 0 or gz < 0 or gx >= GRID or gz >= GRID):
							continue
						var key := gx * 4096 + gz
						if not _solid_cells.has(key):
							_solid_cells[key] = true
							marked += 1
	print("NAV_SOLIDS cells=%d faces_marked=%d faces_skipped_band=%d" % [
		marked, marked, skipped])


# Remove the terrain beside each rail right up to the posts. A rounded
# end here lets diagonal routes exit the deck through the last rail.
func _under_marsh_deck(p: Vector3) -> bool:
	var point := Vector2(p.x,p.z)
	for span in Marsh.SPANS:
		var delta: Vector2 = point-span[0]
		var line: Vector2 = span[1]-span[0]
		var t := delta.dot(line)/line.length_squared()
		if t > -0.045 and t < 1.045 and absf(delta.cross(line.normalized()))<2.1:
			return true
	return false


func _under_rail(p: Vector3) -> bool:
	# Leave the tread centres open but keep the path off both stone curbs.
	if p.z>14.6 and p.z<17.1 and absf(absf(p.x-26.26)-1.4)<.28:
		return true
	if p.z>36.5 and p.z<39.3 and absf(absf(p.x-25.5)-1.5)<.48:
		return true
	for span in preload("res://scripts/island_crossings.gd").SPANS:
		var axis: Vector3 = span[1]
		var offset: Vector3 = p-span[0]
		var along := offset.dot(axis)
		if along > -0.5 and along < span[2]+0.5 and absf(offset.dot(axis.cross(Vector3.UP))) < 2.1:
			return true
	return false


func _blocked(x: float, z: float) -> bool:
	if cache_id == "ruins2":
		return absf(x)>203 or absf(z)>203
	# The marsh extends 125 m each way. Its continuous terrain and shoreline
	# supply the walkable boundary beyond the legacy 163 m mask.
	if cache_id == "wetlands":
		return absf(x)>124 or absf(z)>124
	var i := int(round(x + HALF))
	var j := int(round(z + HALF))
	# Island terrain is filtered by elevation and the bake uses true 3D obstacles.
	if cache_id in ["island","pines"]:
		return false
	if _solid_cells.has(i * 4096 + j):
		return true
	# Sobioor has no water mask. Its sand mesh ends at the banks of the lava cut.
	if cache_id in ["sobioor","cave2"]:
		return false
	# Water keeps a wide berth: one cell was enough to graze the bank, which is
	# how a path ended up beside a bridge instead of on its ramp.
	for dz in range(-WATER_PAD, WATER_PAD + 1):
		for dx in range(-WATER_PAD, WATER_PAD + 1):
			var ii: int = i + dx
			var jj: int = j + dz
			if ii < 0 or jj < 0 or ii >= GRID or jj >= GRID:
				return true
			if _water.size() > jj * GRID + ii and _water[jj * GRID + ii] != 0 \
			and not _near_bridge(x, z):
				return true
	for r in _rects:
		var c: Vector2 = r[0]
		var h: Vector2 = r[1]
		var yaw: float = r[2]
		var d := Vector2(x, z) - c
		var cs := cos(-yaw)
		var sn := sin(-yaw)
		var lx := d.x * cs - d.y * sn
		var lz := d.x * sn + d.y * cs
		if absf(lx) <= h.x and absf(lz) <= h.y:
			return true
	for c in _circles:
		if Vector2(x, z).distance_squared_to(c[0]) < c[1] * c[1]:
			return true
	return false


func _quad_up(faces: PackedVector3Array, a: Vector3, b: Vector3, c: Vector3, d: Vector3) -> void:
	# Recast rasterizes bridge quads with the opposite winding to a Y-up
	# render normal; the source terrain uses the same convention.
	if (b - a).cross(c - a).y >= 0.0:
		faces.append(a); faces.append(c); faces.append(b)
		faces.append(a); faces.append(d); faces.append(c)
	else:
		faces.append(a); faces.append(b); faces.append(c)
		faces.append(a); faces.append(c); faces.append(d)


func _add_bridge_mesh(map: Node3D) -> ArrayMesh:
	var faces := PackedVector3Array()
	var n := 0
	var game := map.get_parent()
	var roots: Array[Node] = [map]
	if game != null:
		roots.append(game)
	var space := map.get_world_3d().direct_space_state
	for node in _find_bodies(roots):
		var body := node as StaticBody3D
		var bn2 := String(body.name)
		if body.collision_layer & 1 == 0:
			continue
		if not (bn2.begins_with("BridgeDeck") or bn2.begins_with("BridgeRamp") or bn2.begins_with("BridgeLanding")):
			continue
		for c in body.find_children("*", "CollisionShape3D", true, false):
			var cs := c as CollisionShape3D
			var bs := cs.shape as BoxShape3D
			if bs == null:
				continue
			var xf := cs.global_transform
			var sz := bs.size.z * 0.5
			var sy := bs.size.y * 0.5
			var hw := bs.size.x * 0.5
			var a := xf * Vector3(-hw, sy, -sz)
			var b := xf * Vector3(hw, sy, -sz)
			var cc := xf * Vector3(hw, sy, sz)
			var d := xf * Vector3(-hw, sy, sz)
			_quad_up(faces, a, b, cc, d)
			n += 1
	var mesh := ArrayMesh.new()
	# Authored regions use concave Walkable_* bridge bodies, already collected
	# above. With no legacy box decks there is no surface to submit to the engine.
	if faces.is_empty():
		print("NAV_BRIDGES decks=0 verts=0")
		return mesh
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = faces
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	print("NAV_BRIDGES decks=%d verts=%d" % [n, faces.size()])
	return mesh


func _near_bridge(x: float, z: float) -> bool:
	var p := Vector2(x, z)
	for seg in _bridge_segs:
		var a: Vector2 = seg[0]
		var b: Vector2 = seg[1]
		var ab := b - a
		var t := clampf((p - a).dot(ab) / maxf(ab.length_squared(), 1e-6), 0.0, 1.0)
		if p.distance_to(a + ab * t) <= 2.2:
			return true
	return false


func _find_bodies(roots: Array[Node]) -> Array:
	var out: Array = []
	for r in roots:
		if r == null:
			continue
		for n in r.find_children("*", "StaticBody3D", true, false):
			if not out.has(n):
				out.append(n)
	return out


func _find_terrain(map: Node3D) -> MeshInstance3D:
	# TerrainSurface may merge the authored GLB surfaces into one mesh, so do
	# not key off the old 10-surface count.  The terrain node keeps its name.
	# The authored mesh is Map/Terrain/Terrain.  Do not match the parent
	# Node3D, and do not fall back to whatever has >= 6 surfaces: houses have
	# six surfaces and their wall triangles silently produced an empty bake.
	# Ask the region what its ground is before falling back to the built-in names:
	# authored worlds name their ground whatever the export produced (SM_Ground
	# for the graveyard package), and a hard-coded list silently bakes nothing.
	# The caller passes the Map wrapper, which has no ground_meshes of its own;
	# the region node underneath does.  Without this probe the lookup silently
	# fell through to the hard-coded names and baked no navmesh at all.
	var owner_node: Node = map
	if owner_node.get("ground_meshes") == null:
		for n in map.find_children("*", "", true, false):
			if n.get("ground_meshes") != null:
				owner_node = n
				break
	if owner_node.get("ground_meshes") != null:
		map = owner_node
	if map.has_method("ground_meshes"):
		var named: Variant = map.call("ground_meshes")
		if named != null:
			for want in named:
				for n in map.find_children(String(want), "MeshInstance3D", true, false):
					var mi2 := n as MeshInstance3D
					if mi2 != null and mi2.mesh != null:
						return mi2
	elif map.get("ground_meshes") != null:
		for want in map.get("ground_meshes"):
			for n in map.find_children(String(want), "MeshInstance3D", true, false):
				var mi2 := n as MeshInstance3D
				if mi2 != null and mi2.mesh != null:
					return mi2
	for want in ["Terrain", "SM_Town_Ground", "SM_Ground"]:
		for n in map.find_children(want, "MeshInstance3D", true, false):
			var mi := n as MeshInstance3D
			if mi != null and mi.mesh != null:
				return mi
	return null


func _area_cells() -> int:
	if navmesh == null:
		return 0
	var verts := navmesh.get_vertices()
	var area := 0.0
	for p in navmesh.get_polygon_count():
		var poly := navmesh.get_polygon(p)
		for k in range(1, poly.size() - 1):
			var a := verts[poly[0]]
			var b := verts[poly[k]]
			var c := verts[poly[k + 1]]
			area += absf((b - a).cross(c - a).y) * 0.5
	return int(area / (navmesh.cell_size * navmesh.cell_size))


func map_rid() -> RID:
	if region != null:
		var m := region.get_navigation_map()
		if m.is_valid():
			return m
	if is_inside_tree():
		return get_world_3d().navigation_map
	return RID()


func closest(p: Vector3) -> Vector3:
	return NavigationServer3D.map_get_closest_point(map_rid(), p)


func path(from: Vector3, to: Vector3) -> PackedVector3Array:
	if polygons > 4096:
		# The default search budget can stop short on large maps.
		var query := NavigationPathQueryParameters3D.new()
		query.map = map_rid()
		query.start_position = from
		query.target_position = to
		query.path_search_max_polygons = polygons + 1
		var result := NavigationPathQueryResult3D.new()
		NavigationServer3D.query_path(query, result)
		return result.path
	return NavigationServer3D.map_get_path(map_rid(), from, to, true)


## Signature of everything that determines the baked navmesh.
func _nav_signature() -> String:
	# An authored navmesh is identified by the file itself: its stamp changes
	# whenever it is re-exported.  source_faces is unknown at that point (the
	# cache is consulted before the mesh is scanned), so it must not take part.
	if not marker_file.is_empty():
		return "marker-v%d|%s|%s|%s|script=%s|%.2f|%.2f|%.2f" % [
			NAV_CACHE_VERSION, cache_id, marker_file, _marker_stamp(),
			_file_stamp("res://scripts/nav_world.gd"), AGENT_RADIUS, CELL, stitch_max_gap]
	# The mask decides which ground is walkable, so it belongs in the signature;
	# leaving it out let a cached navmesh outlive a changed river footprint.
	var sum := 0
	for i in supplied_water.size():
		if supplied_water[i] != 0:
			sum = (sum * 31 + i) & 0x7fffffff
	return "%s|src=%d|water=%.3f|%s|%.3f|%.2f|mask=%d:%d|marker=%s" % [
		cache_id, source_faces, water_level, str(has_water), AGENT_RADIUS, CELL,
		supplied_water.size(), sum, _marker_stamp()]


## Size and mtime of the authored navmesh, so a re-export rebakes and an
## untouched file loads as binary in milliseconds.
func _marker_stamp() -> String:
	var stamp := _file_stamp(marker_file)
	if cache_id == "cave2":
		stamp += _file_stamp("res://assets/worlds/cave2/lantern.glb") + _file_stamp("res://scripts/nav_world.gd")
	if cache_id == "graveyard":
		stamp += _file_stamp("res://scripts/nav_world.gd")+_file_stamp("res://scripts/graveyard.gd")
		stamp += _file_stamp("res://assets/worlds/graveyard/moor.png")
		stamp += _file_stamp(GRAVE_OBSTACLES)
		stamp += _file_stamp("res://assets/worlds/graveyard/gy_graveyard_250_textured.glb")
	if cache_id == "town":
		# marker_file is Greenmarch. The streets are a second, independent mesh.
		stamp += "|streets=" + _file_stamp("res://assets/worlds/town/nav_town.glb")
	if cache_id=="ruins2":
		stamp += _file_stamp("res://scripts/city_gates.gd")
		stamp += _file_stamp("res://scripts/second_city.gd")
		stamp += _file_stamp("res://scripts/island_ground_cover.gd")
		for part in ["terrain","keep","landmarks"]:
			stamp += _file_stamp("res://assets/worlds/ruins2/ruins2_"+part+".glb")
	if cache_id == "desert":
		stamp += _file_stamp("res://assets/worlds/desert_town/mmo_desert_town.glb")
		stamp += _file_stamp("res://scripts/bazaar_west_gate.gd")
	if cache_id in ["desert","ruins2"]:
		stamp += _file_stamp("res://scripts/nav_world.gd")
	if cache_id == "wetlands":
		stamp += _file_stamp("res://scripts/wetland_spans.gd")+_file_stamp("res://scripts/nav_world.gd")
	if cache_id in ["island","pines"]:
		stamp += "|bake=" + _file_stamp("res://scripts/nav_world.gd")
		if cache_id == "pines":
			stamp += _file_stamp("res://assets/worlds/island/pine_vale.glb")
		stamp += "|land=" + _file_stamp("res://assets/worlds/island/sky_gardens.glb" if cache_id=="island" else "res://scripts/island_landscape.gd")
		stamp += "|courts=" + _file_stamp("res://scripts/island_sanctums.gd")
		stamp += "|spans=" + _file_stamp("res://scripts/island_crossings.gd")
	if not marker_obstacles.is_empty():
		stamp += "|obstacles=%d" % marker_obstacles.hash()
	return stamp


func _file_stamp(path: String) -> String:
	if path.is_empty():
		return "-"
	if not FileAccess.file_exists(path):
		return "missing"
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return "unreadable"
	var n := f.get_length()
	f.close()
	return "%d:%d" % [n, FileAccess.get_modified_time(path)]


func _nav_cache_paths() -> Array:
	return ["user://region_cache/%s_nav.res" % cache_id,
		"user://region_cache/%s_nav.key" % cache_id]


func _nav_cache_load() -> bool:
	var started := _load_stamp()
	if OS.get_cmdline_user_args().has("--no-nav-cache"):
		return false
	if String(cache_id).is_empty():
		return false
	var paths := _nav_cache_paths()
	if not FileAccess.file_exists(paths[0]) or not FileAccess.file_exists(paths[1]):
		return false
	var f := FileAccess.open(paths[1], FileAccess.READ)
	if f == null:
		return false
	var stored := f.get_as_text().strip_edges()
	f.close()
	if stored != _nav_signature():
		return false
	var phase := _load_stamp()
	var nav: NavigationMesh = ResourceLoader.load(paths[0])
	phase = _load_phase("nav.cache_read", phase)
	if nav == null:
		return false
	navmesh = nav
	polygons = navmesh.get_polygon_count()
	vertices = navmesh.get_vertices().size()
	bake_ms = 0
	nav_cells = _area_cells()
	phase = _load_phase("nav.area_cells", phase)
	region = NavigationRegion3D.new()
	region.name = "NavigationRegion3D"
	region.navigation_mesh = navmesh
	add_child(region)
	print("NAV_CACHE hit polygons=%d vertices=%d" % [polygons, vertices])
	_load_phase("nav.attach", phase)
	_stitch_islands()
	if _stitch_cache_dirty:
		phase = _load_stamp()
		_nav_cache_save()
		_load_phase("nav.stitch_cache_write", phase)
	_load_phase("nav.cache_total", started)
	return true


func _nav_cache_save() -> void:
	if String(cache_id).is_empty() or navmesh == null or polygons <= 0:
		return
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("user://region_cache"))
	var paths := _nav_cache_paths()
	if ResourceSaver.save(navmesh, paths[0]) != OK:
		return
	var f := FileAccess.open(paths[1], FileAccess.WRITE)
	if f != null:
		f.store_string(_nav_signature())
		f.close()
		_stitch_cache_dirty = false


## Rasterise the water bodies into the 1 m blocking grid.
##
## The project ships no map_layout.json, so the water mask was permanently empty
## and both the navmesh and the click filter treated rivers as dry ground.  The
## footprint is taken straight from the water materials instead, which is the
## same information the missing layout was supposed to carry.  Height cannot be
## used for this: the desert fountain sits at y=0.8 over a plaza at y=0, so a
## "below the waterline" rule would delete the whole plaza.
func _mask_water(map: Node) -> void:
	# The region measures the footprint before it hides or renames the authored
	# water, so prefer that over scanning materials that may already be hidden.
	if supplied_water.size() == GRID * GRID:
		_water = supplied_water
		var n := 0
		for v in _water:
			if v != 0:
				n += 1
		print("NAV_WATERMASK cells=%d (from region)" % n)
		var blocked_hits := 0
		var tested := 0
		for i in range(0, GRID, 7):
			for j in range(0, GRID, 7):
				if _water[j * GRID + i] == 0:
					continue
				tested += 1
				if _blocked(i - HALF, j - HALF):
					blocked_hits += 1
		print("NAV_WATERMASK blocked=%d/%d bridgesegs=%d" % [blocked_hits, tested, _bridge_segs.size()])
		return
	if _water.size() != GRID * GRID:
		_water = PackedByteArray()
		_water.resize(GRID * GRID)
		_water.fill(0)
	var marked := 0
	for n in map.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		if mi.mesh == null:
			continue
		for si in mi.mesh.get_surface_count():
			var mm := mi.mesh.surface_get_material(si)
			var nm := String(mm.resource_name).to_lower() if mm != null else ""
			if nm.is_empty() or not nm.contains("water") or nm.contains("hidden"):
				continue
			if nm.contains("waterfall") or nm.contains("jet"):
				continue
			var arr := mi.mesh.surface_get_arrays(si)
			if arr.is_empty():
				continue
			var vs: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
			var xf := mi.global_transform
			for v in vs:
				var w: Vector3 = xf * v
				var i := int(round(w.x + HALF))
				var j := int(round(w.z + HALF))
				if i < 0 or j < 0 or i >= GRID or j >= GRID:
					continue
				var key := j * GRID + i
				if _water[key] == 0:
					_water[key] = 1
					marked += 1
	print("NAV_WATERMASK cells=%d" % marked)


## True when this spot is water, using the same mask the navmesh used.
func is_water(p: Vector3) -> bool:
	if cache_id in ["island","pines"]:
		return has_water and p.y <= water_level + 0.12
	if cache_id == "wetlands":
		return p.y <= water_level+0.07 and not Marsh.on_span(p,1.45)
	if _water.size() != GRID * GRID:
		return false
	# The mask is a footprint: a bridge deck sits over a water cell while being
	# perfectly dry, so the height decides.  Without this a deck is refused as
	# water and cannot be clicked at all.
	if has_water and p.y > water_level + 0.35:
		return false
	var i := int(round(p.x + HALF))
	var j := int(round(p.z + HALF))
	if i < 0 or j < 0 or i >= GRID or j >= GRID:
		return false
	if _near_bridge(p.x, p.z):
		return false
	for dz in [-1, 0, 1]:
		for dx in [-1, 0, 1]:
			var ii: int = i + dx
			var jj: int = j + dz
			if ii >= 0 and jj >= 0 and ii < GRID and jj < GRID \
					and _water[jj * GRID + ii] != 0:
				return true
	return false


## Bake straight from hand-authored navmesh geometry.
##
## Every heuristic in this file -- ground meshes, walkable lists, material
## roles, slope caps, water masks -- exists to guess which triangles a player
## may stand on.  Guessing is what left the stone staircases unreachable while
## the one staircase that happened to sit on the terrain mesh worked fine.
## With marker objects the artist states it directly, and the guesswork is
## skipped entirely.
# Detached roof and awning fragments in nav_graveyard.glb. Keep the
# walkable courtyards directly underneath, including the elevated north hill.
func _grave_roof(p: Vector3) -> bool:
	if p.y < 4.5:
		return false
	return (absf(p.x+27)<7 and absf(p.z+29)<7) or (absf(p.x-67)<6 and absf(p.z+9)<9) \
		or (absf(p.x-87)<6 and absf(p.z+90)<6) or (absf(p.x-37)<5 and absf(p.z-5)<4) \
		or (absf(p.x+36)<4 and absf(p.z-68)<4)


func _marker_lane(faces: PackedVector3Array,a: Vector3,b: Vector3,width: float) -> void:
	var side := (b-a).cross(Vector3.UP).normalized()*width
	_quad_up(faces,a-side,a+side,b+side,b-side)


func _build_from_markers(markers: Array, map: Node3D, t0: int) -> void:
	var phase := _load_stamp()
	# The authored file is the source of truth, but re-parsing a 15 MB GLB and
	# re-baking on every load costs seconds.  Cache the baked result against the
	# file's size and mtime: unchanged file -> binary load, re-export -> rebake.
	if _nav_cache_load():
		print("NAV_MARKCACHE polygons=%d" % polygons)
		return
	phase = _load_phase("nav.cache_check", phase)
	var faces := PackedVector3Array()
	var tris := 0
	# Keep the surveyed city and approaches. Beyond the survey use the
	# rendered dune triangles, including ridges above the rooftop cutoff.
	var dunes: MeshInstance3D
	if cache_id == "desert":
		dunes = map.find_child("SM_terrain",true,false) as MeshInstance3D
		if dunes:
			markers = markers.duplicate()
			markers.append(dunes)
		else:
			push_error("Missing Bazaar dune mesh")
	# The original survey ends inside the 250 m moor. Exclude backdrop
	# hills, paving overlays and the submerged riverbed from the extension.
	var moor: MeshInstance3D
	if cache_id == "graveyard":
		# The old survey has holes in open ground and none under the trees that
		# stand now. Take all drawn soil and cut out the real obstacles below.
		moor = map.find_child("SM_Ground",true,false) as MeshInstance3D
		markers = markers.duplicate()
		markers.append(moor)
	for n in markers:
		var mi := n as MeshInstance3D
		if mi == null or mi.mesh == null:
			continue
		for si in mi.mesh.get_surface_count():
			if mi == moor and (mi.mesh as ArrayMesh).surface_get_name(si) != "Moor":
				continue
			var arr := mi.mesh.surface_get_arrays(si)
			if arr.is_empty():
				continue
			var vs: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
			var idx = arr[Mesh.ARRAY_INDEX]
			var xf := mi.global_transform
			var count: int = vs.size() if idx == null else idx.size()
			for k in range(0, count - 2, 3):
				var a := xf * vs[k if idx == null else int(idx[k])]
				var b := xf * vs[(k + 1) if idx == null else int(idx[k + 1])]
				var c := xf * vs[(k + 2) if idx == null else int(idx[k + 2])]
				var nrm := (b - a).cross(c - a)
				if nrm.length_squared() < 1.0e-10:
					continue
				if cache_id == "desert":
					# The top-down survey captured rooftops instead of streets.
					var p := (a+b+c)/3.0
					var camp := absf(p.x) < 20.0 and p.z >= 65.0 and p.z < 95.0
					var exterior := not camp and maxf(absf(p.x),absf(p.z)) >= 65.0
					if dunes and (mi == dunes) != exterior:
						continue
					# Centre 20 m south to include the end of the caravan road.
					if absf(p.x)>125 or absf(p.z-20)>125:
						continue
					# Replace the old survey under the raised caravan stair.
					if p.x < -44 and p.x > -64.0 and absf(p.z)<3.15:
						continue
					# Leave capsule clearance at the four tower foundations
					# and the two raised edges of the caravan camp.
					if absf(absf(p.x)-47)<7 and absf(absf(p.z)-47)<7:
						continue
					if absf(absf(p.x)-6)<2 and absf(p.z-85)<5:
						continue
					if mi != dunes and (p.y>1.0 or (absf(p.x)<2.4 and p.z>-6 and p.z<-2 and p.y>0.13) or (absf(p.x)<4.0 and p.z>45 and p.z<61)):
						continue
				if cache_id == "graveyard":
					var p := (a+b+c)/3.0
					# Perimeter walls outside the survey. Keep the north gate
					# and the west entrance to the southern burial yard open.
					if absf(p.z+102)<1.2 and p.x>-30 and p.x<14 and absf(p.x+0.5)>3:
						continue
					if p.z < -97 and p.z > -102 and (absf(p.x+29)<1 or absf(p.x-13)<1):
						continue
					if p.x>9 and p.x<47 and absf(p.z-74)<1.1 and absf(p.x-36)>1.9:
						continue
					if mi != moor and absf(p.x-42)<2 and absf(p.z+6)<2:
						continue
					if mi != moor and p.z>74 and p.z<80 and (absf(p.x-10)<1.5 or absf(p.x-46)<1.5):
						continue
					if p.x>9 and p.x<47 and absf(p.z-99)<1.2 and absf(p.x-36.4)>1.8:
						continue
					if p.z>82 and p.z<99 and (absf(p.x-46)<1.1 or (absf(p.x-10)<1.1 and absf(p.z-93)>1)):
						continue
					if mi == moor:
						if p.y < -0.44 or (p.x < 118 and p.x > 93 and absf(p.z+8)<3.8):
							continue
					elif p.y < -0.44 or _grave_roof(p):
						continue
				# Same convention as the terrain loop below: recast reads winding
				# with the opposite sign to cross(b-a, c-a), so an upward face is
				# emitted reversed.  Getting this backwards bakes 0 polygons.
				if nrm.normalized().y <= 0.0:
					faces.append(a); faces.append(b); faces.append(c)
				else:
					faces.append(a); faces.append(c); faces.append(b)
				tris += 1
	if cache_id == "graveyard":
		# The height export ends mid-stair and at the west abutment.
		# Add only the clear walking strips, inset from railings and doors.
		_marker_lane(faces,Vector3(94,1.35,-8),Vector3(114,1.35,-8),2.3)
		_marker_lane(faces,Vector3(114,1.35,-8),Vector3(120,0.74,-8),2.3)
		_marker_lane(faces,Vector3(-27,0.68,-16),Vector3(-27,1.06,-19),2.6)
		_marker_lane(faces,Vector3(-27,1.06,-19),Vector3(-27,1.08,-22.6),2.6)
		_marker_lane(faces,Vector3(0,1.3,-97),Vector3(0,2.88,-104),1.9)
		_marker_lane(faces,Vector3(0,2.88,-104),Vector3(0,2.91,-107.9),1.9)
	if cache_id == "desert":
		# Restore the pavilion doorway, the shaded gateway and the caravan road.
		_marker_lane(faces,Vector3(0,0.06,5),Vector3(0,0.06,-6),1.25)
		_marker_lane(faces,Vector3(0,0.09,41),Vector3(0,0.24,54.6),3.1)
		_marker_lane(faces,Vector3(0,0.24,54.6),Vector3(0,-3.77,60.6),3.1)
		_marker_lane(faces,Vector3(0,-3.77,60.6),Vector3(0,-3.77,63),3.1)
		const Gate := preload("res://scripts/bazaar_west_gate.gd")
		faces.append_array(Gate.ramp_faces())
		# Newly exposed paving beside the former infill house.
		_marker_lane(faces,Vector3(-42.9,.04,3.8),Vector3(-32,.04,3.8),1.9)
	phase = _load_phase("nav.marker_faces", phase)
	navmesh = NavigationMesh.new()
	navmesh.cell_size = CELL
	navmesh.cell_height = 0.10
	navmesh.agent_radius = BAKE_RADIUS
	navmesh.agent_height = 1.70
	navmesh.agent_max_climb = 0.70
	if cache_id == "graveyard":
		navmesh.agent_radius = 0.5
	navmesh.agent_max_slope = 60.0
	navmesh.region_min_size = 0.0
	navmesh.edge_max_error = 1.2
	navmesh.detail_sample_distance = 1.0
	navmesh.detail_sample_max_error = 1.0
	navmesh.filter_ledge_spans = false
	navmesh.filter_walkable_low_height_spans = false
	if cache_id in ["desert","graveyard"]:
		navmesh.agent_radius = 0.5
		navmesh.region_min_size = 5
		navmesh.detail_sample_distance = 3.0
		navmesh.edge_max_error = 1.5
	source_faces = tris
	var src := NavigationMeshSourceGeometryData3D.new()
	src.add_faces(faces, Transform3D.IDENTITY)
	# Runtime furniture is absent from the artist's walkable surfaces.
	for footprint in marker_obstacles:
		src.add_projected_obstruction(footprint,-.25,2.5,false)
	if cache_id == "graveyard":
		_add_grave_obstacles(src)
	phase = _load_phase("nav.source_geometry", phase)
	NavigationServer3D.bake_from_source_geometry_data(navmesh, src)
	if cache_id in ["town","desert","graveyard"]:
		_remove_overlapping_detail()
	phase = _load_phase("nav.bake", phase)
	bake_ms = Time.get_ticks_msec() - t0
	polygons = navmesh.get_polygon_count()
	vertices = navmesh.get_vertices().size()
	nav_cells = _area_cells()
	region = NavigationRegion3D.new()
	region.name = "NavigationRegion3D"
	region.navigation_mesh = navmesh
	add_child(region)
	print("NAV_MARKERS meshes=%d tris=%d polygons=%d bake_ms=%d" % [
		markers.size(), tris, polygons, bake_ms])
	_load_phase("nav.attach", phase)
	_stitch_islands()
	phase = _load_stamp()
	_nav_cache_save()
	_load_phase("nav.cache_write", phase)


## Solid shapes keep a body's width free around them. The outlines of the
## gravestones already include their small margin, so rows of graves stay open.
func _add_grave_obstacles(src: NavigationMeshSourceGeometryData3D) -> void:
	var shapes: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(GRAVE_OBSTACLES))
	for kind in ["solid","stones"]:
		for flat: Array in shapes[kind]:
			var outline := PackedVector3Array()
			for i in range(0,flat.size(),2):
				outline.append(Vector3(flat[i],0,flat[i+1]))
			src.add_projected_obstruction(outline,-3.,20.,kind == "stones")


## Recast can leave a redundant triangle ABC over a pair ABD, ADC on
## uneven ground. Two directed edges are then duplicated, making the
## shared edges non-manifold. Only discard ABC if the pair shares the
## same diagonal AD and D lies beyond BC, covering the whole triangle.
func _remove_overlapping_detail() -> void:
	var vertices_3d := navmesh.get_vertices()
	var opposite := {}
	var duplicates := {}
	for index in navmesh.get_polygon_count():
		var tri := navmesh.get_polygon(index)
		if tri.size() != 3:
			continue
		for j in 3:
			var edge := Vector2i(tri[j],tri[(j+1)%3])
			if opposite.has(edge):
				duplicates[edge] = tri[j-1]
			else:
				opposite[edge] = tri[j-1]
	if duplicates.is_empty():
		return
	var remove := {}
	for edge: Vector2i in duplicates:
		var a := edge.x
		var b := edge.y
		for c: int in [opposite[edge],duplicates[edge]]:
			var back := Vector2i(c,a)
			if not duplicates.has(back) or opposite.has(Vector2i(c,b)):
				continue
			var d: int = duplicates[edge] if opposite[edge] == c else opposite[edge]
			if opposite.get(Vector2i(a,d)) != c or opposite.get(Vector2i(d,a)) != b:
				continue
			var bc := vertices_3d[c]-vertices_3d[b]
			if bc.cross(vertices_3d[a]-vertices_3d[b]).y * bc.cross(vertices_3d[d]-vertices_3d[b]).y < 0:
				remove[Vector3i(a,b,c)] = true
	if remove.is_empty():
		return
	var kept: Array[PackedInt32Array] = []
	for index in navmesh.get_polygon_count():
		var tri := navmesh.get_polygon(index)
		var redundant := false
		if tri.size() == 3:
			for j in 3:
				if remove.has(Vector3i(tri[j],tri[(j+1)%3],tri[j-1])):
					redundant = true
		if not redundant:
			kept.append(tri)
	navmesh.clear_polygons()
	for tri in kept:
		navmesh.add_polygon(tri)


## Write the baked navmesh out as Wavefront OBJ.
##
## Lets the navmesh be opened, corrected and re-exported in a modelling tool
## instead of being re-guessed from the map meshes on every bake.
func dump_obj(path: String) -> bool:
	if navmesh == null or polygons <= 0:
		push_error("nav: nothing to dump")
		return false
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f == null:
		push_error("nav: cannot write %s" % path)
		return false
	var verts := navmesh.get_vertices()
	for v in verts:
		f.store_line("v %.4f %.4f %.4f" % [v.x, v.y, v.z])
	for pi in polygons:
		var poly := navmesh.get_polygon(pi)
		if poly.size() < 3:
			continue
		var ids := PackedStringArray()
		for j in poly.size():
			ids.append(str(int(poly[j]) + 1))
		f.store_line("f " + " ".join(ids))
	f.close()
	print("NAVDUMP wrote %s verts=%d polys=%d" % [path, verts.size(), polygons])
	# The water footprint goes out beside it so an edited navmesh can drop the
	# faces that were baked over open water.
	if supplied_water.size() == GRID * GRID:
		var wp := path.get_basename() + "_water.txt"
		var wf := FileAccess.open(wp, FileAccess.WRITE)
		if wf != null:
			var n := 0
			for j in GRID:
				for i in GRID:
					if supplied_water[j * GRID + i] != 0:
						wf.store_line("%.2f %.2f" % [float(i) - HALF, float(j) - HALF])
						n += 1
			wf.close()
			print("NAVDUMP water cells=%d -> %s" % [n, wp])
	return true


## Only a small list of link endpoints is cached, not live nodes or GPU assets.
## Include the actual geometry and all link-veto inputs: a matching nav bake
## alone does not prove that the water mask or stitching limits are unchanged.
func _stitch_signature(verts: PackedVector3Array) -> String:
	var digest := HashingContext.new()
	digest.start(HashingContext.HASH_SHA256)
	digest.update(var_to_bytes([STITCH_CACHE_VERSION,
		_file_stamp("res://scripts/nav_world.gd"), stitch_max_gap, stitch_max_rise,
		GRID, HALF, polygons, supplied_water, _bridge_segs]))
	digest.update(var_to_bytes(verts))
	for index in navmesh.get_polygon_count():
		# Encoding each packed array includes its length, so different polygon
		# boundaries cannot collide just because concatenated indices match.
		digest.update(var_to_bytes(navmesh.get_polygon(index)))
	return digest.finish().hex_encode()


func _add_stitch_link(index: int, start: Vector3, end: Vector3) -> void:
	var link := NavigationLink3D.new()
	link.name = "NavStitch%d" % index
	link.start_position = start
	link.end_position = end
	link.bidirectional = true
	add_child(link)


func _load_stitch_cache(signature: String) -> bool:
	if OS.get_cmdline_user_args().has("--no-stitch-cache"):
		return false
	if not navmesh.has_meta(STITCH_CACHE_META):
		return false
	var cached: Variant = navmesh.get_meta(STITCH_CACHE_META)
	if not (cached is Dictionary) or cached.get("signature", "") != signature:
		return false
	var endpoints: Variant = cached.get("endpoints")
	var parts: Variant = cached.get("parts")
	var unreached: Variant = cached.get("unreached")
	if not (endpoints is PackedVector3Array) or endpoints.size() % 2 != 0 \
			or not (parts is int) or parts < 1 \
			or not (unreached is int) or unreached < 0:
		return false
	var count: int = endpoints.size() / 2
	if parts > polygons or count + unreached > parts - 1:
		return false
	# Validate the entire entry before adding nodes; a damaged entry must fall
	# back to the normal algorithm without leaving a partial set of links.
	for endpoint in endpoints:
		if not endpoint.is_finite():
			return false
	for index in count:
		_add_stitch_link(index, endpoints[index * 2], endpoints[index * 2 + 1])
	print("NAV_STITCH_CACHE hit links=%d" % count)
	print("NAV_STITCH parts=%d links=%d unreached=%d" % [parts, count, unreached])
	return true


func _store_stitch_cache(signature: String, endpoints: PackedVector3Array,
		parts: int, unreached: int) -> void:
	navmesh.set_meta(STITCH_CACHE_META, {"signature": signature,
		"endpoints": endpoints, "parts": parts, "unreached": unreached})
	_stitch_cache_dirty = true


## Join navmesh pieces that are separated only by a bake seam.
func _stitch_islands() -> void:
	var started := _load_stamp()
	if navmesh == null or polygons <= 0:
		return
	var verts := navmesh.get_vertices()
	var signature := _stitch_signature(verts)
	if _load_stitch_cache(signature):
		_load_phase("nav.stitch", started)
		return
	var endpoints := PackedVector3Array()
	var par := PackedInt32Array()
	par.resize(polygons)
	for i in polygons:
		par[i] = i
	# Group by shared edges, not by proximity: quantising coordinates split
	# polygons that clearly belong to one surface (1677 parts for a mesh that
	# has 77), which made every link join a fragment to itself.
	var edge_owner := {}
	for pi in polygons:
		var poly := navmesh.get_polygon(pi)
		for j in poly.size():
			var a_i := int(poly[j])
			var b_i := int(poly[(j + 1) % poly.size()])
			var k: int = (mini(a_i, b_i) << 20) | maxi(a_i, b_i)
			if edge_owner.has(k):
				var ra := _uf_root(par, pi)
				var rb := _uf_root(par, int(edge_owner[k]))
				if ra != rb:
					par[ra] = rb
			else:
				edge_owner[k] = pi
	var groups := {}
	for pi in polygons:
		var r := _uf_root(par, pi)
		if not groups.has(r):
			groups[r] = {}
		var poly := navmesh.get_polygon(pi)
		for j in poly.size():
			groups[r][int(poly[j])] = true
	var roots := groups.keys()
	roots.sort_custom(func(x, y): return groups[x].size() > groups[y].size())
	# Outside terrain can be bigger than the playable cave. Start stitching
	# from the surface at the actual spawn, even on stacked floors.
	if roots.size() > 1 and not cache_id.is_empty():
		var best := INF
		var seed := -1
		for i in polygons:
			var face := navmesh.get_polygon(i)
			for j in range(2, face.size()):
				var near: Variant = Geometry3D.ray_intersects_triangle(spawn_anchor + Vector3.UP * 100, Vector3.DOWN,
					verts[face[0]], verts[face[j-1]], verts[face[j]])
				if near == null:
					continue
				var distance := spawn_anchor.distance_squared_to(near)
				if distance < best:
					best = distance
					seed = i
		var home: int = _uf_root(par, seed) if seed >= 0 else roots[0]
		roots.erase(home)
		roots.push_front(home)
	var parts := []
	for r in roots:
		parts.append((groups[r] as Dictionary).keys())
	if parts.size() < 2:
		print("NAV_STITCH parts=1 links=0")
		_store_stitch_cache(signature, endpoints, parts.size(), 0)
		_load_phase("nav.stitch", started)
		return
	var body: Array = (parts[0] as Array).duplicate()
	# Bucket the connected body spatially: comparing every vertex of every piece
	# against the whole body was quadratic and cost 10-20 s on the big maps.
	var gcell := 1.6
	var buckets := {}
	for vb in body:
		var bp: Vector3 = verts[int(vb)]
		var bk := Vector3i(floori(bp.x / gcell), floori(bp.y / gcell), floori(bp.z / gcell))
		if not buckets.has(bk):
			buckets[bk] = []
		(buckets[bk] as Array).append(int(vb))
	var rest: Array = []
	for i in range(1, parts.size()):
		rest.append(parts[i])
	var remaining_roots := roots.slice(1)
	var connected := {roots[0]: true}
	var links := 0
	var rings := int(ceil(stitch_max_gap / gcell)) + 1
	while not rest.is_empty():
		var best_d := INF
		var best_i := -1
		var best_a := Vector3.ZERO
		var best_b := Vector3.ZERO
		for i in rest.size():
			for va in (rest[i] as Array):
				var pa: Vector3 = verts[int(va)]
				var ck := Vector3i(floori(pa.x / gcell), floori(pa.y / gcell), floori(pa.z / gcell))
				for dy in range(-rings, rings + 1):
					for dz in range(-rings, rings + 1):
						for dx in range(-rings, rings + 1):
							var k2 := Vector3i(ck.x + dx, ck.y + dy, ck.z + dz)
							if not buckets.has(k2):
								continue
							for vb in (buckets[k2] as Array):
								var d: float = pa.distance_squared_to(verts[int(vb)])
								if d < best_d:
									best_d = d
									best_i = i
									best_a = pa
									best_b = verts[int(vb)]
		if best_i < 0:
			break
		var gap := sqrt(best_d)
		# A shared corner has no walking width. A zero-length link snaps
		# both endpoints onto the same polygon (Second City cliff pocket).
		if gap < .001 or gap > stitch_max_gap or absf(best_a.y - best_b.y) > stitch_max_rise:
			remaining_roots.remove_at(best_i)
			rest.remove_at(best_i)
			continue
		# A link is a step, never a ford: joining two banks across a narrow
		# channel is what made paths walk the river instead of using the bridge
		# standing right next to them.
		# ...except at a bridge, where spanning water is the whole point.  Vetoing
		# every water-crossing link is what left each deck joined to land on one
		# side only, so clicking the bridge walked the player into the river.
		if _over_water((best_a.x + best_b.x) * 0.5, (best_a.z + best_b.z) * 0.5) \
				and not _near_bridge((best_a.x + best_b.x) * 0.5, (best_a.z + best_b.z) * 0.5):
			remaining_roots.remove_at(best_i)
			rest.remove_at(best_i)
			continue
		_add_stitch_link(links, best_a, best_b)
		endpoints.append(best_a)
		endpoints.append(best_b)
		links += 1
		for vb in (rest[best_i] as Array):
			var bp2: Vector3 = verts[int(vb)]
			var bk2 := Vector3i(floori(bp2.x / gcell), floori(bp2.y / gcell), floori(bp2.z / gcell))
			if not buckets.has(bk2):
				buckets[bk2] = []
			(buckets[bk2] as Array).append(int(vb))
		connected[remaining_roots.pop_at(best_i)] = true
		body.append_array(rest[best_i] as Array)
		rest.remove_at(best_i)
	# Match the server export: isolated roofs and sealed pockets are not
	# click destinations. Preserve pieces reached by a safe seam link.
	if not cache_id.is_empty() and connected.size() < parts.size():
		var kept: Array[PackedInt32Array] = []
		for i in polygons:
			if connected.has(_uf_root(par, i)):
				kept.append(navmesh.get_polygon(i))
		navmesh.clear_polygons()
		for face in kept:
			navmesh.add_polygon(face)
		print("NAV_PRUNE isolated=", polygons - kept.size())
		polygons = kept.size()
		nav_cells = _area_cells()
		signature = _stitch_signature(verts)
		parts.resize(connected.size())
	print("NAV_STITCH parts=%d links=%d unreached=%d" % [parts.size(), links, parts.size()-links-1])
	_store_stitch_cache(signature, endpoints, parts.size(), parts.size()-links-1)
	_load_phase("nav.stitch", started)


func _uf_root(par: PackedInt32Array, i: int) -> int:
	var x := i
	while par[x] != x:
		par[x] = par[par[x]]
		x = par[x]
	return x


## True when this spot is inside the water footprint.
func _over_water(x: float, z: float) -> bool:
	if supplied_water.size() != GRID * GRID:
		return false
	var i := int(round(x + HALF))
	var j := int(round(z + HALF))
	if i < 0 or j < 0 or i >= GRID or j >= GRID:
		return false
	for dz in [-1, 0, 1]:
		for dx in [-1, 0, 1]:
			var ii: int = i + dx
			var jj: int = j + dz
			if ii >= 0 and jj >= 0 and ii < GRID and jj < GRID \
					and supplied_water[jj * GRID + ii] != 0:
				return true
	return false


## Write quads wherever solid ground exists but the navmesh does not.
##
## The baked mesh has holes where the rasteriser dropped contours -- in front of
## the stone stairs, for instance -- and an open hole cannot be filled by
## bridging edges because there is no loop to bridge.  Ground is sampled with
## downward rays instead, and only the uncovered cells are emitted, so the
## result can be merged into an edited navmesh without duplicating faces.
func dump_gap_patch(path: String, step := 0.5) -> bool:
	if navmesh == null or polygons <= 0:
		return false
	var verts := navmesh.get_vertices()
	var lo := Vector3(INF, INF, INF)
	var hi := Vector3(-INF, -INF, -INF)
	for v in verts:
		lo = Vector3(minf(lo.x, v.x), minf(lo.y, v.y), minf(lo.z, v.z))
		hi = Vector3(maxf(hi.x, v.x), maxf(hi.y, v.y), maxf(hi.z, v.z))
	lo -= Vector3(6, 0, 6)
	hi += Vector3(6, 0, 6)
	# Rasterise the existing navmesh so covered cells are skipped.
	var nx := int(ceil((hi.x - lo.x) / step)) + 1
	var nz := int(ceil((hi.z - lo.z) / step)) + 1
	var covered := PackedByteArray()
	covered.resize(nx * nz)
	covered.fill(0)
	for pi in polygons:
		var poly := navmesh.get_polygon(pi)
		for j in range(1, poly.size() - 1):
			var a := verts[int(poly[0])]
			var b := verts[int(poly[j])]
			var c := verts[int(poly[j + 1])]
			var minx := minf(a.x, minf(b.x, c.x))
			var maxx := maxf(a.x, maxf(b.x, c.x))
			var minz := minf(a.z, minf(b.z, c.z))
			var maxz := maxf(a.z, maxf(b.z, c.z))
			var d := (b.z - c.z) * (a.x - c.x) + (c.x - b.x) * (a.z - c.z)
			if absf(d) < 1.0e-9:
				continue
			for gz in range(int(floor((minz - lo.z) / step)), int(ceil((maxz - lo.z) / step)) + 1):
				for gx in range(int(floor((minx - lo.x) / step)), int(ceil((maxx - lo.x) / step)) + 1):
					if gx < 0 or gz < 0 or gx >= nx or gz >= nz:
						continue
					var px := lo.x + gx * step
					var pz := lo.z + gz * step
					var w1 := ((b.z - c.z) * (px - c.x) + (c.x - b.x) * (pz - c.z)) / d
					var w2 := ((c.z - a.z) * (px - c.x) + (a.x - c.x) * (pz - c.z)) / d
					if w1 < -0.02 or w2 < -0.02 or (1.0 - w1 - w2) < -0.02:
						continue
					covered[gz * nx + gx] = 1
	# Only grow the mesh near what already exists: a gap in front of a staircase
	# is a few cells wide, whereas a rooftop is metres away and must stay out.
	var dist := PackedInt32Array()
	dist.resize(nx * nz)
	dist.fill(-1)
	var queue: Array = []
	for i in covered.size():
		if covered[i] != 0:
			dist[i] = 0
			queue.append(i)
	var head := 0
	while head < queue.size():
		var cur: int = queue[head]
		head += 1
		var cx := cur % nx
		var cz := cur / nx
		for d in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
			var nxp: int = cx + d.x
			var nzp: int = cz + d.y
			if nxp < 0 or nzp < 0 or nxp >= nx or nzp >= nz:
				continue
			var ni := nzp * nx + nxp
			if dist[ni] == -1:
				dist[ni] = dist[cur] + 1
				queue.append(ni)
	var reach_cells := int(ceil(3.0 / step))
	var space := get_world_3d().direct_space_state
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f == null:
		push_error("nav: cannot write %s" % path)
		return false
	var quads := 0
	var cells := 0
	for gz in nz:
		for gx in nx:
			if covered[gz * nx + gx] != 0:
				continue
			if dist[gz * nx + gx] < 0 or dist[gz * nx + gx] > reach_cells:
				continue
			var px := lo.x + gx * step
			var pz := lo.z + gz * step
			if _over_water(px, pz):
				continue
			var from := Vector3(px, hi.y + 6.0, pz)
			var to := Vector3(px, lo.y - 6.0, pz)
			var q := PhysicsRayQueryParameters3D.create(from, to, 3)
			var hit := space.intersect_ray(q)
			if hit.is_empty():
				continue
			var nrm: Vector3 = hit.get("normal", Vector3.UP)
			if nrm.y < 0.55:
				continue
			var col = hit.get("collider")
			var cname := String((col as Node).name) if col is Node else ""
			# Foliage and loose props are not floor, however flat their tops are.
			if cname.contains("Vegetation") or cname.contains("Props"):
				continue
			var y: float = (hit["position"] as Vector3).y
			cells += 1
			var h := step * 0.5
			var p00 := Vector3(px - h, y, pz - h)
			var p10 := Vector3(px + h, y, pz - h)
			var p11 := Vector3(px + h, y, pz + h)
			var p01 := Vector3(px - h, y, pz + h)
			for v in [p00, p10, p11, p01]:
				f.store_line("v %.3f %.3f %.3f" % [v.x, v.y, v.z])
			var b := quads * 4
			f.store_line("f %d %d %d" % [b + 1, b + 2, b + 3])
			f.store_line("f %d %d %d" % [b + 1, b + 3, b + 4])
			quads += 1
	f.close()
	print("NAVPATCH cells=%d quads=%d -> %s" % [cells, quads, path])
	return quads > 0


## Emit a continuous heightfield navmesh for the whole map.
##
## This game is 2.5D: one walkable level per area, reached by steps and ramps.
## The recast bake keeps splitting that surface into islands because it works on
## contours, so instead the floor is sampled on a grid and emitted as one
## connected sheet.  Stairs become a ramp of 0.5 m cells, which the bake climbs
## with agent_max_climb, and there are no seams to stitch.
func dump_heightnav(path: String, step := 0.5) -> bool:
	var space := get_world_3d().direct_space_state
	# Bound the sample by the existing navmesh so each map keeps its own extent.
	var lo := Vector3(INF, INF, INF)
	var hi := Vector3(-INF, -INF, -INF)
	for v in navmesh.get_vertices():
		lo = Vector3(minf(lo.x, v.x), minf(lo.y, v.y), minf(lo.z, v.z))
		hi = Vector3(maxf(hi.x, v.x), maxf(hi.y, v.y), maxf(hi.z, v.z))
	lo = Vector3(lo.x - 4.0, lo.y - 2.0, lo.z - 4.0)
	hi = Vector3(hi.x + 4.0, hi.y + 24.0, hi.z + 4.0)
	var nx := int(ceil((hi.x - lo.x) / step)) + 1
	var nz := int(ceil((hi.z - lo.z) / step)) + 1
	var ok := PackedByteArray()
	ok.resize(nx * nz)
	ok.fill(0)
	var ys := PackedFloat32Array()
	ys.resize(nx * nz)
	ys.fill(NAN)
	for gz in nz:
		for gx in nx:
			var px := lo.x + gx * step
			var pz := lo.z + gz * step
			# Never sample water as ground, including beside a bridge.  Exempting
			# bridges here painted a walkable strip of river along every deck, and
			# paths stepped off the side straight into it.  Decks come from their
			# own collision geometry, so they need no exception.
			var on_water := _over_water(px, pz)
			var q := PhysicsRayQueryParameters3D.create(
				Vector3(px, hi.y, pz), Vector3(px, lo.y, pz), 3)
			var hit := space.intersect_ray(q)
			if hit.is_empty():
				continue
			# A bridge carries its arch and railings in a Solid_*Props* body that
			# sits directly above the walkable deck, so the first hit is a roof and
			# the deck beneath it was never sampled -- the hole the player stands
			# in at each bridge mouth.  Drop below the obstruction and look again;
			# trees are left alone because their canopy has nothing walkable under
			# it worth joining.
			for attempt in 3:
				var nrm0: Vector3 = hit.get("normal", Vector3.UP)
				var col0 = hit.get("collider")
				var nm0 := String((col0 as Node).name) if col0 is Node else ""
				if not nm0.contains("Props") or nrm0.y < 0.55:
					break
				var hp0: Vector3 = hit["position"]
				var q2 := PhysicsRayQueryParameters3D.create(
					Vector3(px, hp0.y - 0.06, pz), Vector3(px, lo.y, pz), 3)
				var deeper: Dictionary = space.intersect_ray(q2)
				if deeper.is_empty():
					break
				var nm1 := String(((deeper.get("collider") as Node)).name) \
						if deeper.get("collider") is Node else ""
				if not (nm1.begins_with("Walkable") or nm1.contains("Ground")):
					break
				hit = deeper
			var nrm: Vector3 = hit.get("normal", Vector3.UP)
			if nrm.y < 0.55:
				continue
			var col = hit.get("collider")
			var cname := String((col as Node).name) if col is Node else ""
			if cname.contains("Vegetation") or cname.contains("Props"):
				continue
			# Water is not floor -- except where a bridge deck spans it.  Decks are
			# layer-1 Walkable_* bodies, which is exactly the surface a swamp map
			# needs; rejecting them starved wetlands down to its dry islands.
			if on_water and not (cname.begins_with("Walkable") \
					and (col as CollisionObject3D).collision_layer & 1):
				continue
			ok[gz * nx + gx] = 1
			ys[gz * nx + gx] = (hit["position"] as Vector3).y
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f == null:
		push_error("nav: cannot write %s" % path)
		return false
	var base := 0
	var quads := 0
	for gz in nz - 1:
		for gx in nx - 1:
			var i00 := gz * nx + gx
			var i10 := gz * nx + gx + 1
			var i01 := (gz + 1) * nx + gx
			var i11 := (gz + 1) * nx + gx + 1
			if ok[i00] == 0 or ok[i10] == 0 or ok[i01] == 0 or ok[i11] == 0:
				continue
			var x0 := lo.x + gx * step
			var x1 := x0 + step
			var z0 := lo.z + gz * step
			var z1 := z0 + step
			var p00 := Vector3(x0, ys[i00], z0)
			var p10 := Vector3(x1, ys[i10], z0)
			var p01 := Vector3(x0, ys[i01], z1)
			var p11 := Vector3(x1, ys[i11], z1)
			for v in [p00, p10, p11, p01]:
				f.store_line("v %.3f %.3f %.3f" % [v.x, v.y, v.z])
			var b := base * 4
			f.store_line("f %d %d %d" % [b + 1, b + 2, b + 3])
			f.store_line("f %d %d %d" % [b + 1, b + 3, b + 4])
			base += 1
			quads += 1
	# Bridge decks are walkable by definition, so take their collision faces as
	# floor instead of hoping a downward ray finds them under the arch, over the
	# water, or beside a boulder.  Rays stay for open ground; declared walkable
	# surfaces are added as they are.
	var extra := 0
	if _map != null:
		for body in _map.find_children("Walkable_*", "StaticBody3D", true, false):
			var xf: Transform3D = (body as Node3D).global_transform
			for ch in body.get_children():
				var cs := ch as CollisionShape3D
				if cs == null or cs.shape == null:
					continue
				var shape := cs.shape as ConcavePolygonShape3D
				if shape == null:
					continue
				var fs := shape.get_faces()
				var sx := cs.transform
				for k in range(0, fs.size() - 2, 3):
					var a: Vector3 = xf * (sx * fs[k])
					var b: Vector3 = xf * (sx * fs[k + 1])
					var c: Vector3 = xf * (sx * fs[k + 2])
					var n := (b - a).cross(c - a)
					if n.length_squared() < 1.0e-10:
						continue
					if absf(n.normalized().y) < 0.55:
						continue
					for v in [a, b, c]:
						f.store_line("v %.3f %.3f %.3f" % [v.x, v.y, v.z])
					# Recast reads winding opposite to cross(b-a, c-a), so an upward
					# collision face must be emitted reversed or the whole deck is
					# treated as a ceiling and dropped from the bake.
					var base2 := (quads + extra) * 3
					if n.normalized().y > 0.0:
						f.store_line("f %d %d %d" % [base2 + 1, base2 + 3, base2 + 2])
					else:
						f.store_line("f %d %d %d" % [base2 + 1, base2 + 2, base2 + 3])
					extra += 1
	f.close()
	print("NAVHEIGHT step=%.2f quads=%d deck_tris=%d -> %s" % [step, quads, extra, path])
	return quads > 0


func _ready() -> void:
	# The player controller looks the nav up by group to veto steps into water.
	add_to_group("nav_world")
