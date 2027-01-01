extends SceneTree
## Offline only. Run through server/run.sh, with town furniture enabled.
const STEP := 0.5
const MAGIC := 0x4e415631 # NAV1, big endian
var game
var rails: Array[PackedVector2Array] = []
var points := PackedVector3Array()
var rows := {}
var columns := {}
var neighbors := PackedInt32Array()
var locations := {}
var floors := PackedInt32Array()
var region: String
var scenery := {} # Cells inside trunks, boulders and gravestones without collision.
var space: PhysicsDirectSpaceState3D
var clearance := PhysicsShapeQueryParameters3D.new()
var ray := PhysicsRayQueryParameters3D.new()

func _initialize() -> void:
	run.call_deferred()

func _services_ready() -> bool:
	return game.town_services.bodies.has(108)

func run() -> void:
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 600:
		await physics_frame
		if game.links_ready and game.town_services != null and _services_ready() and NavigationServer3D.map_get_iteration_id(game.nav.map_rid())>0:
			break
		OS.delay_msec(3)
	region = game.nav.cache_id
	if not game.links_ready or region != root.get_node("RegionState").current_id() or game.town_services==null or not _services_ready():
		push_error("Missing playable map or service geometry")
		quit(1)
		return
	if region=="town" and game.nav.marker_obstacles.size()!=1:
		push_error("Only the teleporter belongs to the baked ground")
		quit(1)
		return
	# Stations move with the server's layout, so their boxes block nothing here.
	for id in game.town_services.bodies:
		if id != 108:
			game.town_services.bodies[id].collision_layer = 0
	await physics_frame
	await physics_frame
	space = root.world_3d.direct_space_state
	if region=="wetlands":
		# The rail triangles face inward. A capsule probe on the other side
		# can miss them. Reserve both sides including the end posts.
		var faces := preload("res://scripts/wetland_spans.gd").faces(false,true)
		for i in range(0,faces.size(),6):
			var a := faces[i]
			var b := faces[i+1]
			rails.append(PackedVector2Array([Vector2(a.x,a.z),Vector2(b.x,b.z)]))
	if region=="graveyard":
		_mark_scenery()
	ray.collision_mask = 1
	# Recast can simplify the edge of a deck across a rail. Probe the actual
	# player footprint against solids, including narrow passages.
	var capsule := game.player.get_node("Collision").shape.duplicate() as CapsuleShape3D
	# Allow stepping over low trim, with the head still at full height.
	capsule.height -= 0.32
	clearance.shape = capsule
	clearance.collision_mask = 2
	var mesh: NavigationMesh = game.nav.navmesh
	points = mesh.vertices
	for i in points.size():
		points[i] = game.nav.region.to_global(points[i])
	# Convex nav polygons. Slice each at cell centres along both axes.
	for i in mesh.get_polygon_count():
		var poly := mesh.get_polygon(i)
		slice(poly,0,rows)
		slice(poly,2,columns)
	connect_lines(rows,0)
	connect_lines(columns,2)
	_close_edges(mesh)
	# Half-metre sampling and capsule clearance can split even a connected mesh.
	_keep_spawn_component()
	var output := OS.get_environment("NAV_EXPORT_DIR")
	if output.is_empty():
		output = "res://server/build"
	var file := FileAccess.open(output.path_join(region+".nav"),FileAccess.WRITE)
	if not file or floors.is_empty():
		quit(1)
		return
	file.big_endian = true
	file.store_32(MAGIC)
	file.store_pascal_string(region)
	file.store_32(roundi(STEP*1000))
	write_point(file,game.player.global_position)
	# Only fixed services belong to the geometry. Villagers have a separate,
	# editable server layout and never carve holes in the street.
	var services: Array = game.town_services.bodies.keys().filter(func(id): return id < 1000 and id != 107) # The blacksmith has an editable post.
	file.store_32(services.size())
	for id in services:
		file.store_32(id)
		write_point(file,game.town_services.bodies[id].global_position)
	file.store_32(floors.size())
	for key: Vector3i in locations:
		var index: int = locations[key]
		if index<0:
			continue
		file.store_32(key.x)
		file.store_32(key.z)
		file.store_32(floors[index])
		for j in 4:
			file.store_32(neighbors[index*4+j])
	# Only publish collision-tested, one-cell crossings. Raw Recast links
	# can lead inside sealed buildings or over a ledge.
	var links := _diagonals()
	file.store_32(links.size()/2)
	for i in range(0,links.size(),2):
		write_point(file,links[i])
		write_point(file,links[i+1])
		file.store_8(1)
	if file.get_error()!=OK:
		quit(1)
		return
	file.close()
	print("EXPORTED ",region," nodes=",floors.size()," links=",links.size()/2)
	game.queue_free()
	var until := Time.get_ticks_msec()+300
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit()

# Drawn trunks and gravestones have no collision. Without this the seam
# repair would fill them in again.
func _mark_scenery() -> void:
	var path: String = game.nav.GRAVE_OBSTACLES
	var shapes: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path))
	for kind in shapes:
		for flat: Array in shapes[kind]:
			var outline := PackedVector2Array()
			for i in range(0,flat.size(),2):
				outline.append(Vector2(flat[i],flat[i+1]))
			for part in Geometry2D.offset_polygon(outline,.3) if kind=="solid" else [outline]:
				var box := Rect2(part[0],Vector2.ZERO)
				for corner in part:
					box = box.expand(corner)
				for x in range(floori(box.position.x/STEP),ceili(box.end.x/STEP)):
					for z in range(floori(box.position.y/STEP),ceili(box.end.y/STEP)):
						if Geometry2D.is_point_in_polygon(Vector2(x+.5,z+.5)*STEP,part):
							scenery[Vector2i(x,z)] = true

func write_point(file: FileAccess,p: Vector3) -> void:
	for v in [p.x,p.z,p.y]:
		file.store_32(roundi(v*1000))

# A scanline can continue through a shared indexed edge only. This avoids
# joining a roof to a floor or crossing even a sub-cell break in a wall.
func slice(poly: PackedInt32Array,axis: int,lines: Dictionary) -> void:
	var cross_axis := 2-axis
	var crossings := {}
	for j in poly.size():
		var a := poly[j-1]
		var b := poly[j]
		var p := points[a]
		var q := points[b]
		var edge := Vector2i(mini(a,b),maxi(a,b))
		if p[cross_axis]>q[cross_axis]:
			var tmp := p
			p = q
			q = tmp
		for k in range(ceili(p[cross_axis]/STEP-0.5),ceili(q[cross_axis]/STEP-0.5)):
			var v := p.lerp(q,((k+0.5)*STEP-p[cross_axis])/(q[cross_axis]-p[cross_axis]))
			if not crossings.has(k):
				crossings[k] = [v,edge]
				continue
			var prev: Array = crossings[k]
			var seg := [prev[0],v,prev[1],edge] if prev[0][axis]<v[axis] else [v,prev[0],edge,prev[1]]
			if not lines.has(k):
				lines[k] = {}
			lines[k][seg[2]] = seg

func connect_lines(lines: Dictionary,axis: int) -> void:
	for k in lines:
		var parts: Dictionary = lines[k]
		var incoming := {}
		for s in parts.values():
			incoming[s[3]] = true
		for edge in parts.keys():
			if incoming.has(edge):
				continue
			var last := -1
			var cursor = edge
			while parts.has(cursor):
				var s: Array = parts[cursor]
				parts.erase(cursor)
				cursor = s[3]
				var a: Vector3 = s[0]
				var b: Vector3 = s[1]
				for i in range(ceili(a[axis]/STEP-0.5),ceili(b[axis]/STEP-0.5)):
					var pos := a.lerp(b,((i+0.5)*STEP-a[axis])/(b[axis]-a[axis]))
					var id := sample(pos)
					if id>=0 and last>=0 and absi(floors[id]-floors[last])<=500:
						neighbors[last*4+axis] = id
						neighbors[id*4+axis+1] = last
					last = id
	lines.clear()

# Scanlines are half open. A grid centre on the far edge or at a vertex
# can be skipped on both axes. Sample these points on the mesh itself.
func _close_edges(mesh: NavigationMesh) -> void:
	for i in mesh.get_polygon_count():
		var poly := mesh.get_polygon(i)
		for j in poly.size():
			var a := points[poly[j-1]]
			var b := points[poly[j]]
			var axis := 0 if absf(a.x-b.x)>absf(a.z-b.z) else 2
			if a[axis] > b[axis]:
				var tmp := a
				a = b
				b = tmp
			if b[axis]-a[axis]<0.00001: continue
			for k in range(ceili(a[axis]/STEP-.50001),floori(b[axis]/STEP-.49999)+1):
				var pos := a.lerp(b,((k+.5)*STEP-a[axis])/(b[axis]-a[axis]))
				var cross := pos[2-axis]/STEP-.5
				if absf(cross-roundf(cross))<.00002:
					sample(pos)
	_repair_seams()

# New samples still require capsule clearance, supported edges and a path
# to spawn. Never replace an existing surface or reach up onto a roof.
func _probe_ground(grid: Dictionary,bounds: Rect2,height: float) -> void:
	for x in range(roundi(bounds.position.x/STEP),roundi(bounds.end.x/STEP)):
		for z in range(roundi(bounds.position.y/STEP),roundi(bounds.end.y/STEP)):
			if grid.has(Vector2i(x,z)): continue
			var p := Vector3((x+.5)*STEP,height,(z+.5)*STEP)
			ray.from = p+Vector3.UP*.4
			ray.to = p-Vector3.UP*.4
			var hit := space.intersect_ray(ray)
			if not hit.is_empty() and hit.normal.y>=.7 and not game.nav.is_water(hit.position):
				var id := _register(hit.position)
				if id>=0: grid[Vector2i(x,z)] = id

const DIRECTIONS := [Vector2i.RIGHT,Vector2i.LEFT,Vector2i.DOWN,Vector2i.UP]

func _point(cell: Vector2i,id: int) -> Vector3:
	return Vector3((cell.x+.5)*STEP,floors[id]*.001,(cell.y+.5)*STEP)

# Find a single fringe of gaps between nearby samples. Do not grow the mesh
# repeatedly into blocked areas, or join ambiguous layers at a bridge.
func _single_layers() -> Dictionary:
	var grid := {}
	for key: Vector3i in locations:
		var id: int = locations[key]
		if id<0: continue
		var cell := Vector2i(key.x,key.z)
		grid[cell] = -1 if grid.has(cell) else id
	return grid

# A* requires both orthogonal routes around each corner. Where that
# conservative test fails, sweep the capsule along the actual diagonal.
func _diagonals() -> PackedVector3Array:
	var grid := _single_layers()
	var links := PackedVector3Array()
	for cell: Vector2i in grid:
		var id: int = grid[cell]
		if id<0: continue
		var east := neighbors[id*4]
		for d in [2,3]:
			var side := neighbors[id*4+d]
			if east>=0 and side>=0 and neighbors[east*4+d]>=0 and neighbors[east*4+d]==neighbors[side*4]:
				continue
			var to: Vector2i = cell+Vector2i.RIGHT+DIRECTIONS[d]
			var other: int = grid.get(to,-1)
			if other<0 or absi(floors[id]-floors[other])>500: continue
			var a := _point(cell,id)
			var b := _point(to,other)
			if _supported(a,b):
				links.append(a)
				links.append(b)
	return links

func _repair_seams() -> void:
	var grid := _single_layers()
	# Recast erodes the ground between the west market stalls and the
	# cemetery clearing. Probe only these locally surveyed floor bands.
	if region=="desert":
		# Recover the seam between the market survey and the new west paving.
		_probe_ground(grid,Rect2(-35,-1.5,4,3),.11)
		_probe_ground(grid,Rect2(-43.5,18,1.5,9),.1)
		_probe_ground(grid,Rect2(-42,26,8.5,1),.05)
	if region=="graveyard":
		_probe_ground(grid,Rect2(-83,-34,7.5,9),.2)
	var gaps := {}
	for cell: Vector2i in grid:
		var id: int = grid[cell]
		if id<0: continue
		for d in 4:
			if neighbors[id*4+d]>=0: continue
			var target: Vector2i = cell+DIRECTIONS[d]
			if grid.has(target) or gaps.has(target): continue
			var bracketed := false
			for dx in range(-1,2):
				for dz in range(-1,2):
					var near: int = grid.get(target+Vector2i(dx,dz),-1)
					if near>=0 and absi(floors[near]-floors[id])<=500:
						if dx*DIRECTIONS[d].x+dz*DIRECTIONS[d].y>=0:
							bracketed = true
			if not bracketed: continue
			var p := _point(target,id)
			ray.from = p+Vector3.UP*.45
			ray.to = p-Vector3.UP*.45
			var hit := space.intersect_ray(ray)
			if hit.is_empty() or hit.normal.y<.7: continue
			p = hit.position
			if game.nav.is_water(p): continue
			var other := _register(p)
			if other>=0: gaps[target] = other
	grid.merge(gaps)
	# Probe the surveyed margins after seam filling so they cannot seed a
	# second row of cells towards the rocks or the water. Like other repairs,
	# every new edge below must pass the midpoint and swept capsule checks.
	if region=="dragon_lair":
		# West crystal shelf and the diagonal edge of the east outcrop.
		_probe_ground(grid,Rect2(-28,12.5,4,STEP),0.)
		for i in 3:
			_probe_ground(grid,Rect2(17.5+i*STEP,17.5-i*STEP,STEP,STEP),0.)
	if region=="wetlands":
		# Dry paving at the Lantern Deep approach and the southern bank.
		_probe_ground(grid,Rect2(40,10.5,STEP,STEP),1.)
		_probe_ground(grid,Rect2(-13,15.5,1,STEP),.18)
	for cell: Vector2i in grid:
		var id: int = grid[cell]
		if id<0: continue
		for d in [0,2]:
			if neighbors[id*4+d]>=0: continue
			var next: Vector2i = cell+DIRECTIONS[d]
			var other: int = grid.get(next,-1)
			if other<0 or neighbors[other*4+d+1]>=0 or absi(floors[id]-floors[other])>500: continue
			if not _supported(_point(cell,id),_point(next,other)): continue
			neighbors[id*4+d] = other
			neighbors[other*4+d+1] = id

func _supported(a: Vector3,b: Vector3) -> bool:
	var mid := (a+b)*.5
	if region=="wetlands" and preload("res://scripts/wetland_spans.gd").on_span(mid,3.0):
		for rail in rails:
			var closest := Geometry2D.get_closest_points_between_segments(Vector2(a.x,a.z),Vector2(b.x,b.z),rail[0],rail[1])
			if closest[0].distance_to(closest[1])<clearance.shape.radius: return false
	if region=="wetlands": ray.collision_mask = 3
	ray.from = mid+Vector3.UP*.26
	ray.to = mid-Vector3.UP*.26
	var hit := space.intersect_ray(ray)
	ray.collision_mask = 1
	if hit.is_empty() or game.nav.is_water(hit.position): return false
	# A swept query ignores initial overlaps. Check the centre as well.
	clearance.transform = Transform3D(Basis.IDENTITY,mid+Vector3.UP*1.01)
	if not space.intersect_shape(clearance,1).is_empty(): return false
	clearance.transform = Transform3D(Basis.IDENTITY,a+Vector3.UP*1.01)
	clearance.motion = b-a
	var safe := space.cast_motion(clearance)[0]
	clearance.motion = Vector3.ZERO
	return safe>=1.

func sample(pos: Vector3) -> int:
	# Recast raises baked vertices above the floor. Resolve the real surface
	# locally rather than casting from the sky through a bridge or roof.
	var key := Vector3i(floori(pos.x/STEP),0,floori(pos.z/STEP))
	pos.x = (key.x+0.5)*STEP
	pos.z = (key.z+0.5)*STEP
	ray.from = pos+Vector3.UP*0.36
	ray.to = pos-Vector3.UP*.72
	var hit := space.intersect_ray(ray)
	if hit.is_empty():
		ray.from = pos+Vector3.UP*.85
		ray.to = pos-Vector3.UP*1.1
		hit = space.intersect_ray(ray)
		if hit.is_empty() or hit.normal.y<.65 or game.nav.is_water(hit.position): return -1
	var floor_point: Vector3 = hit.position
	# On Graveyard the sloped chasm skirt and the walkable rim overlap.
	# Pick the top ground in the local band, never the skirt below the rim.
	if region=="graveyard" and absf(pos.x-100.)<2. and absf(pos.z+106.)<3.:
		ray.from = pos+Vector3.UP*.95
		ray.to = floor_point+Vector3.UP*.02
		var upper := space.intersect_ray(ray)
		if not upper.is_empty() and upper.normal.y>.7 and upper.position.y-floor_point.y<=.72:
			floor_point = upper.position
	# On the central stair lane the capsule otherwise hits the preceding riser.
	# Follow the baked ramp over verified treads, keeping the 500 mm edge limit.
	if region=="desert" and absf(pos.x)<1.75 and pos.z>54.6 and pos.z<60.6:
		floor_point.y = maxf(floor_point.y,pos.y-.10)
	# Low walkable props in the marsh sit above layer-one terrain. Retain
	# only tops inside the step budget that the player can stand on.
	if region=="wetlands" and floor_point.y>.07 and not preload("res://scripts/wetland_spans.gd").on_span(floor_point,3.0):
		ray.collision_mask = 2
		ray.from = floor_point+Vector3.UP*.5
		ray.to = floor_point+Vector3.UP*.02
		var prop := space.intersect_ray(ray)
		ray.collision_mask = 1
		if not prop.is_empty() and prop.normal.y>.7 and prop.collider.name.begins_with("Solid_SM_Props"):
			floor_point = prop.position
	return _register(floor_point)

func _register(floor_point: Vector3) -> int:
	var key := Vector3i(floori(floor_point.x/STEP),0,floori(floor_point.z/STEP))
	if region=="wetlands" and floor_point.y<=0.07:
		return -1
	key.y = roundi(floor_point.y*1000)
	if locations.has(key):
		return locations[key]
	if scenery.has(Vector2i(key.x,key.z)):
		locations[key] = -1
		return -1
	if region=="wetlands" and preload("res://scripts/wetland_spans.gd").on_span(floor_point,2.7):
		var spot := Vector2(floor_point.x,floor_point.z)
		for rail in rails:
			if spot.distance_to(Geometry2D.get_closest_point_to_segment(spot,rail[0],rail[1]))<clearance.shape.radius:
				locations[key] = -1
				return -1
	clearance.transform = Transform3D(Basis.IDENTITY,floor_point+Vector3.UP*1.01)
	var blockers := space.intersect_shape(clearance,1)
	if not blockers.is_empty():
		locations[key] = -1
		return -1
	var id := floors.size()
	locations[key] = id
	floors.append(key.y)
	neighbors.append_array([-1,-1,-1,-1])
	return id

# Only export terrain connected to spawn, excluding isolated pockets behind
# perimeter rocks, courtyard walls and other unreachable geometry.
func _keep_spawn_component() -> void:
	var spawn: Vector3 = game.player.global_position
	var best := INF
	var start := -1
	for key: Vector3i in locations:
		if locations[key] < 0:
			continue
		var point := Vector3((key.x+.5)*STEP,key.y*.001,(key.z+.5)*STEP)
		var distance := point.distance_squared_to(spawn)
		if distance < best:
			best = distance
			start = locations[key]
	if start < 0:
		return
	var pending := [start]
	var mapped := PackedInt32Array()
	mapped.resize(floors.size())
	mapped.fill(-1)
	mapped[start] = 0
	while pending:
		var id: int = pending.pop_back()
		for j in 4:
			var other := neighbors[id*4+j]
			if other >= 0 and mapped[other] < 0:
				mapped[other] = 0
				pending.append(other)
	var count := 0
	for i in mapped.size():
		if mapped[i] >= 0:
			mapped[i] = count
			count += 1
	for key in locations:
		var old: int = locations[key]
		if old >= 0:
			locations[key] = mapped[old]
	for old in mapped.size():
		var dest := mapped[old]
		if dest < 0:
			continue
		floors[dest] = floors[old]
		for j in 4:
			var other := neighbors[old*4+j]
			neighbors[dest*4+j] = mapped[other] if other >= 0 else -1
	floors.resize(count)
	neighbors.resize(count*4)
