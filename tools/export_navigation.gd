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
var space: PhysicsDirectSpaceState3D
var clearance := PhysicsShapeQueryParameters3D.new()
var ray := PhysicsRayQueryParameters3D.new()

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 600:
		await physics_frame
		if game.links_ready and game.town_services != null and game.town_services.bodies.has(108) and NavigationServer3D.map_get_iteration_id(game.nav.map_rid())>0:
			break
		OS.delay_msec(3)
	region = game.nav.cache_id
	if not game.links_ready or region != root.get_node("RegionState").current_id() or game.town_services==null or not game.town_services.bodies.has(108):
		push_error("Missing playable map or service geometry")
		quit(1)
		return
	if region=="town" and game.nav.marker_obstacles.size()!=18:
		push_error("Town furniture was not baked")
		quit(1)
		return
	space = root.world_3d.direct_space_state
	if region=="wetlands":
		# The rail triangles face inward. A capsule probe on the other side
		# can miss them. Reserve both sides including the end posts.
		var faces := preload("res://scripts/wetland_spans.gd").faces(false,true)
		for i in range(0,faces.size(),6):
			var a := faces[i]
			var b := faces[i+1]
			rails.append(PackedVector2Array([Vector2(a.x,a.z),Vector2(b.x,b.z)]))
	ray.collision_mask = 1
	# Recast can simplify the edge of a deck across a rail. Probe the actual
	# player capsule against solids with a small allowance for steering.
	var capsule := game.player.get_node("Collision").shape.duplicate() as CapsuleShape3D
	capsule.radius += 0.04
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
	var services: Array = game.town_services.bodies.keys().filter(func(id): return id < 1000)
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
	# Keep exceptional gap links separate from ordinary walking edges.
	var links = game.nav.find_children("*","NavigationLink3D",true,false)
	if region in ["sobioor","pines"]:
		links.clear()
	file.store_32(links.size())
	for link: NavigationLink3D in links:
		write_point(file,link.to_global(link.start_position))
		write_point(file,link.to_global(link.end_position))
		file.store_8(int(link.bidirectional))
	if file.get_error()!=OK:
		quit(1)
		return
	file.close()
	print("EXPORTED ",region," nodes=",floors.size()," links=",links.size())
	game.queue_free()
	var until := Time.get_ticks_msec()+300
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit()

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

func sample(pos: Vector3) -> int:
	# Recast raises baked vertices above the floor. Resolve the real surface
	# locally rather than casting from the sky through a bridge or roof.
	var key := Vector3i(floori(pos.x/STEP),0,floori(pos.z/STEP))
	pos.x = (key.x+0.5)*STEP
	pos.z = (key.z+0.5)*STEP
	ray.from = pos+Vector3.UP*0.36
	ray.to = pos-Vector3.UP*0.72
	var hit := space.intersect_ray(ray)
	if hit.is_empty():
		return -1
	var floor_point: Vector3 = hit.position
	# On the central stair lane the capsule otherwise hits the preceding riser.
	# Follow the baked ramp over verified treads, keeping the 500 mm edge limit.
	if region=="desert" and absf(pos.x)<1.75 and pos.z>54.6 and pos.z<60.6:
		floor_point.y = maxf(floor_point.y,pos.y-.10)
	if region=="wetlands" and floor_point.y<=0.07:
		return -1
	key.y = roundi(floor_point.y*1000)
	if locations.has(key):
		return locations[key]
	if region=="wetlands" and preload("res://scripts/wetland_spans.gd").on_span(floor_point,2.7):
		var spot := Vector2(floor_point.x,floor_point.z)
		for rail in rails:
			if spot.distance_to(Geometry2D.get_closest_point_to_segment(spot,rail[0],rail[1]))<0.49:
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
