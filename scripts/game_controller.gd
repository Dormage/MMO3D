extends Node3D
## Top-down click-to-move RPG controller.
##  * bakes a NavigationRegion3D over the walkable terrain (nav_world.gd);
##  * moves the existing CharacterBody3D along NavigationAgent3D paths;
##  * owns the fixed 60-degree isometric follow camera and mouse-wheel zoom.
## Collision, slope limits and bridges are still the player controller's job.

const NavWorld := preload("res://scripts/nav_world.gd")
const CAM_PITCH_DEG := 60.0
const CAM_MIN_DIST := 18.0
const CAM_MAX_DIST := 26.0
const CAM_START_DIST := 22.0
const CAM_YAW_DEG := 0.0
const CAM_FOV := 52.0
const LAIR_FOV := 68.0
## The lair's boss is ten metres tall. At the fixed 60-degree RPG pitch the
## south wall pulls the camera in so tightly that only the dragon's feet fit;
## aim the view above the player so the chest and head stay in frame.
const LAIR_LOOK_UP := 5.7
## The boss framing looks 5.7 m above the player so a ten-metre dragon fits in
## frame.  In the new nine-metre-deep vestibule that puts the player below the
## bottom edge; ease the aim down while the portal is behind the player, but
## keep the doorway in frame, and blend back to the boss framing as the player
## enters the south arena (complete by z 31).  Godot z 31-38 spans the safe side
## of the doorway and the arrival point.
const LAIR_ROOM_LOOK_UP := 3.5
const LAIR_ROOM_LOOK_BLEND_FROM_Z := 31.0
const LAIR_ROOM_LOOK_BLEND_TO_Z := 38.0
## The portal vestibule is shallow, and the obsidian portal sits 0.9 m inside
## its south wall.  Keep the fixed follow camera north of the portal ring even
## when the player stands at the arrival point, otherwise the camera backs out
## through the portal, the view-cutaway shaves the cave shell, and the arrival
## frame goes black.  The normal cave still uses the collision pull-in below.
const LAIR_CAMERA_MAX_Z := 42.2
var _zoom_distance := CAM_START_DIST
const WATER_GRID := 163
const WATER_HALF := 81.5

var map: Node3D
var player: CharacterBody3D
var equipment_panel: CanvasLayer
var loot_view: Node3D
var town_services: CanvasLayer
var combat: Node3D
var cutaway: Node

func pick_world(ray: PhysicsRayQueryParameters3D) -> Dictionary:
	if cutaway != null and not free_cam:
		return cutaway.pick(ray)
	return player.get_world_3d().direct_space_state.intersect_ray(ray)

## How far from the navmesh a floor may be and still take a click.
const CLICK_REACH := 0.9

## Ground under the cursor. Walls, roofs and wall tops nobody can stand on let
## the click through to the first walkable spot behind them. Returns the first
## thing hit when there is no such spot, and "blocked" when it takes no click.
func pick_ground(screen: Vector2) -> Dictionary:
	var from := camera.project_ray_origin(screen)
	var dir := camera.project_ray_normal(screen)
	var ray := PhysicsRayQueryParameters3D.create(from, from + dir * 800.0, 3)
	ray.exclude = [player.get_rid()]
	var first := {}
	for step in 16:
		var hit := pick_world(ray)
		if hit.is_empty():
			break
		var body := hit["collider"] as CollisionObject3D
		var solid := body != null and (body.collision_layer & 2) != 0
		# Buildings come as solid parts and level "Walkable" parts, which
		# include their roofs. All other ground hides what is below it.
		var ground := not solid and not String(hit["collider"].name).begins_with("Walkable_")
		if first.is_empty():
			first = hit
			first["blocked"] = solid
			if ground:
				return first
		var p: Vector3 = hit["position"]
		if (not solid or hit["normal"].y >= 0.6) and p.distance_to(nav.call("closest", p)) <= CLICK_REACH:
			hit["blocked"] = false
			return hit
		if ground:
			break
		# Keep the body: a deck can be part of the same mesh as the wall.
		ray.from = p + dir * 0.05
	return first

var nav: Node3D
var camera: Camera3D
var focus := Vector3.ZERO
var _follow := preload("res://scripts/camera_follow.gd").new()
var cam_dist := CAM_START_DIST
var _water: PackedByteArray
var _building_rects: Array = []
var _last_click := {}
var links_ready := false
var world_map: Control
var _paths := 0
var _rejected := 0
var real_clicks := 0
var real_moves := 0
var _route_root: Node3D
var _route_path := PackedVector3Array()
var _route_lengths := PackedFloat64Array()
var _route_previous := Vector3.ZERO
var _route_distance := 0.0
var _route_segment := 0
var _route_batches: Array[MultiMesh] = []
var _route_line: ImmediateMesh
var _route_ink: Material
var _route_request := -1
var _route_active := false
var _route_actor: Node3D
var _route_goal := Vector3.ZERO
var _route_refresh := 0.0
var _route_grace := 0.0
var cursor_overlay: Control
var click_debug: Label
var _click_last_event := 0
var _input_clicks := 0
var _unhandled_clicks := 0
var _click_start := Vector3.ZERO
var _click_check := 0.0
var _click_waiting := false
var _click_stage := {}
var hover_ring: Node3D
var _debug_hover := Vector2(-1, -1)
var _hover_clock := 0.0
var free_cam := false
var free_speed := 14.0
var _free_yaw := 0.0
var _free_pitch := -0.20
var _free_drag := false
var _free_return := 0.0
var _free_from_pos := Vector3.ZERO
var _free_to_pos := Vector3.ZERO
var _free_from_quat := Quaternion()
var _free_to_quat := Quaternion()



# Render just the 3D scene at a lower resolution on dense laptop displays.
# Keep the canvas, text, cursor and input coordinates at native resolution.
static var _quality := 0
static var _quality_initialized := false
const QUALITY_NAMES := ["Medium", "Low", "High"]

var _adaptive_scenery := false
var _scenery_region := ""
var _cover_patches: Array[Node] = []
var _actor_view_clock := 0.0

func _apply_scenery_quality() -> void:
	if not _adaptive_scenery:
		return
	var native := _quality == 2
	if _scenery_region == "town":
		get_tree().call_group(&"town_scenery", &"set_quality", _quality, free_cam)
	elif _scenery_region == "ruins2":
		get_tree().call_group(&"city_scenery", &"set_quality", _quality, free_cam)
	elif _scenery_region == "desert":
		get_tree().call_group(&"bazaar_scenery", &"set_quality", _quality, free_cam)
	elif _scenery_region == "wetlands":
		get_tree().call_group(&"wetland_scenery", &"set_quality", _quality, free_cam)
	elif _scenery_region == "dragon_lair":
		get_tree().call_group(&"dragon_lair_scenery", &"set_quality", _quality, free_cam)
	elif _scenery_region == "sobioor":
		get_tree().set_group(&"sobioor_extra", &"visible", _quality != 1)
	elif _scenery_region == "graveyard":
		get_tree().set_group(&"grave_extra", &"visible", _quality != 1)
	else:
		get_tree().set_group(&"aerie_extra", &"visible", _quality != 1)
		get_tree().call_group(&"aerie_lights", &"set_local_lights", _quality != 1)
	var sun := get_tree().root.find_child("SkySun",true,false) as DirectionalLight3D
	if sun and not OS.get_cmdline_user_args().has("--long-shadows"):
		sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS if native else DirectionalLight3D.SHADOW_ORTHOGONAL
		sun.directional_shadow_max_distance = [46.0,40.0,58.0][_quality]
	var cover_bias: float = [0.42,0.25,0.7][_quality] if _scenery_region == "graveyard" else [0.55,0.35,1.0][_quality]
	for patch: GeometryInstance3D in _cover_patches:
		patch.lod_bias = cover_bias
		patch.visibility_range_end = 0.0 if free_cam or native else (50.0 if _quality == 0 else 42.0)
	var lens := get_node_or_null("/root/Atmosphere/AtmospherePost/LensPost") as ColorRect
	if lens:
		lens.material.set_shader_parameter("simple_lens",not native)


func _update_actor_view(delta: float) -> void:
	_actor_view_clock -= delta
	if _actor_view_clock > 0.0 and not free_cam:
		return
	_actor_view_clock = 0.12
	var planes := camera.get_frustum()
	for actor in get_tree().get_nodes_in_group("population"):
		if actor is PopulationActor:
			actor.update_model_visibility(planes)


func set_quality(level: int) -> void:
	_quality = level
	Controls.quality = level
	Controls.save()
	_update_resolution()


func _update_resolution() -> void:
	var vp := get_viewport()
	var pixels := get_window().size
	var ceiling: float = [2560.0,1920.0,0.0][_quality]
	vp.scaling_3d_scale = clampf(ceiling/maxf(pixels.x,pixels.y),0.5,1.0) if ceiling > 0.0 and pixels.x > 0 else 1.0
	if _quality==1:
		vp.scaling_3d_scale = minf(.8,vp.scaling_3d_scale)
	if Atmosphere._sun:
		Atmosphere._sun.shadow_enabled = Atmosphere.sun_shadows and _quality!=1
	if Atmosphere._env:
		Atmosphere._env.glow_enabled = Atmosphere.glow_enabled and _quality!=1
		Atmosphere._env.ssao_enabled = Atmosphere.ssao_enabled and _quality!=1
		Atmosphere._env.ssil_enabled = Atmosphere.ssil_enabled and _quality==2 and RenderingServer.get_current_rendering_method()=="forward_plus"
	_apply_scenery_quality()


func _ready() -> void:
	if DisplayServer.get_name() != "headless":
		if not _quality_initialized:
			_quality_initialized = true
			if OS.get_cmdline_user_args().has("--native-3d"):
				Controls.quality = 2
			elif OS.get_cmdline_user_args().has("--performance-3d"):
				Controls.quality = 1
		# The login screens may have changed it since the last world.
		_quality = Controls.quality
		get_viewport().size_changed.connect(_update_resolution)
		_update_resolution()
	process_physics_priority = 100
	map = get_node_or_null("Map") as Node3D
	player = get_node_or_null("Player") as CharacterBody3D
	if map == null or player == null:
		push_error("game_controller: Map/Player missing")
		return
	RegionState.loading_stage("Preparing", 75)
	var endpoint := RegionState.server_address()
	if not endpoint.is_empty():
		var client := preload("res://scripts/movement_client.gd").new()
		add_child(client)
		client.start(player, endpoint, RegionState.current_id())
	_load_water()
	# Let Map finish its deferred collision/prop setup before carving obstacles.
	for i in 4:
		await get_tree().physics_frame
	# Launch straight into fullscreen when asked: godot --path . -- --fullscreen
	for arg in OS.get_cmdline_user_args():
		if String(arg).to_lower() in ["--fullscreen", "-fullscreen"]:
			get_window().mode = Window.MODE_FULLSCREEN
			break
	nav = NavWorld.new()
	nav.name = "NavWorld"
	# An authored world supplies its own obstacle layout; the procedural
	# flying-islands map keeps map_layout.json.
	if map.has_method("nav_layout_path"):
		nav.set("layout_path", map.call("nav_layout_path"))
	add_child(nav)
	# The region's Map node is not necessarily the node game.tscn hands us: an
	# authored world wraps it.  Look through the subtree for whichever node
	# actually carries the flag.
	var carrier: Node = null
	if map.get("nav_carve_solids") != null:
		carrier = map
	else:
		for n in map.find_children("*", "", true, false):
			if n.get("nav_carve_solids") != null:
				carrier = n
				break
	if carrier != null:
		nav.set("carve_solids", carrier.get("nav_carve_solids"))
		_scenery_region = str(carrier.get("region_id"))
		if DisplayServer.get_name() != "headless" and _scenery_region != "dragon_lair_review":
			var life := preload("res://scripts/ambient_life.gd").new()
			life.setup(_scenery_region,player,player.network.peers if player.network else {})
			carrier.add_child(life)
		if _scenery_region in ["town","island","pines","graveyard","sobioor","wetlands","desert","ruins2","dragon_lair"] and DisplayServer.get_name() != "headless":
			if _scenery_region == "town":
				carrier.add_child(preload("res://scripts/town_square.gd").new())
			elif _scenery_region == "desert":
				preload("res://scripts/market_finishes.gd").apply(carrier)
			_adaptive_scenery = true
			if _scenery_region in ["island","pines","graveyard"]:
				_cover_patches = carrier.find_children("GravePatch_*" if _scenery_region == "graveyard" else "VegetationPatch_*","MeshInstance3D",true,false)
			_apply_scenery_quality()
			tree_exiting.connect(func():
				var lens := get_node_or_null("/root/Atmosphere/AtmospherePost/LensPost") as ColorRect
				if lens:
					lens.material.set_shader_parameter("simple_lens",false)
			, CONNECT_ONE_SHOT)
	if has_meta("world_preview"):
		set_process(false)
		set_process_input(false)
		set_process_unhandled_input(false)
		free_cam = true
		_apply_scenery_quality()
		camera = Camera3D.new()
		camera.fov = CAM_FOV
		add_child(camera)
		camera.current = true
		links_ready = true
		return
	print("CARVEFLAG carrier=%s value=%s" % [
		String(carrier.name) if carrier != null else "<none>",
		str(carrier.get("nav_carve_solids")) if carrier != null else "<default true>"])
	# Give the baker the waterline before it runs: without it the riverbed is
	# walkable and both paths and clicks cross open water.
	if carrier != null and carrier.get("_has_water") == true:
		nav.set("water_level", carrier.get("_water_level"))
		nav.set("has_water", true)
		print("WATER_LEVEL %.2f from %s" % [float(carrier.get("_water_level")), String(carrier.name)])
	nav.set("cache_id", String(carrier.get("region_id")) if carrier != null else "")
	if carrier != null:
		# Marker cache lookup happens before triangle counting; identify its
		# source file so a fresh NavWorld can reuse the previous scene's bake.
		var marker_path = carrier.get("nav_glb_path")
		if marker_path is String:
			nav.set("marker_file", marker_path)
		var g = carrier.get("nav_stitch_gap")
		var r = carrier.get("nav_stitch_rise")
		if g != null:
			nav.set("stitch_max_gap", float(g))
		if r != null:
			nav.set("stitch_max_rise", float(r))
	if carrier != null:
		var cells = carrier.get("_water_cells")
		if cells is PackedByteArray and (cells as PackedByteArray).size() > 0:
			nav.set("supplied_water", cells)
	if not RegionState.fitting_room and not OS.get_cmdline_user_args().has("--nopop"):
		town_services = preload("res://scripts/town_services.gd").new()
		add_child(town_services)
		town_services.build(self)
		# The exported map leaves the ground under movable stations open. The
		# server blocks it where they stand now.
		var open_ground := OS.get_cmdline_user_args().has("--open-ground")
		for id in town_services.bodies:
			if not open_ground or id == 108:
				nav.marker_obstacles.append(town_services.bodies[id].get_meta("nav_footprint"))
	if RegionState.splash:
		RegionState.loading_stage("Charting paths through", 82)
		await get_tree().process_frame
	if carrier and carrier.has_method("spawn_point"):
		nav.set("spawn_anchor", carrier.spawn_point())
	nav.call("build", map)
	if RegionState.pending_arrival.is_finite():
		player.global_position = RegionState.pending_arrival
		RegionState.pending_arrival = Vector3.INF
	if town_services and carrier:
		preload("res://scripts/city_watch.gd").deploy(carrier)
	RegionState.loading_stage("Entering", 93)
	print("SHIPPED_INPUT node=%s in_tree=%s unhandled_enabled=%s" % [
		String(get_path()), str(is_inside_tree()), str(is_processing_unhandled_input())])
	print("SHIPPED_NAV polygons=%d vertices=%d region_polys=%d map_rid_ok=%s" % [
		int(nav.get("polygons")), int(nav.get("vertices")),
		int(nav.get("region").navigation_mesh.get_polygon_count()) if nav.get("region") != null else -1,
		str(nav.call("map_rid").is_valid())])
	for i in 3:
		await get_tree().physics_frame
	_build_links_and_obstacles()
	for i in 2:
		await get_tree().physics_frame
	# Shipped-path assertion: a real 5 m meadow path must not be empty.
	for i in 12:
		await get_tree().physics_frame
	print("SHIPPED_PLAYER pos=%s in_tree=%s" % [str(player.global_position), str(player.is_inside_tree())])
	if OS.get_cmdline_user_args().has("--pathtest"):
		# Wait for the navigation map to sync before trusting any query.
		for i in 240:
			await get_tree().process_frame
			var c0 = nav.call("closest", player.global_position)
			if c0 is Vector3 and (c0 as Vector3).length_squared() > 0.0001:
				break
		var goals := [Vector3(-18, 4.4, -23), Vector3(-30, 4.5, -35), Vector3(24, 4.0, -34),
			Vector3(-18.5, 1.0, -21.0), Vector3(-17.0, 2.0, -22.0)]
		for g in goals:
			var target: Vector3 = nav.call("closest", g)
			var pp: PackedVector3Array = nav.call("path", player.global_position, target)
			var gap := 1.0e9
			if pp.size() >= 2:
				gap = pp[pp.size() - 1].distance_to(target)
			print("PATHTEST goal=(%.0f,%.1f,%.0f) closest=(%.1f,%.1f,%.1f) pts=%d reached=%s" % [
				g.x, g.y, g.z, target.x, target.y, target.z, pp.size(),
				str(gap <= 0.8)])
		get_tree().quit()
		return
	if OS.get_cmdline_user_args().has("--navheight"):
		var rid3 := String(carrier.get("region_id")) if carrier != null else "map"
		var outh := "user://navheight_%s.obj" % rid3
		nav.call("dump_heightnav", outh)
		print("NAVHEIGHT path=%s" % ProjectSettings.globalize_path(outh))
		get_tree().quit()
		return
	if OS.get_cmdline_user_args().has("--navpatch"):
		var rid2 := String(carrier.get("region_id")) if carrier != null else "map"
		var outp := "user://navpatch_%s.obj" % rid2
		nav.call("dump_gap_patch", outp)
		print("NAVPATCH path=%s" % ProjectSettings.globalize_path(outp))
		get_tree().quit()
		return
	if OS.get_cmdline_user_args().has("--navdump"):
		var rid := String(carrier.get("region_id")) if carrier != null else "map"
		var out := "user://navdump_%s.obj" % rid
		nav.call("dump_obj", out)
		print("NAVDUMP path=%s" % ProjectSettings.globalize_path(out))
		get_tree().quit()
		return
	if OS.get_cmdline_user_args().has("--naptest"):
		var probe := preload("res://scripts/nav_probe.gd").new()
		probe.name = "NavProbe"
		probe.player = player
		probe.nav = nav
		probe.map = map
		add_child(probe)
		return
	var pa: Vector3 = nav.call("closest", player.global_position)
	var pb: Vector3 = nav.call("closest", player.global_position + Vector3(5.0, 0.0, 0.0))
	var pp: PackedVector3Array = nav.call("path", pa, pb)
	var plen := 0.0
	for i in range(1, pp.size()):
		plen += pp[i - 1].distance_to(pp[i])
	print("SHIPPED_PATH a=%s b=%s points=%d length=%.2f" % [str(pa), str(pb), pp.size(), plen])
	_build_camera()
	if _route_root == null:
		_build_route_visuals()
	RegionState.inventory.enter_region(player,RegionState.current_id())
	if town_services:
		town_services.connect_inventory(RegionState.inventory)
	loot_view = preload("res://scripts/world_loot.gd").new()
	loot_view.client = RegionState.inventory
	add_child(loot_view)
	if not RegionState.fitting_room:
		RegionState.inventory.snapshot_changed.connect(_inventory_changed)
		_inventory_changed()
	var online_battle: bool = RegionState.inventory.remote != null
	if (online_battle or RegionState.current_id() in ["town","island","pines","desert","graveyard","wetlands","ruins2","sobioor","cave2","dragon_lair","dragon_lair_review"]) and not OS.get_cmdline_user_args().has("--nopop") and not OS.get_cmdline_user_args().has("--minphys"):
		combat = preload("res://scripts/online_combat.gd").new() if online_battle else preload("res://scripts/island_combat.gd").new()
		combat.name = "IslandCombat"
		add_child(combat)
		_prepare_combat_materials()
	# The deep distant-island layer is authored for a low horizon camera.  From
	# the 60-degree RPG camera its 92 m sheet crosses the upper frame as a hard
	# dark shard.  Keep the near horizon islands; hide only the deep layer.
	for n in map.find_children("DeepIsland_*", "MeshInstance3D", true, false):
		(n as MeshInstance3D).visible = false
	print("DEEP_ISLANDS_HIDDEN")
	# The old orbit camera must never steal current from the RPG camera.
	var pc := player.get_node_or_null("PlayerCamera") as Camera3D
	if pc != null:
		pc.current = false
	if DisplayServer.get_name() != "headless":
		# The game owns a high-contrast pointer so it is always visible in the
		# rendered frame (an OS cursor is not part of the viewport texture).
		var layer := CanvasLayer.new()
		layer.name = "CursorLayer"
		layer.layer = 125
		add_child(layer)
		cursor_overlay = load("res://scripts/cursor_overlay.gd").new()
		layer.add_child(cursor_overlay)
		if RegionState.fitting_room:
			equipment_panel = preload("res://scripts/equipment_panel.gd").new()
		else:
			equipment_panel = preload("res://scripts/inventory_panel.gd").new()
		equipment_panel.player = player
		add_child(equipment_panel)
		var menu_layer := CanvasLayer.new()
		menu_layer.layer = 119
		add_child(menu_layer)
		var menu := preload("res://scripts/game_menu.gd").new()
		menu.name = "GameMenu"
		menu.game = self
		menu_layer.add_child(menu)
		world_map = preload("res://scripts/world_map.gd").new()
		world_map.game = self
		menu_layer.add_child(world_map)
		# Click diagnostics are opt-in only.  CLICK_DEBUG=1 shows the stage-by-
		# stage line; the shipped game owns no permanent debug HUD.
		if OS.get_environment("CLICK_DEBUG") == "1":
			click_debug = Label.new()
			click_debug.name = "ClickDebug"
			click_debug.position = Vector2(18, 74)
			click_debug.add_theme_font_size_override("font_size", 15)
			click_debug.add_theme_color_override("font_color", Color(1, 0.90, 0.42))
			click_debug.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 1.0))
			click_debug.add_theme_constant_override("shadow_offset_x", 2)
			click_debug.add_theme_constant_override("shadow_offset_y", 2)
			click_debug.mouse_filter = Control.MOUSE_FILTER_IGNORE
			click_debug.focus_mode = Control.FOCUS_NONE
			click_debug.text = "CLICK_HUD waiting for left click\nclick_received=NO"
			layer.add_child(click_debug)
		hover_ring = load("res://scripts/hover_ring.gd").new()
		hover_ring.name = "HoverRing"
		add_child(hover_ring)
		Input.mouse_mode = Input.MOUSE_MODE_HIDDEN
	print("GAME_CAM pitch=%.0f dist=%.1f..%.1f focus_owner=%s" % [
		CAM_PITCH_DEG, CAM_MIN_DIST, CAM_MAX_DIST, str(get_viewport().gui_get_focus_owner())])
	Controls.gm_changed.connect(func() -> void:
		if free_cam and not Controls.gm:
			_exit_free_camera())
	if Controls.gm and OS.get_cmdline_user_args().has("--free-camera") and not OS.get_cmdline_user_args().has("--screenshot"):
		call_deferred("_enter_free_camera_view")
	if OS.get_cmdline_user_args().has("--screenshot"):
		await _screenshot_mode()


func _load_water() -> void:
	# An authored town ships no water mask; start with dry land everywhere.
	var txt := ""
	var wf := FileAccess.open("res://map_layout.json", FileAccess.READ)
	if wf != null:
		txt = wf.get_as_text()
	var d: Dictionary = {}
	if not txt.is_empty():
		var parsed = JSON.parse_string(txt)
		if parsed is Dictionary:
			d = parsed
	_water = PackedByteArray(); _water.resize(WATER_GRID * WATER_GRID); _water.fill(0)
	for w in d.get("water_mask", []):
		_water[int(w)] = 1
	_building_rects.clear()
	for b in d.get("buildings", []):
		var fp: Array = b.get("footprint", [4.0, 4.0])
		_building_rects.append([Vector2(float(b["x"]), -float(b["z"])),
			Vector2(float(fp[0]) * 0.5, float(fp[1]) * 0.5),
			float(b.get("yaw", 0.0)), String(b.get("id", ""))])


func _build_links_and_obstacles() -> void:
	# No NavigationLink3D edges: a returned path must be physically walkable.
	# Wait for the region map to finish syncing, then register tree avoidance.
	for i in 20:
		await get_tree().physics_frame
	var trees := 0
	for n in map.find_children("*", "MeshInstance3D", true, false):
		var nm := String(n.name).to_lower()
		if not (nm.begins_with("trees_") or nm.contains("tree_green") or nm.contains("tree_teal")):
			continue
		var mi := n as MeshInstance3D
		var ob := NavigationObstacle3D.new()
		ob.name = "TreeObstacle_%d" % trees
		ob.radius = 0.45
		ob.height = 2.0
		ob.avoidance_enabled = true
		ob.affect_navigation_mesh = false
		nav.add_child(ob)
		ob.global_position = mi.global_position
		trees += 1
	print("NAV_LINKS links=0 tree_obstacles=%d" % trees)
	# Clustered detail for the thin outer islands.  Runs after the navmesh has
	# synced so solids can be kept clear of walkable routes.
	# Procedural island scatter belongs to the flying-islands world.  An
	# authored world (town_map.gd) supplies its own props, so running this
	# would litter the town with detail meant for thin outer islands.
	if not map.has_method("nav_layout_path"):
		var detail_script := load("res://scripts/island_detail.gd")
		var detail = detail_script.new()
		detail.build(map, nav)
	else:
		print("ISLAND_DETAIL skipped: authored world")
	if RegionState.splash:
		RegionState.loading_stage("Entering", 100)
		await get_tree().process_frame
		RegionState.close_splash()
	if not OS.has_environment("NAV_EXPORT_DIR"):
		GameAudio.enter(RegionState.current_id(),player)
	links_ready = true


# Compatibility compiles on the first visible draw. Submit subpixel geometry
# during scene setup so common combat effects don't stall the first fight.
func _prepare_combat_materials() -> void:
	if DisplayServer.get_name() == "headless":
		return
	var materials: Array[Material] = [loot_view.beam_material,
			_route_material(Color.WHITE), _route_material(Color.WHITE, true)]
	if player._trail:
		materials.append_array([player._trail._mat, player._trail._white])
	for shader in [preload("res://shaders/stealth.gdshader"),
			preload("res://shaders/vanish_cloud.gdshader"),
			preload("res://shaders/target_floor.gdshader"),
			preload("res://shaders/target_outline.gdshader"),
			preload("res://scripts/monster_seal.gdshader"),
			preload("res://shaders/loot_icon.gdshader"),
			preload("res://shaders/loot_pouch.gdshader"),
			preload("res://shaders/loot_halo.gdshader"),
			preload("res://shaders/chest_sheen.gdshader"),
			preload("res://shaders/chest_sigil.gdshader"),
			preload("res://shaders/chest_light.gdshader"),
			preload("res://shaders/chest_well.gdshader"),
			preload("res://shaders/chest_rays.gdshader")]:
		var mat := ShaderMaterial.new()
		mat.shader = shader
		materials.append(mat)
	var samples := Node3D.new()
	camera.add_child(samples)
	samples.position = Vector3(0,0,-1)
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE * .00001
	for material in materials:
		var sample := MeshInstance3D.new()
		sample.mesh = quad
		sample.material_override = material
		sample.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		samples.add_child(sample)
	# The strike shards use an instanced program, and a drop's caption uses
	# a separate billboard text program.
	var shards := MultiMeshInstance3D.new()
	shards.multimesh = MultiMesh.new()
	shards.multimesh.transform_format = MultiMesh.TRANSFORM_3D
	shards.multimesh.use_colors = true
	shards.multimesh.mesh = quad
	shards.multimesh.instance_count = 1
	shards.multimesh.set_instance_transform(0,Transform3D.IDENTITY)
	shards.material_override = preload("res://scripts/monster_strike.gd").shard_material()
	shards.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	samples.add_child(shards)
	var caption := Label3D.new()
	caption.text = "0"
	caption.pixel_size = .000001
	caption.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	caption.no_depth_test = true
	samples.add_child(caption)
	RenderingServer.frame_post_draw.connect(samples.queue_free, CONNECT_ONE_SHOT)


func _build_camera() -> void:
	camera = Camera3D.new()
	camera.name = "RPGCamera"
	camera.near = 0.10
	camera.far = 700.0
	camera.fov = CAM_FOV
	add_child(camera)
	camera.current = true
	if DisplayServer.get_name() != "headless":
		cutaway = preload("res://scripts/view_cutaway.gd").new()
		cutaway.name = "ViewCutaway"
		add_child(cutaway)
		cutaway.setup(self,camera,player)
	focus = player.global_position
	_place_camera(true)


var _impact_strength := 0.0
var _impact_elapsed := 0.0
var _free_impact_strength := 0.0
var _free_impact_elapsed := 0.0

## A crisp nudge along a heavy blow. Rendering and picking share the camera,
## so a click still lands on exactly what is on screen.
var _kick := preload("res://scripts/camera_kick.gd").new()
func impact_impulse(direction: Vector3, strength: float) -> void:
	if free_cam or _free_return>0 or not camera.current or OS.get_cmdline_user_args().has("--no-shake"):
		return
	_kick.push(direction,strength)

func impact_tremor(point: Vector3, strength: float) -> void:
	if free_cam or _free_return>0 or not Controls.options.camera_shake or not camera.current or OS.get_cmdline_user_args().has("--no-shake"):
		return
	var amount := strength*(1.0-smoothstep(6.0,22.0,player.global_position.distance_to(point)))
	if amount > _impact_strength:
		_impact_strength = amount
		_impact_elapsed = 0.0


## Heavy landing tremor. Unlike the generic combat impact it carries to the
## inspection camera too, so the free-camera skill showcase can sell the weight
## of a ten-metre dragon hitting the floor. QA stills deliberately stay stable.
func landing_tremor(point: Vector3, strength: float) -> void:
	if _free_return > 0.0 or not Controls.options.camera_shake or not camera.current or OS.get_cmdline_user_args().has("--no-shake"):
		return
	if OS.get_cmdline_user_args().has("--screenshot"):
		return
	var observer := camera.global_position if free_cam else player.global_position
	var amount := strength * (1.0 - smoothstep(22.0, 70.0, observer.distance_to(point)))
	if amount <= 0.01:
		return
	if free_cam:
		if amount > _free_impact_strength:
			_free_impact_strength = amount
			_free_impact_elapsed = 0.0
	elif amount > _impact_strength:
		_impact_strength = amount
		_impact_elapsed = 0.0

func _place_camera(immediate: bool = false) -> void:
	if immediate:
		_follow.reset(focus)
	if camera == null:
		return
	# The lair needs a wider lens to fit the ten-metre boss above the player.
	camera.fov = LAIR_FOV if RegionState.current_id() in ["dragon_lair", "dragon_lair_review"] else CAM_FOV
	var yaw := deg_to_rad(CAM_YAW_DEG)
	var pitch := deg_to_rad(CAM_PITCH_DEG)
	var back := Vector3(sin(yaw) * cos(pitch), sin(pitch), cos(yaw) * cos(pitch))
	var center := focus + Vector3.UP * (float(player.model_height) * 0.5)
	_zoom_distance = cam_dist if immediate else lerpf(_zoom_distance, cam_dist, 1.0 - exp(-12.0 * get_process_delta_time()))
	var eye := center + back * _zoom_distance
	# The dragon lair is a completely roofed cave. Keep the RPG camera inside
	# it instead of letting the fixed 60-degree rig back out through the wall.
	if RegionState.current_id() in ["dragon_lair", "dragon_lair_review"]:
		if eye.z > LAIR_CAMERA_MAX_Z and center.z < LAIR_CAMERA_MAX_Z:
			eye = center + back * ((LAIR_CAMERA_MAX_Z - center.z) / back.z)
		eye = _pull_camera_in(center, eye)
	camera.global_position = eye
	var look_target := center
	if RegionState.current_id() in ["dragon_lair", "dragon_lair_review"]:
		var room_blend := clampf(
			(focus.z - LAIR_ROOM_LOOK_BLEND_FROM_Z) / (LAIR_ROOM_LOOK_BLEND_TO_Z - LAIR_ROOM_LOOK_BLEND_FROM_Z),
			0.0, 1.0)
		look_target.y += lerpf(LAIR_LOOK_UP, LAIR_ROOM_LOOK_UP, room_blend)
	camera.look_at(look_target, Vector3.UP)
	if immediate:
		_kick.offset = Vector3.ZERO
	camera.global_position += _kick.advance(get_process_delta_time())
	# Roll around the sight line so the follow target stays centered.
	if immediate:
		_impact_strength = 0
	if _impact_strength>0:
		_impact_elapsed += get_process_delta_time()
		var t := _impact_elapsed
		camera.rotate_object_local(Vector3.BACK,_impact_strength*(.012*sin(71*t)+.006*sin(109*t)))
		_impact_strength = maxf(0,_impact_strength-get_process_delta_time()*2.2)


## Move the eye toward the focus when solid geometry (cave wall, ceiling, the
## dragon) would come between them. Only used by fully enclosed regions.
func _pull_camera_in(center: Vector3, desired: Vector3) -> Vector3:
	var excluded: Array[RID] = [player.get_rid()]
	var query := PhysicsRayQueryParameters3D.create(center, desired, 3, excluded)
	var hit := player.get_world_3d().direct_space_state.intersect_ray(query)
	if hit.is_empty():
		return desired
	var direction := desired - center
	var hit_distance := center.distance_to(hit.position)
	if hit_distance >= direction.length():
		return desired
	var safe := maxf(hit_distance - 0.35, 1.5)
	return center + direction.normalized() * safe


# Priority 100 runs after both local movement and network playback. Capture
# every stride once, even if a render frame covers several physics steps.
func _physics_process(delta: float) -> void:
	if player != null and camera != null and not free_cam and _free_return <= 0.0:
		_follow.step(player.global_position, delta)


func _process(delta: float) -> void:
	_perf_sample(delta)
	_throttle_actors(delta)
	_maybe_lum_probe()
	_maybe_auto_switch()
	if not _nopop_done:
		_nopop_done = true
		call_deferred("_apply_nopop")
	if not _minphys_done:
		_minphys_done = true
		call_deferred("_apply_minphys")
	if not _cli_gfx_applied:
		_cli_gfx_applied = true
		call_deferred("_apply_cli_graphics")
	if player == null or camera == null:
		return
	if _adaptive_scenery:
		_update_actor_view(delta)
	if free_cam:
		_process_free_camera(delta)
		return
	if _free_return > 0.0:
		_process_camera_return(delta)
		return
	focus = _follow.sample(Engine.get_physics_interpolation_fraction())
	_place_camera()
	# Hover is decoration: while the camera is travelling the cursor target moves
	# every frame anyway, so a raycast 22 times a second buys nothing and costs
	# frame time exactly when the player is moving.
	_hover_clock += delta
	if _hover_clock >= 0.045:
		_hover_clock = 0.0
		var planar_speed := Vector2(player.velocity.x,player.velocity.z).length()
		if planar_speed < 0.6:
			_update_hover()
	if _click_waiting:
		_click_check -= delta
		if _click_check <= 0.0:
			_click_waiting = false
			var moved := player.global_position.distance_to(_click_start) > 0.15
			_update_click_hud("YES" if moved else "NO")
			print("CLICK_MOVED moved=%s dist=%.3f active=%s" % [
				str(moved), player.global_position.distance_to(_click_start),
				str(player.call("is_path_active"))])
	if _route_active:
		if is_instance_valid(_route_actor):
			_route_refresh -= delta
			if _route_refresh <= 0 and _route_actor.global_position.distance_squared_to(_route_goal) > 1:
				preview_interaction(_route_actor.global_position,_route_actor)
		if not _route_active:
			return
		_trim_route(player.global_position)
		_route_grace -= delta
		if _route_grace <= 0.0 and not bool(player.call("is_path_active")):
			_clear_route()


func _is_interactive_node(col: CollisionObject3D) -> bool:
	var words := ["gate", "stall", "barrel", "crate", "cart", "sign", "well",
		"door", "chest", "npc", "vendor", "lantern", "banner"]
	var n: Node = col
	for depth in 4:
		if n == null:
			break
		var nm := String(n.name).to_lower()
		for wd in words:
			if nm.contains(wd):
				return true
		n = n.get_parent()
	return false


func _update_hover() -> void:
	if camera == null or nav == null or cursor_overlay == null or hover_ring == null:
		return
	var vr := get_viewport().get_visible_rect().size
	var screen := _debug_hover if _debug_hover.x >= 0.0 else get_viewport().get_mouse_position()
	if get_tree().has_group("rpg_modal") or (equipment_panel and equipment_panel.covers(screen)):
		cursor_overlay.set_state(0)
		hover_ring.hide_ring()
		return
	if screen.x < 0.0 or screen.y < 0.0 or screen.x > vr.x or screen.y > vr.y:
		cursor_overlay.set_state(1)
		hover_ring.hide_ring()
		return
	if (town_services and town_services.pick(screen)) or (combat != null and (combat.enemy_at(screen) != null or combat.gathering.pick(screen) != 0)):
		cursor_overlay.set_state(2)
		hover_ring.hide_ring()
		return
	var hit := pick_ground(screen)
	if hit.is_empty():
		cursor_overlay.set_state(1)
		hover_ring.hide_ring()
		return
	var p: Vector3 = hit["position"]
	var col := hit["collider"] as CollisionObject3D
	if hit["blocked"]:
		if _is_interactive_node(col):
			cursor_overlay.set_state(2)
			hover_ring.show_at(p, true)
		else:
			cursor_overlay.set_state(1)
			hover_ring.show_at(p, false)
		return
	if nav.call("is_water", p):
		cursor_overlay.set_state(1)
		hover_ring.show_at(p, false)
		return
	# Terrain is always a legal destination now, so show the live ring rather
	# than the blocked cross no matter how far the navmesh sits.
	cursor_overlay.set_state(0)
	hover_ring.show_at(p, true)


## Borderless fullscreen toggle.  MODE_FULLSCREEN rather than exclusive: it
## survives alt-tab and multi-monitor changes far more gracefully.
func toggle_fullscreen() -> void:
	Controls.toggle_fullscreen()


func _inventory_changed() -> void:
	var bag := RegionState.inventory
	player.apply_inventory(bag.catalog.look(bag.snapshot.slots))


func _input(event: InputEvent) -> void:
	if event is InputEventMouseButton and player and player.network and player.network.get("chat"):
		var chat = player.network.chat
		if chat.covers(event.position):
			return
	if get_tree().has_group("rpg_modal"):
		return
	if event is InputEventMouseButton and equipment_panel != null and equipment_panel.covers(event.position):
		return
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == Controls.key(KEY_L):
		RegionState.inventory.collect()
		get_viewport().set_input_as_handled()
		return
	if event is InputEventKey and (event as InputEventKey).pressed \
			and not (event as InputEventKey).echo:
		var ke := event as InputEventKey
		if ke.keycode == Controls.key(KEY_TAB):
			var focus := get_viewport().gui_get_focus_owner()
			if free_cam or not combat or focus is LineEdit or focus is TextEdit:
				return
			combat.cycle_target()
			get_viewport().set_input_as_handled()
			return
		if ke.keycode == Controls.key(KEY_F8):
			_switch_region(1 if ke.shift_pressed else -1)
			get_viewport().set_input_as_handled()
			return
		# Number keys 8/9 jump straight to a region, leaving 1-7 for weapons.
		if ke.keycode in [Controls.key(KEY_8),Controls.key(KEY_9)]:
			_jump_region(1 if ke.keycode == Controls.key(KEY_8) else 2)
			get_viewport().set_input_as_handled()
			return
		if ke.keycode == Controls.key(KEY_M) and world_map and not free_cam:
			world_map.open()
			get_viewport().set_input_as_handled()
			return
		if ke.keycode == Controls.key(KEY_F9):
			set_quality((_quality+1)%QUALITY_NAMES.size())
			if combat and combat.hud:
				combat.hud.notify("Graphics  ·  " + QUALITY_NAMES[_quality], 1.6)
			get_viewport().set_input_as_handled()
			return
		if ke.keycode == Controls.key(KEY_F11):
			toggle_fullscreen()
			get_viewport().set_input_as_handled()
			return
	if event is InputEventKey and (event as InputEventKey).pressed \
			and not (event as InputEventKey).echo \
			and (event as InputEventKey).keycode == Controls.key(KEY_F) and (Controls.gm or free_cam):
		toggle_free_camera()
		get_viewport().set_input_as_handled()
		return
	if free_cam:
		if event is InputEventMouseButton:
			var mb := event as InputEventMouseButton
			if mb.button_index == MOUSE_BUTTON_LEFT:
				_free_drag = mb.pressed
				get_viewport().set_input_as_handled()
				return
			if mb.pressed and mb.button_index == MOUSE_BUTTON_WHEEL_UP:
				free_speed = minf(free_speed * 1.25, 160.0)
				get_viewport().set_input_as_handled()
				return
			if mb.pressed and mb.button_index == MOUSE_BUTTON_WHEEL_DOWN:
				free_speed = maxf(free_speed / 1.25, 0.5)
				get_viewport().set_input_as_handled()
				return
		if event is InputEventMouseMotion and _free_drag:
			var rel := (event as InputEventMouseMotion).relative
			_free_yaw -= rel.x * 0.0030
			_free_pitch = clampf(_free_pitch - rel.y * 0.0030, -1.50, 1.50)
			get_viewport().set_input_as_handled()
		return
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT and combat != null \
			and combat.hud.slot_at(event.position) < 0 and _player_menu(combat.player_at(event.position),event.position):
		get_viewport().set_input_as_handled()
		return
	if town_services and town_services.handle(event):
		get_viewport().set_input_as_handled()
		return
	if combat != null:
		if event is InputEventKey and event.pressed and not event.echo:
			if Controls.slot(event.keycode) >= 0:
				combat.skills.use(Controls.slot(event.keycode))
				get_viewport().set_input_as_handled()
				return
			if event.keycode == Controls.key(KEY_X):
				combat.cancel()

		if event is InputEventMouseButton and event.pressed and event.button_index in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT]:
			if equipment_panel == null or not equipment_panel.covers(event.position):
				var slot: int = combat.hud.slot_at(event.position)
				if slot >= 0:
					combat.skills.use(slot)
					get_viewport().set_input_as_handled()
					return
		if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT:
			if equipment_panel == null or not equipment_panel.covers(event.position):
				var actor: Node3D = combat.enemy_at(event.position)
				if _player_menu(actor,event.position):
					get_viewport().set_input_as_handled()
					return
				if combat.click(event.position, false) or combat.target != null:
					get_viewport().set_input_as_handled()
					return
	# Catch the left click before GUI consumption, and dedupe against the
	# _unhandled_input path below.  The shipped game must not depend on no
	# Control having eaten the event.
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_LEFT and mb.pressed:
			_input_clicks += 1
			_handle_left_click(mb)


func _player_menu(actor: Node3D, at: Vector2) -> bool:
	if actor == null or not actor.has_meta("peer_id") or not player.network or not player.network.chat:
		return false
	combat.inspect_node(actor,actor.get_meta("inspect_name","Player"),-int(actor.get_meta("peer_id")))
	player.network.chat.social.context(actor,at)
	return true


## Cycle to the next (or previous) region.  A reload is used rather than an
## in-place swap: collision, navmesh, obstacle links and the water plane are all
## bound to whichever region was present in _ready(), and rebuilding them from
## scratch is the only way to be certain none of it goes stale.
func _switch_region(step: int) -> void:
	if RegionState.inventory.remote or not _region_switch_ready():
		return
	if not RegionState.cycle(step):
		return
	_reload_for_region()


func _jump_region(index: int) -> void:
	if RegionState.inventory.remote or not _region_switch_ready():
		return
	if index >= RegionState.count() or index == RegionState.current:
		return
	if RegionState.select(index):
		_reload_for_region()


func _region_switch_ready() -> bool:
	# The new scene is attached before its async _ready() finishes. Do not let
	# another key press tear it down while camera/nav construction is pending.
	return not RegionState.transition_in_progress and links_ready \
			and is_instance_valid(camera) and camera.current and is_instance_valid(player)


func _reload_for_region() -> void:
	print("REGION_SWITCH -> %d:%s (%s)" % [
		RegionState.current, RegionState.current_id(), RegionState.current_name()])
	# A Game-owned coroutine would be canceled when the old Game is freed.
	# RegionState survives that teardown and owns both the delay and replacement.
	RegionState.reload_game_scene()


func _handle_left_click(mb: InputEventMouseButton) -> void:
	if equipment_panel != null and equipment_panel.covers(mb.position):
		return
	# _input and _unhandled_input may deliver the same event. Distinct clicks
	# can arrive together on a slow frame and must still run in order.
	if mb.get_instance_id() == _click_last_event:
		return
	_click_last_event = mb.get_instance_id()
	if combat != null:
		if combat.click(mb.position):
			get_viewport().set_input_as_handled()
			return
	if player.network and player.network.get("arena") and player.network.arena.active:
		var ray := camera.project_ray_origin(mb.position)
		var floor_hit = Plane(Vector3.UP,0).intersects_ray(ray,camera.project_ray_normal(mb.position))
		if floor_hit != null:
			player.move_to(floor_hit)
		get_viewport().set_input_as_handled()
		return
	real_clicks += 1
	var raw := mb.position
	var screen := mb.position
	var from := camera.project_ray_origin(screen) if camera != null else Vector3.ZERO
	var dir := camera.project_ray_normal(screen) if camera != null else Vector3.ZERO
	var r := attempt_click(screen)
	if bool(r.get("found", false)):
		real_moves += 1
	var wp: Vector3 = r.get("point", Vector3.ZERO)
	var path: PackedVector3Array = r.get("path", PackedVector3Array())
	var hit_kind := String(r.get("hit", "none"))
	var path_text := "%d pts" % path.size() if path.size() >= 2 else "ERR"
	_click_stage = {"raw": raw, "screen": screen, "world": wp, "hit": hit_kind,
		"path": path_text, "reason": String(r.get("reason", "?")), "found": bool(r.get("found", false))}
	_click_start = player.global_position if player != null else Vector3.ZERO
	_click_check = 0.65
	_click_waiting = true
	_update_click_hud("pending")
	print("CLICK_STAGE received=YES input=%d unhandled=%d raw=%s viewport=%s from=%s dir=%s world=%s hit=%s path=%s found=%s reason=%s" % [
		_input_clicks, _unhandled_clicks, str(raw), str(screen), str(from), str(dir), str(wp), hit_kind, path_text,
		str(r.get("found")), str(r.get("reason"))])


func _update_click_hud(moved: String) -> void:
	if click_debug == null:
		return
	var raw: Vector2 = _click_stage.get("raw", Vector2.ZERO)
	var screen: Vector2 = _click_stage.get("screen", Vector2.ZERO)
	var wp: Vector3 = _click_stage.get("world", Vector3.ZERO)
	click_debug.text = "click_received=YES  raw=(%.0f,%.0f)  viewport=(%.0f,%.0f)\nworld=(%.2f,%.2f,%.2f)  hit=%s  path=%s  moved=%s\nreason=%s" % [
		raw.x,raw.y,screen.x,screen.y,wp.x,wp.y,wp.z,
		String(_click_stage.get("hit","none")),String(_click_stage.get("path","ERR")),moved,
		String(_click_stage.get("reason","?"))]


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and player and player.network and player.network.get("chat"):
		var chat = player.network.chat
		if chat.covers(event.position):
			return
	if get_tree().has_group("rpg_modal"):
		return
	if free_cam:
		return
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.pressed and mb.button_index == MOUSE_BUTTON_WHEEL_UP:
			cam_dist = clampf(cam_dist - 0.8, CAM_MIN_DIST, CAM_MAX_DIST)
			return
		if mb.pressed and mb.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			cam_dist = clampf(cam_dist + 0.8, CAM_MIN_DIST, CAM_MAX_DIST)
			return
		if mb.pressed and mb.button_index == MOUSE_BUTTON_LEFT:
			_unhandled_clicks += 1
			_handle_left_click(mb)
			return
		return


# Mirror ground-click previews without sending another move over an interaction.
func preview_interaction(goal: Vector3, actor: Node3D = null) -> void:
	var end: Vector3 = nav.closest(goal)
	var path: PackedVector3Array = nav.path(player.global_position,end)
	if path.size()<2 or path[-1].distance_to(end)>.8:
		_clear_route()
		return
	_show_route(path,end)
	_route_actor = actor
	_route_goal = goal
	_route_refresh = .4

func _confirmed_route(seq: int, path: PackedVector3Array) -> void:
	if seq != _route_request:
		return
	if path.size() < 2:
		_clear_route()
	else:
		_show_route(path,path[-1])

func _clear_route() -> void:
	_route_request = -1
	_route_actor = null
	if _route_root != null:
		_route_root.hide()
	_route_active = false
	_route_path = PackedVector3Array()
	_route_lengths.clear()


func _route_material(col: Color, depth_test: bool = false) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = col
	m.emission_enabled = true
	m.emission = col
	m.emission_energy_multiplier = 1.6
	m.disable_receive_shadows = true
	m.no_depth_test = depth_test
	m.render_priority = 4
	return m


const DOT_STEP := 0.48
const PIN_START := 1.35
const PIN_STEP := 2.8

func _trim_route(pos: Vector3) -> void:
	var moved := pos.distance_to(_route_previous)
	if moved < .10:
		return
	_route_previous = pos
	# Project onto the upcoming corridor. The server may steer around a prop
	# beside the preview. Limit lookahead so a nearby return leg can't win.
	var best := INF
	var progress := _route_distance
	for i in range(_route_segment, _route_path.size()-1):
		if _route_lengths[i] > _route_distance + moved + PIN_STEP:
			break
		var a := _route_path[i]
		var leg := _route_path[i+1] - a
		var flat := Vector2(leg.x, leg.z)
		var offset := Vector2(pos.x-a.x, pos.z-a.z)
		var t := clampf(offset.dot(flat)/maxf(flat.length_squared(), .000001), 0., 1.)
		var gap := (offset-flat*t).length_squared()
		if gap < best:
			best = gap
			progress = _route_lengths[i] + t*leg.length()
	_route_distance = maxf(progress, _route_distance)
	while _route_segment+1 < _route_path.size() and _route_lengths[_route_segment+1] <= _route_distance:
		_route_segment += 1
	var passed := _route_distance + .2
	for batch in _route_batches:
		var count := floori(passed / DOT_STEP) if batch == _route_batches[Marker.DOTS] else floori((passed-PIN_START)/PIN_STEP)+1
		batch.visible_instance_count = maxi(0, batch.instance_count-count)
	_draw_remaining_line(pos)


func _draw_remaining_line(pos: Vector3) -> void:
	_route_line.clear_surfaces()
	if _route_segment+1 >= _route_path.size():
		return
	_route_line.surface_begin(Mesh.PRIMITIVE_LINE_STRIP, _route_ink)
	_route_line.surface_add_vertex(pos + Vector3.UP*.075)
	for i in range(_route_segment+1, _route_path.size()):
		_route_line.surface_add_vertex(_route_path[i] + Vector3.UP*.075)
	_route_line.surface_end()


func _show_route(path: PackedVector3Array, target: Vector3) -> void:
	_clear_route()
	if path.size() < 2:
		return
	if _route_root == null:
		_build_route_visuals()
	_route_previous = path[0]
	_route_segment = 0
	_route_distance = 0.
	_route_path = path
	_draw_remaining_line(path[0])
	var dots := PackedVector3Array()
	var pin_points := PackedVector3Array()
	var next_pin := PIN_START
	var total := 0.0
	_route_lengths.append(total)
	for i in range(1, path.size()):
		var a := path[i - 1]
		var b := path[i]
		var seg := a.distance_to(b)
		var start := total
		total += seg
		_route_lengths.append(total)
		if seg == 0.0:
			continue
		while (dots.size()+1)*DOT_STEP <= total:
			var p := a.lerp(b, ((dots.size()+1)*DOT_STEP-start)/seg)
			dots.append(p)
		while next_pin <= total and pin_points.size() < 36:
			pin_points.append(a.lerp(b, (next_pin-start)/seg))
			next_pin += PIN_STEP
	if not pin_points.is_empty() and next_pin-PIN_STEP > total-1.1:
		pin_points.resize(pin_points.size()-1)
	_update_markers(_route_batches[Marker.DOTS], dots, .085)
	_update_markers(_route_batches[Marker.RINGS], pin_points, .035)
	_update_markers(_route_batches[Marker.SHAFTS], pin_points, .295)
	_update_markers(_route_batches[Marker.GEMS], pin_points, .645)
	_route_root.get_node("DestinationPin").global_position = target + Vector3.UP * .02
	_route_root.show()
	_route_active = true
	_route_grace = 0.30


enum Marker { DOTS, RINGS, SHAFTS, GEMS }


func _update_markers(batch: MultiMesh, points: PackedVector3Array, height: float) -> void:
	# Restore the full prefix after trimming the previous path.
	batch.visible_instance_count = -1
	if batch.instance_count != points.size():
		batch.instance_count = points.size()
	# Destination first so shrinking the visible prefix removes passed markers.
	for i in points.size():
		batch.set_instance_transform(i, Transform3D(Basis.IDENTITY, points[-1-i] + Vector3.UP * height))


# Reuse the meshes, materials and light across clicks and server route updates.
func _build_route_visuals() -> void:
	_route_root = Node3D.new()
	_route_root.name = "ClickRoute"
	_route_root.hide()
	add_child(_route_root)
	_route_line = ImmediateMesh.new()
	_route_ink = _route_material(Color(0.10, 0.55, 1.0), false)
	var lmi := MeshInstance3D.new()
	lmi.name = "RouteLine"
	lmi.mesh = _route_line
	lmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_route_root.add_child(lmi)
	# Dots make the corridor readable at the 60-degree camera even where a
	# 1-pixel line aliases into the grass.
	var dot_mesh := SphereMesh.new()
	dot_mesh.radius = 0.055
	dot_mesh.height = 0.11
	dot_mesh.radial_segments = 8
	dot_mesh.rings = 4
	var dm := _route_material(Color(0.25, 0.72, 1.0), false)
	_add_pin_instances("RouteDots", dot_mesh, dm)
	_build_waypoint_pins()
	# Destination: blue vertical beam + octahedral head + base ring.
	var pin := Node3D.new()
	pin.name = "DestinationPin"
	_route_root.add_child(pin)
	var beam := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.035
	cyl.bottom_radius = 0.055
	cyl.height = 1.55
	beam.mesh = cyl
	beam.position.y = 0.80
	beam.material_override = _route_material(Color(0.10, 0.48, 1.0), true)
	beam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	pin.add_child(beam)
	var head := MeshInstance3D.new()
	var sm := SphereMesh.new()
	sm.radius = 0.13
	sm.height = 0.26
	sm.radial_segments = 4
	sm.rings = 2
	head.mesh = sm
	head.position.y = 1.72
	head.material_override = _route_material(Color(0.30, 0.78, 1.0), true)
	head.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	pin.add_child(head)
	var ring := MeshInstance3D.new()
	var tor := TorusMesh.new()
	tor.inner_radius = 0.17
	tor.outer_radius = 0.25
	ring.mesh = tor
	ring.rotation.x = PI * 0.5
	ring.position.y = 0.02
	ring.material_override = _route_material(Color(0.16, 0.62, 1.0), true)
	ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	pin.add_child(ring)
	var light := OmniLight3D.new()
	light.light_color = Color(0.15, 0.55, 1.0)
	light.light_energy = 0.9
	light.omni_range = 4.5
	light.shadow_enabled = false
	pin.add_child(light)


func _build_waypoint_pins() -> void:
	var gem := SphereMesh.new()
	gem.radius = 0.14
	gem.height = 0.28
	gem.radial_segments = 5
	gem.rings = 2
	var shaft := CylinderMesh.new()
	shaft.top_radius = 0.018
	shaft.bottom_radius = 0.035
	shaft.height = 0.48
	var ring := TorusMesh.new()
	ring.inner_radius = 0.095
	ring.outer_radius = 0.14
	var gem_mat := StandardMaterial3D.new()
	gem_mat.albedo_color = Color("8feaff")
	gem_mat.metallic = 0.8
	gem_mat.roughness = 0.12
	gem_mat.emission_enabled = true
	gem_mat.emission = Color("36bfff")
	gem_mat.emission_energy_multiplier = 1.4
	var shaft_mat := _route_material(Color("147bcb"), false)
	var ring_mat := _route_material(Color("56cfff"), false)
	_add_pin_instances("WaypointRings", ring, ring_mat)
	_add_pin_instances("WaypointShafts", shaft, shaft_mat)
	_add_pin_instances("WaypointGems", gem, gem_mat)


func _add_pin_instances(label: String, mesh: Mesh, material: Material) -> void:
	var instance := MultiMeshInstance3D.new()
	instance.name = label
	var multi := MultiMesh.new()
	multi.transform_format = MultiMesh.TRANSFORM_3D
	multi.mesh = mesh
	_route_batches.append(multi)
	instance.multimesh = multi
	instance.material_override = material
	instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_route_root.add_child(instance)


## Ray from the camera through the cursor, see pick_ground.  Water and off-nav clicks snap to the
## nearest navmesh point only when it is within 1.5 m; otherwise reject.
func attempt_click(screen: Vector2) -> Dictionary:
	var res := {"clicked": false, "found": false, "reason": "no_camera", "point": Vector3.ZERO,
		"hit": "none", "path": PackedVector3Array(), "length": 0.0, "straight": 0.0, "nearest": 0.0}
	_clear_route()
	if camera == null or nav == null or player == null:
		return res
	res["clicked"] = true
	var from := camera.project_ray_origin(screen)
	var hit := pick_ground(screen)
	if OS.get_environment("CLICK_DEBUG") == "1":
		print("CLICK_DBG screen=%s from=%s dir=%s hit=%s col=%s layer=%d" % [
			str(screen),str(from),str(camera.project_ray_normal(screen)),str(not hit.is_empty()),
			String((hit["collider"] as Node).name) if not hit.is_empty() else "none",
			(hit["collider"] as CollisionObject3D).collision_layer if not hit.is_empty() else -1])
	if hit.is_empty():
		res["reason"] = "no_ground"
		_rejected += 1
		_last_click = res
		return res
	# A bridge deck belongs to a solid mesh and still takes clicks.  A wall with
	# nothing walkable behind it does not.
	var hit_n: Vector3 = hit.get("normal", Vector3.UP)
	var flat_hit := hit_n.y >= 0.6
	if hit["blocked"]:
		res["hit"] = "building"
		res["reason"] = "blocked_building"
		_rejected += 1
		_last_click = res
		return res
	var p: Vector3 = hit["position"]
	res["point"] = p
	res["hit"] = "terrain"
	if nav.call("is_water", p):
		res["hit"] = "water"
		res["reason"] = "water"
		_rejected += 1
		_last_click = res
		return res
	var server_authoritative: bool = player.get("network") != null
	if server_authoritative:
		# The server owns the grid. Never advertise a local path it hasn't accepted.
		var net: Node = player.network
		if not net.route_received.is_connected(_confirmed_route):
			net.route_received.connect(_confirmed_route)
		res["found"] = player.move_to(p,true)
		if res.found:
			_route_request = net.pending_move
		res["reason"] = "requested" if res.found else "disconnected"
		_last_click = res
		return res
	var closest: Vector3 = nav.call("closest", p)
	var nd := p.distance_to(closest)
	if OS.get_environment("CLICK_DEBUG") == "1":
		print("CLICK_NAV p=%s closest=%s nd=%.3f" % [str(p),str(closest),nd])
	res["nearest"] = nd
	var path: PackedVector3Array = nav.call("path", player.global_position, closest)
	# Route on the navmesh whenever a route exists, even if the click landed well
	# off it.  The previous rule gave up as soon as the target was more than 1.5 m
	# from the mesh and walked in a straight line instead, which is why the player
	# ground into walls and props instead of going around them.  A straight line
	# is now only used when the navmesh offers no path at all.
	var gap := 1.0e9
	if path.size() >= 2:
		gap = path[path.size() - 1].distance_to(closest)
	var use_nav := path.size() >= 2 and gap <= 0.80
	var final_point := closest
	if not use_nav:
		# The destination sits on a navmesh island the player cannot reach -- an
		# elevated terrace whose stairs were never baked.  The fallback here used
		# to be a straight line, which drove the player into the cliff and left
		# them stuck.  Refuse rather than pretend it is walkable.
		if gap < 1.0e8:
			res["reason"] = "unreachable"
			res["nearest"] = closest.distance_to(p)
			_rejected += 1
			_last_click = res
			return res
		path = PackedVector3Array([player.global_position, p])
		final_point = p
		res["reason"] = "direct"
	# The navmesh is eroded, so its closest point can sit short of a walkable
	# click.  Walk that final leg directly, but only when it is short enough that
	# there is nothing to route around in it.
	var leg_limit := 8.0 if flat_hit else 3.0
	if use_nav and p.distance_to(closest) > 0.03 and p.distance_to(closest) <= leg_limit:
		path.append(p)
		final_point = p
	var length := 0.0
	for i in range(1, path.size()):
		length += path[i - 1].distance_to(path[i])
	res["found"] = true
	res["reason"] = "ok"
	res["path"] = path
	res["length"] = length
	res["straight"] = player.global_position.distance_to(final_point)
	res["point"] = final_point
	if combat != null:
		combat.move_requested()
	player.call("move_along", path)
	_show_route(path, final_point)
	_paths += 1
	_last_click = res
	return res


func _inside_building(p: Vector3) -> bool:
	for r in _building_rects:
		var c: Vector2 = r[0]
		var h: Vector2 = r[1]
		var yaw: float = r[2]
		var d := Vector2(p.x, p.z) - c
		var cs := cos(-yaw)
		var sn := sin(-yaw)
		var lx := d.x * cs - d.y * sn
		var lz := d.x * sn + d.y * cs
		if absf(lx) <= h.x and absf(lz) <= h.y:
			# Gate has a 3.6 m clear centre: only its jambs are solid.
			if String(r[3]) == "village_gate" and absf(lx) < 1.8:
				continue
			return true
	return false


func _is_water(p: Vector3) -> bool:
	var i := int(round(p.x + WATER_HALF))
	var j := int(round(p.z + WATER_HALF))
	if i < 0 or j < 0 or i >= WATER_GRID or j >= WATER_GRID:
		return false
	for dz in [-1, 0, 1]:
		for dx in [-1, 0, 1]:
			var ii: int = i + dx
			var jj: int = j + dz
			if ii >= 0 and jj >= 0 and ii < WATER_GRID and jj < WATER_GRID \
					and _water[jj * WATER_GRID + ii] != 0:
				return true
	return false


func debug_click_world(p: Vector3, allow_offscreen := false) -> Dictionary:
	# Direct obstacle assertions for the test matrix: a point on a building,
	# wall or pond is rejected even if the camera ray would graze past it.
	if _inside_building(p):
		return {"clicked": true, "found": false, "reason": "blocked_building", "point": p,
			"path": PackedVector3Array(), "length": 0.0, "straight": 0.0, "nearest": 0.0}
	if nav.call("is_water", p):
		return {"clicked": true, "found": false, "reason": "water", "point": p,
			"path": PackedVector3Array(), "length": 0.0, "straight": 0.0, "nearest": 0.0}
	var s := camera.unproject_position(p)
	var vp := camera.get_viewport().get_visible_rect().size
	if not allow_offscreen and (s.x < 0 or s.y < 0 or s.x > vp.x or s.y > vp.y):
		return {"clicked": false, "found": false, "reason": "offscreen", "point": p,
			"path": PackedVector3Array(), "length": 0.0, "straight": 0.0, "nearest": 0.0}
	# For logic tests, project_ray still gives the ray through p even when the
	# point is just outside the viewport rectangle.
	var from := camera.project_ray_origin(s)
	var to := from + camera.project_ray_normal(s) * 800.0
	var q := PhysicsRayQueryParameters3D.create(from, to, 3)
	q.exclude = [player.get_rid()]
	var hit := pick_world(q)
	if hit.is_empty():
		return {"clicked": true, "found": false, "reason": "no_ground", "point": p,
			"path": PackedVector3Array(), "length": 0.0, "straight": 0.0, "nearest": 0.0}
	var col := hit["collider"] as CollisionObject3D
	if col != null and (col.collision_layer & 2) != 0:
		return {"clicked": true, "found": false, "reason": "blocked_building", "point": hit["position"],
			"path": PackedVector3Array(), "length": 0.0, "straight": 0.0, "nearest": 0.0}
	return attempt_click(s)


func toggle_free_camera() -> void:
	if free_cam:
		_exit_free_camera()
	else:
		_enter_free_camera()


func _enter_free_camera() -> void:
	if player == null or camera == null:
		return
	free_cam = true
	_apply_scenery_quality()
	_free_return = 0.0
	_free_drag = false
	_free_impact_strength = 0.0
	_free_impact_elapsed = 0.0
	_free_yaw = camera.rotation.y
	_free_pitch = camera.rotation.x
	free_speed = 14.0
	player.call("set_inspection_freeze", true)
	if hover_ring != null:
		hover_ring.hide_ring()
	if cursor_overlay != null:
		cursor_overlay.set_state(0)


## --free-camera launch view. The review cave opens on an elevated overview of
## the 70 m arena so all four dragons are in frame; every WASD/QE/drag input
## moves the camera freely from there.
func _enter_free_camera_view() -> void:
	if free_cam or player == null or camera == null:
		return
	_enter_free_camera()
	print("FREE_CAMERA_LAUNCH region=%s pos=%s" % [
		RegionState.current_id(), str(camera.global_position)])
	if RegionState.current_id() == "dragon_lair_review":
		debug_free_pose(Vector3(0.0, 22.0, 24.0), Vector3(0.0, 3.0, 0.0))
		if combat != null and combat.hud != null:
			combat.hud.notify("Lair inspection  ·  WASD/arrows move  ·  drag LMB look  ·  Q/E rise/fall  ·  Shift fast  ·  wheel speed  ·  F leaves free camera", 14.0)


func _exit_free_camera() -> void:
	if player == null or camera == null:
		return
	_free_drag = false
	free_cam = false
	_free_impact_strength = 0.0
	_free_impact_elapsed = 0.0
	_apply_scenery_quality()
	# Capture the free pose, snap the follow rig to its exact target, then
	# restore the free pose and ease between them.
	var from_pos := camera.global_position
	var from_quat := camera.global_transform.basis.get_rotation_quaternion()
	focus = player.global_position
	cam_dist = CAM_START_DIST
	_place_camera(true)
	_free_from_pos = from_pos
	_free_from_quat = from_quat
	_free_to_pos = camera.global_position
	_free_to_quat = camera.global_transform.basis.get_rotation_quaternion()
	camera.global_position = from_pos
	camera.quaternion = from_quat
	_free_return = 0.32


func _process_free_camera(delta: float) -> void:
	if get_tree().has_group("rpg_modal"):
		return
	# Six degrees of freedom, no collision, no clamp, no navmesh.  The player
	# is frozen at his exact transform; only this camera moves.
	camera.rotation = Vector3(_free_pitch, _free_yaw, 0.0)
	var move := Vector3.ZERO
	var fwd := -camera.global_transform.basis.z
	var right := camera.global_transform.basis.x
	if Controls.held(KEY_W) or Controls.held(KEY_UP):
		move += fwd
	if Controls.held(KEY_S) or Controls.held(KEY_DOWN):
		move -= fwd
	if Controls.held(KEY_A) or Controls.held(KEY_LEFT):
		move -= right
	if Controls.held(KEY_D) or Controls.held(KEY_RIGHT):
		move += right
	if Controls.held(KEY_Q) or Controls.held(KEY_SPACE):
		move += Vector3.UP
	if Controls.held(KEY_E) or Controls.held(KEY_CTRL):
		move -= Vector3.UP
	if move.length_squared() > 0.0:
		var boost := 4.0 if Controls.held(KEY_SHIFT) else 1.0
		camera.global_position += move.normalized() * free_speed * boost * delta
	if _free_impact_strength > 0.0:
		_free_impact_elapsed += delta
		var t := _free_impact_elapsed
		camera.rotate_object_local(Vector3.BACK,
			_free_impact_strength * (0.014 * sin(67.0 * t) + 0.005 * sin(101.0 * t)))
		camera.rotate_object_local(Vector3.RIGHT, _free_impact_strength * 0.0045 * sin(79.0 * t))
		_free_impact_strength = maxf(0.0, _free_impact_strength - delta * 2.0)


func _process_camera_return(delta: float) -> void:
	_free_return = maxf(0.0, _free_return - delta)
	var t := 1.0 - _free_return / 0.32
	var e := t * t * (3.0 - 2.0 * t)
	camera.global_position = _free_from_pos.lerp(_free_to_pos, e)
	camera.quaternion = _free_from_quat.slerp(_free_to_quat, e)
	if _free_return <= 0.0:
		camera.global_position = _free_to_pos
		camera.quaternion = _free_to_quat
		player.call("set_inspection_freeze", false)
		focus = player.global_position
		cam_dist = CAM_START_DIST
		_place_camera(true)


func debug_free_pose(pos: Vector3, look_at_pos: Vector3) -> void:
	if camera == null:
		return
	camera.global_position = pos
	camera.look_at(look_at_pos, Vector3.UP)
	_free_yaw = camera.rotation.y
	_free_pitch = camera.rotation.x


func debug_teleport(p: Vector3) -> void:
	player.global_position = p
	player.velocity = Vector3.ZERO
	focus = p
	_place_camera(true)


func debug_camera_to(p: Vector3, dist: float = 24.0) -> void:
	focus = p
	cam_dist = clampf(dist, CAM_MIN_DIST, CAM_MAX_DIST)
	_place_camera(true)


## Headless/offscreen visual check: free camera, a few angles, PNG to user://.
func _screenshot_mode() -> void:
	# QA stills should show the world, not the in-viewport pointer overlay.
	if cursor_overlay != null:
		cursor_overlay.visible = false
	if hover_ring != null:
		hover_ring.visible = false
	await get_tree().create_timer(3.5).timeout
	var lair_scenery := get_tree().get_first_node_in_group("dragon_lair_scenery")
	if lair_scenery != null and lair_scenery.has_method("skill_preview_ready"):
		var shot_wait := 0.0
		while shot_wait < 8.0 and not bool(lair_scenery.call("skill_preview_ready")):
			await get_tree().process_frame
			shot_wait += get_process_delta_time()
	var region := ""
	var reg := get_node_or_null("/root/RegionState")
	if reg != null:
		region = String(reg.call("current_id"))
	if region.is_empty() and map.has_method("region_id"):
		region = String(map.call("region_id"))
	if region.is_empty():
		region = "region"
	var shots: Array = []
	match region:
		"dragon_lair":
			shots = [
				# Elevated overview of the enlarged arena and its v1 boss.
				[Vector3(0.0, 18.0, 24.0), Vector3(0.0, 5.0, -3.0)],
				# Three-quarter of the dragon with the crystal wall and hoard.
				[Vector3(16.0, 9.5, 17.0), Vector3(0.0, 5.0, -3.0)],
				# The obsidian portal, seen from inside the safe vestibule.
				[Vector3(4.5, 6.2, 38.0), Vector3(0.0, 4.4, 43.0)],
			]
		"dragon_lair_review":
			shots = [
				# High overview of the irregular arena, all four walking dragons.
				[Vector3(0.0, 22.0, 24.0), Vector3(0.0, 3.0, 0.0)],
				# The safe vestibule, seen from just inside the portal looking out.
				[Vector3(0.0, 7.2, 41.5), Vector3(0.0, 4.0, 28.0)],
				# The obsidian portal from inside the vestibule.
				[Vector3(4.5, 6.2, 38.0), Vector3(0.0, 4.4, 43.0)],
				# Three-quarter of the walking v2 with the crystal wall and hoard.
				[Vector3(16.0, 9.5, 17.0), Vector3(0.0, 4.0, -2.0)],
			]
		"island":
			shots = [
				[Vector3(0.0, 34.0, 38.0), Vector3(0.0, 1.0, 0.0)],
				[Vector3(-32.0, 20.0, 30.0), Vector3(-28.0, 1.0, 18.0)],
				[Vector3(38.0, 22.0, -34.0), Vector3(32.0, 1.0, -28.0)],
			]
		"town":
			shots = [
				[Vector3(0.0, 24.0, 26.0), Vector3(0.0, 1.0, 0.0)],
				[Vector3(28.0, 18.0, 30.0), Vector3(24.0, 1.0, 20.0)],
				[Vector3(-28.0, 18.0, -24.0), Vector3(-24.0, 1.0, -16.0)],
			]
		"desert":
			shots = [
				[Vector3(0.0, 26.0, 28.0), Vector3(0.0, 1.0, 0.0)],
				[Vector3(26.0, 18.0, 30.0), Vector3(22.0, 1.0, 20.0)],
				[Vector3(-28.0, 20.0, 26.0), Vector3(-24.0, 1.0, 18.0)],
			]
		_:
			shots = [[Vector3(0.0, 26.0, 28.0), Vector3(0.0, 1.0, 0.0)]]
	# QA: capture the normal RPG camera before switching to the free camera.
	if OS.get_cmdline_user_args().has("--player-shot"):
		DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("user://screenshots"))
		if camera != null:
			print("PLAYER_CAMERA pos=%s focus=%s dist=%.2f" % [
				str(camera.global_position), str(focus),
				camera.global_position.distance_to(focus)])
		await _save_viewport_shot(region, "player")
	_enter_free_camera()
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("user://screenshots"))
	# A tight QA shot of the active dragon skill.  The acting actor supplies the
	# camera target; the default review stills remain zoomed out for the arena.
	if region == "dragon_lair_review" and OS.get_cmdline_user_args().has("--dragon-skill-focus"):
		var skill_actor := "adult"
		var skill_name := ""
		for arg in OS.get_cmdline_user_args():
			if arg.begins_with("--dragon-skill="):
				var skill_value := arg.trim_prefix("--dragon-skill=")
				if skill_value.contains(":"):
					skill_actor = skill_value.get_slice(":", 0).to_lower()
					skill_name = skill_value.get_slice(":", 1).to_lower()
				else:
					skill_name = skill_value.to_lower()
				break
		var focus_target := Vector3(0.0, 4.2, 0.7)
		var focus_camera := Vector3(14.5, 8.2, 18.0)
		if skill_actor == "frost":
			focus_target = Vector3(-18.5, 1.5, 5.0)
			focus_camera = Vector3(-8.5, 4.1, 13.0)
		elif skill_actor == "fire":
			focus_target = Vector3(18.5, 1.5, 5.0)
			focus_camera = Vector3(8.5, 4.1, 13.0)
		elif skill_actor == "thunder":
			focus_target = Vector3(0.0, 1.6, 10.0)
			focus_camera = Vector3(2.5, 4.6, 18.5)
		# Wingstorm now leaves the floor and climbs into the Fly loop.  The
		# regular character close-up frames the ground pose, so give the flight
		# sequence a little more height and distance.
		if skill_name in ["wingstorm", "wing_storm", "wing", "tempest"]:
			if skill_actor == "frost":
				focus_target = Vector3(-18.5, 2.1, 5.0)
				focus_camera = Vector3(-8.5, 4.8, 13.5)
			elif skill_actor == "fire":
				focus_target = Vector3(18.5, 2.1, 5.0)
				focus_camera = Vector3(8.5, 4.8, 13.5)
			elif skill_actor == "thunder":
				focus_target = Vector3(0.0, 2.2, 10.0)
				focus_camera = Vector3(2.5, 5.2, 19.0)
			else:
				focus_target = Vector3(0.0, 5.4, 0.8)
				focus_camera = Vector3(15.2, 9.7, 19.5)
		debug_free_pose(focus_camera, focus_target)
		await _save_viewport_shot(region, "skill")
	for i in shots.size():
		var shot: Array = shots[i]
		debug_free_pose(shot[0] as Vector3, shot[1] as Vector3)
		await _save_viewport_shot(region, str(i))
	# One close-up of the densest knot of populated actors, so the screenshot
	# set shows readable character detail instead of only a wide layout view.
	var pop := get_tree().get_nodes_in_group("population")
	if not pop.is_empty():
		var best: Node3D = null
		var best_count := -1
		var best_group: Array[Node3D] = []
		for a in pop:
			if not (a is Node3D):
				continue
			var group: Array[Node3D] = []
			for b in pop:
				if b is Node3D and (a as Node3D).global_position.distance_to((b as Node3D).global_position) <= 14.0:
					group.append(b as Node3D)
			if group.size() > best_count:
				best_count = group.size()
				best = a as Node3D
				best_group = group
		if best != null:
			var centre := Vector3.ZERO
			for a in best_group:
				centre += a.global_position
			centre /= maxf(float(best_group.size()), 1.0)
			debug_free_pose(centre + Vector3(0.0, 15.0, 15.0), centre + Vector3(0.0, 1.1, 0.0))
			await _save_viewport_shot(region, "cluster")
		# A high three-quarter shot that contains every populated actor, so the
		# whole distribution is visible in one frame.
		var lo := Vector3(1.0e9, 1.0e9, 1.0e9)
		var hi := Vector3(-1.0e9, -1.0e9, -1.0e9)
		for a in pop:
			if a is Node3D:
				lo = lo.min((a as Node3D).global_position)
				hi = hi.max((a as Node3D).global_position)
		var mid := (lo + hi) * 0.5
		var radius := maxf((hi - lo).length() * 0.5, 20.0)
		var h := maxf(45.0, radius * 1.45)
		debug_free_pose(mid + Vector3(0.0, h, h), mid)
		await _save_viewport_shot(region, "overview")
	get_tree().quit()


func _save_viewport_shot(region: String, suffix: String) -> void:
	for _f in 8:
		await get_tree().process_frame
	await get_tree().create_timer(0.15).timeout
	var img := get_viewport().get_texture().get_image()
	var path := "user://screenshots/%s_%s.png" % [region, suffix]
	var err := img.save_png(path)
	print("SCREENSHOT region=%s i=%s size=%s err=%d path=%s" % [
		region, suffix, str(img.get_size()), err, ProjectSettings.globalize_path(path)])


func stats() -> Dictionary:
	return {"paths": _paths, "rejected": _rejected, "last": _last_click}


func debug_hover_screen(s: Vector2) -> void:
	_debug_hover = s
	if cursor_overlay != null and cursor_overlay.has_method("debug_set_position"):
		cursor_overlay.call("debug_set_position", s)
	_hover_clock = 1.0


func debug_set_zoom(d: float) -> void:
	cam_dist = clampf(d, CAM_MIN_DIST, CAM_MAX_DIST)
	_place_camera(true)


func debug_camera_state() -> Dictionary:
	var ground := 0.0
	if camera != null and player != null:
		var q := PhysicsRayQueryParameters3D.create(
			Vector3(camera.global_position.x, 160.0, camera.global_position.z),
			Vector3(camera.global_position.x, -80.0, camera.global_position.z), 1)
		q.exclude = [player.get_rid()]
		var h := player.get_world_3d().direct_space_state.intersect_ray(q)
		if not h.is_empty():
			ground = float(h["position"].y)
	return {"focus": focus, "offset": Vector3.ZERO, "dist": cam_dist,
		"cam": camera.global_position if camera != null else Vector3.ZERO,
		"clearance": (camera.global_position.y - ground) if camera != null else 0.0}


func debug_probe_screen(s: Vector2) -> Dictionary:
	var from := camera.project_ray_origin(s)
	var to := from + camera.project_ray_normal(s) * 800.0
	var q := PhysicsRayQueryParameters3D.create(from, to, 3)
	q.exclude = [player.get_rid()]
	var h := player.get_world_3d().direct_space_state.intersect_ray(q)
	if h.is_empty():
		return {"hit": false}
	var col := h["collider"] as CollisionObject3D
	return {"hit": true, "point": h["position"], "name": col.name if col != null else "",
		"layer": col.collision_layer if col != null else 0,
		"interactive": _is_interactive_node(col) if col != null else false}


## Opt-in, wall-clock profiling. Physics may fall behind real time when the
## step cap is reached, so neither `delta` nor a presumed 120 ticks is a valid
## denominator. Timers below use the actual player tick/call counts.
## Engine process/physics monitors are last-frame snapshots, not additive
## components of our wall-clock frame measurements. Render "primitives" count
## vertices/indices over passes; they must not be labelled as triangle counts.
var _perf_enabled := OS.get_environment("PERF_LOG") == "1"
## The standalone benchmark consumes the same counters in defined phases.
var _perf_external_sampling := false
var _perf_start_us := -1
var _perf_previous_us := -1
var _perf_start_physics := 0
var _perf_frame_ms := PackedFloat64Array()


func _perf_sample(_delta: float) -> void:
	if not _perf_enabled or _perf_external_sampling:
		return
	_perf_sample_at(Time.get_ticks_usec())


func _perf_sample_at(now: int) -> void:
	if _perf_start_us < 0:
		_perf_start_us = now
		_perf_previous_us = now
		_perf_start_physics = Engine.get_physics_frames()
		# Discard work before this window, including initial model fitting.
		if player != null:
			player.call("perf_take")
		print("PERF_CONTEXT godot=%s renderer=%s driver=%s display=%s physics_target_hz=%d max_steps_per_frame=%d time_scale=%.3f" % [
			Engine.get_version_info().get("string", "unknown"),
			RenderingServer.get_current_rendering_method(),
			RenderingServer.get_current_rendering_driver_name(),
			DisplayServer.get_name(), Engine.physics_ticks_per_second,
			Engine.max_physics_steps_per_frame, Engine.time_scale])
		return
	_perf_frame_ms.append(float(now - _perf_previous_us) / 1000.0)
	_perf_previous_us = now
	var elapsed_us := now - _perf_start_us
	if elapsed_us < 2000000:
		return
	var physics_frames := Engine.get_physics_frames()
	var counters: Dictionary = player.call("perf_take") if player != null else {}
	var m := _perf_window_metrics(_perf_frame_ms, elapsed_us,
		physics_frames - _perf_start_physics, counters)
	var spd := Vector2(player.velocity.x, player.velocity.z).length() if player != null else 0.0
	print("PERF wall_s=%.3f frames=%d fps=%.1f frame_ms_mean=%.2f p50=%.2f p95=%.2f p99=%.2f max=%.2f engine_proc_last_ms=%.2f engine_phys_last_ms=%.2f draws=%d vertex_indices=%d render_objs=%d velocity_xz=%.2f" % [
		m.wall_s, m.frames, m.fps, m.frame_ms_mean, m.frame_ms_p50,
		m.frame_ms_p95, m.frame_ms_p99, m.frame_ms_max,
		Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0,
		Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0,
		int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)),
		int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)),
		int(Performance.get_monitor(Performance.RENDER_TOTAL_OBJECTS_IN_FRAME)), spd])
	# active_objs is the engine physics monitor, not an actor/AI count.
	print("PHYS3D ticks=%d hz=%.2f ticks_per_frame=%.2f target_hz=%d active_objs=%d pairs=%d islands=%d" % [
		physics_frames - _perf_start_physics, m.physics_hz, m.physics_per_frame,
		Engine.physics_ticks_per_second,
		int(Performance.get_monitor(Performance.PHYSICS_3D_ACTIVE_OBJECTS)),
		int(Performance.get_monitor(Performance.PHYSICS_3D_COLLISION_PAIRS)),
		int(Performance.get_monitor(Performance.PHYSICS_3D_ISLAND_COUNT))])
	print("PLAYERCOST ticks=%d total_ms_tick=%.3f move_ms_tick=%.3f water_ms_tick=%.3f glue_ms_tick=%.3f path_calls=%d distance_xz=%.3f achieved_mps=%.3f" % [
		m.player_ticks, m.player_ms_tick, m.move_ms_tick, m.water_ms_tick,
		m.glue_ms_tick, int(counters.get("path_calls", 0)),
		float(counters.get("distance_xz", 0.0)), m.achieved_mps])
	# Sole queries may also come from a diagnostic; use calls, not ticks.
	print("SOLECOST calls=%d ms_call=%.3f cache_samples=%d cache_bones=%d" % [
		int(counters.get("sole_calls", 0)), m.sole_ms_call,
		int(counters.get("sole_samples", 0)), int(counters.get("sole_bones", 0))])
	_perf_start_us = now
	_perf_start_physics = physics_frames
	_perf_frame_ms.clear()


## Separate arithmetic from sampling so units and low-FPS windows can be
## regression-tested without a renderer, imported assets, or real-time waits.
static func _perf_window_metrics(frame_ms: PackedFloat64Array, elapsed_us: int,
		physics_ticks: int, counters: Dictionary) -> Dictionary:
	var wall_s := maxf(float(elapsed_us) / 1000000.0, 0.000001)
	var frames := frame_ms.size()
	var ticks := int(counters.get("ticks", 0))
	var tick_divisor := float(maxi(ticks, 1)) * 1000.0
	var ordered := frame_ms.duplicate()
	ordered.sort()
	return {
		"wall_s": wall_s, "frames": frames, "fps": float(frames) / wall_s,
		"frame_ms_mean": wall_s * 1000.0 / float(maxi(frames, 1)) if frames > 0 else 0.0,
		"frame_ms_p50": _perf_percentile(ordered, 0.50),
		"frame_ms_p95": _perf_percentile(ordered, 0.95),
		"frame_ms_p99": _perf_percentile(ordered, 0.99),
		"frame_ms_max": ordered[-1] if not ordered.is_empty() else 0.0,
		"physics_hz": float(physics_ticks) / wall_s,
		"physics_per_frame": float(physics_ticks) / float(maxi(frames, 1)),
		"player_ticks": ticks,
		"player_ms_tick": float(counters.get("player_us", 0)) / tick_divisor,
		"move_ms_tick": float(counters.get("move_us", 0)) / tick_divisor,
		"water_ms_tick": float(counters.get("water_us", 0)) / tick_divisor,
		"glue_ms_tick": float(counters.get("glue_us", 0)) / tick_divisor,
		"sole_ms_call": float(counters.get("sole_us", 0)) / (float(maxi(int(counters.get("sole_calls", 0)), 1)) * 1000.0),
		"achieved_mps": float(counters.get("distance_xz", 0.0)) / wall_s,
	}


static func _perf_percentile(ordered: PackedFloat64Array, fraction: float) -> float:
	if ordered.is_empty():
		return 0.0
	# Nearest-rank percentile; at least one sample contributes, even below 1 Hz.
	return ordered[clampi(ceili(fraction * ordered.size()) - 1, 0, ordered.size() - 1)]


## Distant actors do not need to simulate.
##
## Every CharacterBody3D runs its own move_and_slide against the whole world
## each physics tick, so cost scales with total population regardless of
## whether any two of them ever touch.  Sleeping the ones far from the player
## makes that cost scale with what is near you instead.
const ACTOR_FULL_RADIUS := 45.0
var _throttle_clock := 0.0

func _throttle_actors(delta: float) -> void:
	if player == null:
		return
	_throttle_clock += delta
	if _throttle_clock < 0.5:
		return
	_throttle_clock = 0.0
	# Diagnostics deliberately disable actor physics regardless of distance.
	# Never resurrect those callbacks when an actor is near the player.
	var diagnostic_args := OS.get_cmdline_user_args()
	if diagnostic_args.has("--nopop") or diagnostic_args.has("--minphys"):
		return
	var pp := player.global_position
	var slept := 0
	# Only locally simulated creatures opt in. Portraits live in a separate
	# world and network replicas get their positions from snapshots.
	for body: CharacterBody3D in get_tree().get_nodes_in_group("distance_simulated"):
		if body.get_world_3d() != player.get_world_3d():
			continue
		var near := pp.distance_to(body.global_position) < ACTOR_FULL_RADIUS
		if body.is_physics_processing() != near:
			body.set_physics_process(near)
			if not near:
				slept += 1
	if slept > 0 and OS.get_environment("PERF_LOG") == "1":
		print("THROTTLE slept=%d" % slept)


## Graphics test switches, so the cost of each layer can be measured from the
## command line instead of guessed at.
##
##   --noshadow   disable every light's shadow
##   --norefl     SSR / SSAO / SSIL / SDFGI / glow off
##   --noocc      same as --norefl (ambient occlusion family)
##   --nofog      disable regular and volumetric fog
##   --unshaded   viewport unshaded debug draw (no lighting, no shaders)
##   --no-render-lods  disable automatic mesh LOD selection for an A/B test
var _cli_gfx_applied := false

func _apply_cli_graphics() -> void:
	var a := OS.get_cmdline_user_args()
	# Atmosphere owns the active sun and environment outside current_scene.
	# Searching only Game left its sun shadows on during --noshadow tests.
	var root := get_tree().root
	if root == null:
		return
	if a.has("--ssao") or a.has("--nossao"):
		var ssao_on := a.has("--ssao")
		var s_n := 0
		for w in root.find_children("*", "WorldEnvironment", true, false):
			var we := w as WorldEnvironment
			if we != null and we.environment != null:
				we.environment.ssao_enabled = ssao_on
				s_n += 1
		print("CLI_GFX ssao=%s envs=%d" % [str(ssao_on), s_n])
	if a.has("--noshadow"):
		var n := 0
		for l in root.find_children("*", "Light3D", true, false):
			var lt := l as Light3D
			if lt != null:
				lt.shadow_enabled = false
				n += 1
		print("CLI_GFX shadow_off lights=%d" % n)
	if a.has("--norefl") or a.has("--noocc") or a.has("--nofog"):
		var no_reflections := a.has("--norefl") or a.has("--noocc")
		var e_count := 0
		for w in root.find_children("*", "WorldEnvironment", true, false):
			var we := w as WorldEnvironment
			if we == null or we.environment == null:
				continue
			var env := we.environment
			if no_reflections:
				env.ssr_enabled = false
				env.ssao_enabled = false
				env.ssil_enabled = false
				env.sdfgi_enabled = false
				env.glow_enabled = false
			if a.has("--nofog"):
				env.fog_enabled = false
				env.volumetric_fog_enabled = false
			we.environment = env
			e_count += 1
		if e_count == 0:
			# The map may set the environment straight on the World3D instead of
			# using a WorldEnvironment node.
			var w3 := get_viewport().world_3d
			if w3 != null and w3.environment != null:
				var env3 := w3.environment
				if no_reflections:
					env3.ssr_enabled = false
					env3.ssao_enabled = false
					env3.ssil_enabled = false
					env3.sdfgi_enabled = false
					env3.glow_enabled = false
				if a.has("--nofog"):
					env3.fog_enabled = false
					env3.volumetric_fog_enabled = false
				w3.environment = env3
				e_count = 1
		print("CLI_GFX environments=%d effects_off=%s fog_off=%s" % [
			e_count, str(no_reflections), str(a.has("--nofog"))])
	if a.has("--no-render-lods"):
		get_viewport().mesh_lod_threshold = 0.0
		print("CLI_GFX render_lods_off")
	if a.has("--unshaded"):
		get_viewport().debug_draw = Viewport.DEBUG_DRAW_UNSHADED
		print("CLI_GFX unshaded")
	if a.has("--novsync"):
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
		print("CLI_GFX vsync_off")


## --minphys: strip every physics body except the player and the ground/walkable
## surfaces, so the cost of "everything else" can be measured on its own.
var _minphys_done := false

func _apply_minphys() -> void:
	if not OS.get_cmdline_user_args().has("--minphys"):
		return
	var root := get_tree().current_scene
	if root == null:
		return
	var kept := 0
	var off := 0
	for n in root.find_children("*", "PhysicsBody3D", true, false):
		if n == player:
			continue
		var pb := n as PhysicsBody3D
		if pb == null:
			continue
		var nm := String(pb.name)
		var is_floor := pb is StaticBody3D and (nm.begins_with("GroundCollision")
				or nm.begins_with("Walkable"))
		if is_floor:
			kept += 1
			continue
		pb.collision_layer = 0
		pb.collision_mask = 0
		if pb is CharacterBody3D:
			(pb as CharacterBody3D).set_physics_process(false)
		off += 1
	print("MINPHYS kept_ground=%d disabled=%d" % [kept, off])


## --nopop: spawners skip generation and actor _ready guards handle late actors.
## This pass also disables any already-authored population, including child
## animation work and collision, without hiding unrelated monster-named props.
var _nopop_done := false

func _apply_nopop() -> void:
	if not OS.get_cmdline_user_args().has("--nopop"):
		return
	var root := get_tree().current_scene
	if root == null:
		return
	var hidden := 0
	for n in root.find_children("*", "CharacterBody3D", true, false):
		var body := n as CharacterBody3D
		if body == null or body == player:
			continue
		if not (body is PopulationActor or body is MonsterActor or body.is_in_group("population")):
			continue
		body.visible = false
		body.collision_layer = 0
		body.collision_mask = 0
		body.set_physics_process(false)
		body.process_mode = Node.PROCESS_MODE_DISABLED
		hidden += 1
	print("NOPOP hidden=%d" % hidden)


## --switchtest: switch region automatically N frames after start, so the
## reload path can be reproduced without a display or keyboard.
var _switch_frames := -1

func _maybe_auto_switch() -> void:
	var target := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--switchtest"):
			target = a
	if target == "":
		return
	if _switch_frames < 0:
		_switch_frames = 0
	_switch_frames += 1
	if _switch_frames != 90:
		return
	print("SWITCHTEST firing")
	_switch_region(1)


## --lum: measure the average screen luminance of the running map.
##
## Per-region lighting is not authored, so brightness differences come from the
## assets themselves.  This turns "too dark / too bright" into a number.
var _lum_frames := 0

func _maybe_lum_probe() -> void:
	if not OS.get_cmdline_user_args().has("--lum"):
		return
	_lum_frames += 1
	if _lum_frames != 120:
		return
	# Isolate the asset from the region pipeline: hide the conditioned map and
	# drop in the untouched GLBs, so a missing city can be attributed to one or
	# the other.
	if OS.get_cmdline_user_args().has("--rawscene"):
		var scene := get_tree().current_scene
		if scene == null:
			scene = get_parent()
		var map_node := scene.get_node_or_null("Map") if scene != null else null
		if map_node is Node3D:
			(map_node as Node3D).visible = false
		var raw := Node3D.new()
		raw.name = "RawLayers"
		scene.add_child(raw)
		var util := preload("res://scripts/glb_util.gd")
		for p in ["res://assets/worlds/ruins2/ruins2_terrain.glb",
				"res://assets/worlds/ruins2/ruins2_keep.glb",
				"res://assets/worlds/ruins2/ruins2_landmarks.glb",
				"res://assets/worlds/ruins2/ruins2_flora.glb"]:
			var inst = util.instantiate_raw(p)
			if inst != null:
				raw.add_child(inst)
		print("RAWSCENE layers=%d" % raw.get_child_count())
		await RenderingServer.frame_post_draw
		await RenderingServer.frame_post_draw

	if OS.get_cmdline_user_args().has("--overview") and camera != null:
		var tgt := Vector3(0.0, 4.0, 0.0)
		var off := Vector3(110.0, 85.0, 110.0)
		var tv := OS.get_environment("OVERVIEW_TGT")
		var ov := OS.get_environment("OVERVIEW_OFF")
		if tv != "":
			var tp := tv.split(",")
			if tp.size() == 3:
				tgt = Vector3(float(tp[0]), float(tp[1]), float(tp[2]))
		if ov != "":
			var op := ov.split(",")
			if op.size() == 3:
				off = Vector3(float(op[0]), float(op[1]), float(op[2]))
		camera.global_position = tgt + off
		camera.look_at(tgt, Vector3.UP)
		await RenderingServer.frame_post_draw
		await RenderingServer.frame_post_draw
		await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	if img == null:
		print("LUM no image")
		get_tree().quit()
		return
	var shot := OS.get_environment("SHOT")
	if shot != "":
		img.save_png(shot)
		print("LUM saved=%s" % shot)
	img.resize(64, 36, Image.INTERPOLATE_BILINEAR)
	var total := 0.0
	var n := 0
	for y in img.get_height():
		for x in img.get_width():
			var c := img.get_pixel(x, y)
			total += 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b
			n += 1
	var mean := total / maxf(float(n), 1.0)
	print("LUM region=%s mean=%.4f" % [str(RegionState.current_id()), mean])
	get_tree().quit()
