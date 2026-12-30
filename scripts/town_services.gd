extends CanvasLayer
const Quests := preload("res://scripts/quests.gd")
const Goods := preload("res://scripts/town_goods.gd")
const Style := preload("res://scripts/rpg_skin.gd")
const Furniture := preload("res://scripts/town_furniture.gd")
const NAMES := {Goods.MARKET:"Town Trader",Goods.BENCH:"Crafting Bench",Goods.BANKER:"Banker",Goods.AUCTIONEER:"Auctioneer",
	Goods.GUIDE:"Elara · Newbie Guide",Goods.HUNTER:"Hunter",Goods.SMITH:"Blacksmith",Goods.PORTAL:"Teleporter",
	109:"Sawmill I",110:"Sawmill II",111:"Sawmill III",
	112:"Smelter I",113:"Smelter II",114:"Smelter III",
	115:"Essence Refiner I",116:"Essence Refiner II",117:"Essence Refiner III",Goods.ARENA:"Varric  ·  Arena Manager"}
var smelter: Control
var extractor: Control
var mill: Control
var game: Node
var bodies := {}
var labels := {}
var target := 0
var actions := preload("res://scripts/rpg_dialog.gd").new()
var bench := preload("res://scripts/crafting_panel.gd").new()
var hunter_title := "Hunter"
var auction: Control
var smith: Control
var smuggler: Control
var bank: Control
var menu := preload("res://scripts/town_menu.gd").new()
var quest_menu := preload("res://scripts/quest_dialog.gd").new()
var road_portals

const Cast = preload("res://scripts/townsfolk.gd")
var roster: Dictionary = {}
var approaches := {}
var last_layout: Dictionary = {}
var last_gates := {}
var city_contacts: Array[Node3D] = []
var city_loops: Dictionary[int, AnimationPlayer] = {}
var chatter := 2.0
var speaker := 0
const Camp = preload("res://scripts/smuggler_camp.gd")
var camp: Camp

func _market_crew() -> Camp:
	if not camp:
		camp = Camp.new()
		game.map.add_child(camp)
	return camp


func _villager(key: String) -> StaticBody3D:
	var actor := Cast.create(key)
	var body := StaticBody3D.new()
	game.map.add_child(body)
	# Villagers can move in the editor without a nav bake. Leave the pick
	# ray (mask 11) active without blocking the player's path (mask 3).
	body.collision_layer = 8 if RegionState.current_id() in ["town","desert"] else 2
	body.add_child(actor)
	actor.name = key
	body.set_meta("person",key)
	if roster[key].get("activity","") in ["skywatch","shisha"]:
		city_contacts.append(body)
	var hit := CollisionShape3D.new()
	var shape := CapsuleShape3D.new()
	shape.radius = .4
	shape.height = float(roster[key].height)
	hit.shape = shape
	hit.position.y = shape.height*.5
	body.add_child(hit)
	for part in actor.find_children("*","MeshInstance3D",true,false):
		part.visibility_range_end = 48
	return body

func _remove_actor(id: int) -> void:
	if target == id:
		target = 0
	if menu.station == id and menu.visible:
		menu.cancel()
	labels[id].queue_free()
	labels.erase(id)
	city_contacts.erase(bodies[id])
	bodies[id].queue_free()
	bodies.erase(id)
	approaches.erase(id)
	city_loops.erase(id)

## The travel gate moved in the map editor. Some gates are built into the map.
func _apply_gate(gates: Dictionary) -> void:
	if is_same(gates,last_gates) or not bodies.has(Goods.PORTAL):
		return
	last_gates = gates
	var region := RegionState.current_id()
	var gate: Dictionary = gates.get("travel_"+region,{})
	if gate.is_empty() or region in ["town","dragon_lair","dragon_lair_review"]:
		return
	RegionState.portal_position = Vector3(gate.position[0],gate.position[1],gate.position[2])
	RegionState.portal_approach = Vector3(gate.approach[0],gate.approach[1],gate.approach[2])
	bodies[Goods.PORTAL].global_position = RegionState.portal_position

func _apply_layout(layout: Dictionary) -> void:
	# The list of the next region can arrive while this map is still up.
	if RegionState.transition_in_progress:
		return
	if layout.is_empty() or layout.region != RegionState.current_id() or is_same(layout,last_layout):
		return
	# Keep a pending walk-to-talk tied to the actor across live editor moves.
	var following := target >= 1000 and approaches.has(target)
	var old_approach: Vector3 = approaches.get(target, Vector3.INF)
	var first_sync := last_layout.is_empty()
	last_layout = layout
	if roster.is_empty():
		roster = JSON.parse_string(FileAccess.get_file_as_string(Cast.ROSTER))
	if first_sync:
		# Offline decorations have no interaction body. Replace them only on first sync.
		for guard in get_tree().get_nodes_in_group("city_guards"):
			guard.queue_free()
	var ambient := {}
	var keep := {Goods.PORTAL:true}
	for row in layout.actors:
		var id := int(row.id)
		var point := Vector3(row.pos[0],row.pos[1],row.pos[2])*.001
		var person: Dictionary = roster.get(row.key,{})
		if person.get("ambient",false) or person.get("ambient_region","") == layout.region:
			ambient[id] = true
			_market_crew().place(id,row.key,point,float(row.yaw)*.001)
			continue
		keep[id] = true
		if id >= 1000 and bodies.has(id) and bodies[id].get_meta("person","") != row.key:
			_remove_actor(id)
		if not bodies.has(id):
			if id >= 1000:
				_register(id,_villager(row.key))
				if bodies[id] in city_contacts:
					var actor: Node = bodies[id].get_node(row.key)
					var idle := actor.find_child("AnimationPlayer",true,false) as AnimationPlayer
					city_loops[id] = idle
					var smoke := actor.find_child("BowlSmoke",true,false) as MultiMeshInstance3D
					if smoke:
						idle.set_meta("smoke",smoke.material_override)
			elif id == Goods.MARKET and RegionState.current_id()=="ruins2":
				_register(id,_dealer())
			else:
				_register(id,Furniture.new().build(game.map,id))
		var body: StaticBody3D = bodies[id]
		body.global_position = point
		if id == Goods.MARKET and layout.region == "ruins2":
			var lift := Camp.floor_offset(point)
			body.get_node("marra").position.y = lift
			var hit := body.get_node("DealerPick") as CollisionShape3D
			hit.position.y = lift + (hit.shape as BoxShape3D).size.y*.5
		body.global_rotation = Vector3(0,deg_to_rad(float(row.yaw)*.001),0)
		approaches[id] = Vector3(row.approach[0],row.approach[1],row.approach[2])*.001
	if camp:
		camp.retain(ambient)
	for id in bodies.keys():
		if not keep.has(id):
			_remove_actor(id)
	if menu.visible and menu.station >= 1000 and bodies.has(menu.station) and not _near(menu.station):
		menu.cancel()
	if following and target >= 1000 and approaches.has(target) and approaches[target] != old_approach:
		if not game.player.defeated and not get_tree().has_group("rpg_modal"):
			interact(target)
	if bodies.has(Goods.HUNTER):
		_refresh_hunter()

func _dealer() -> StaticBody3D:
	var chief := StaticBody3D.new()
	chief.name = "MarraNinekeys"
	chief.collision_layer = 2
	game.map.add_child(chief)
	chief.global_position = Vector3(4,2.45,-21)
	var hit := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = Vector3(1.12,2.56,.8)
	hit.shape = shape
	hit.name = "DealerPick"
	hit.position.y = shape.size.y*.5
	chief.add_child(hit)
	var footprint := PackedVector3Array()
	for corner in [Vector2(-1,-1),Vector2(1,-1),Vector2(1,1),Vector2(-1,1)]:
		footprint.append(chief.to_global(Vector3(corner.x*.5,0,corner.y*.4)))
	chief.set_meta("nav_footprint",footprint)
	var model := Camp.model("marra")
	model.name = "marra"
	chief.add_child(model)
	return chief

func build(controller: Node) -> void:
	game = controller
	layer = 92
	_npc_credits()
	add_child(menu)
	add_child(actions)
	add_child(bench)
	menu.craft_requested.connect(bench.open)
	actions.chosen.connect(interact)
	menu.travel_requested.connect(_travel)
	if RegionState.current_id() == "ruins2":
		_register(Goods.MARKET,_dealer())
		_setup_panels()
		if not game.player.network:
			_market_crew().populate()
		return
	if RegionState.current_id() not in ["town","desert"]:
		return
	for id in NAMES:
		if RegionState.current_id()=="desert" and id not in [Goods.BANKER,Goods.AUCTIONEER] and not (Goods.MILL <= id and id < Goods.ARENA):
			continue
		_register(id,Furniture.new().build(game.map,id))
	if not game.player.network:
		_market_crew().populate(Camp.TOWN_POSTS if RegionState.current_id() == "town" else Camp.BAZAAR_POSTS)
	_setup_panels()

func _setup_panels() -> void:
	auction = preload("res://scripts/auction_panel.gd").new()
	bank = preload("res://scripts/bank_panel.gd").new()
	smith = preload("res://scripts/smith_panel.gd").new()
	add_child(smith)
	menu.smith_requested.connect(smith.open)
	smuggler = preload("res://scripts/smuggler_panel.gd").new()
	add_child(smuggler)
	menu.smuggler_requested.connect(smuggler.open)
	add_child(bank)
	# Keep market controls above the online HUD and below item tooltips.
	var exchange := CanvasLayer.new()
	exchange.layer = 113
	add_child(exchange)
	exchange.add_child(auction)
	menu.auction_requested.connect(auction.open)
	menu.bank_requested.connect(bank.open)

func _npc_credits() -> void:
	var label := Label.new()
	label.text = "Wizard and Witch: Quaternius \u00b7 CC BY 3.0 \u00b7 poly.pizza"
	label.anchor_left = 1.0
	label.anchor_right = 1.0
	label.anchor_top = 1.0
	label.anchor_bottom = 1.0
	label.offset_left = -560.0
	label.offset_right = -14.0
	label.offset_top = -84.0
	label.offset_bottom = -64.0
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	label.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	label.add_theme_font_size_override("font_size", 12)
	label.add_theme_color_override("font_color", Color(0.88, 0.90, 0.92, 0.62))
	label.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.6))
	label.add_theme_constant_override("shadow_offset_x", 1)
	label.add_theme_constant_override("shadow_offset_y", 1)
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	label.focus_mode = Control.FOCUS_NONE
	add_child(label)


func _register(id: int, body: StaticBody3D) -> void:
	bodies[id] = body
	var tag := Label.new()
	tag.mouse_filter = Control.MOUSE_FILTER_IGNORE
	tag.add_theme_stylebox_override("normal",Style.box(Color("291509e8"),Color("c68a49"),5))
	Style.heading(tag)
	tag.hide()
	add_child(tag)
	labels[id] = tag
	var badge := Label.new()
	badge.name = "QuestMark"
	badge.text = "!"
	badge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	badge.add_theme_font_size_override("font_size", 37)
	badge.add_theme_constant_override("outline_size", 8)
	badge.add_theme_color_override("font_outline_color", Color("25152a"))
	badge.hide()
	tag.add_child(badge)

func connect_inventory(client: Node) -> void:
	menu.client = client
	bench.client = client
	client.snapshot_changed.connect(bench._refresh)
	if client.remote or bank:
		if not auction:
			_setup_panels()
		mill = preload("res://scripts/refining_panel.gd").new()
		mill.client = client
		add_child(mill)
		smelter = preload("res://scripts/refining_panel.gd").new()
		smelter.recipe = Goods.FURNACE
		smelter.client = client
		add_child(smelter)
		extractor = preload("res://scripts/refining_panel.gd").new()
		extractor.recipe = Goods.ESSENCE
		extractor.client = client
		add_child(extractor)
		smith.client = client
		smuggler.client = client
		bank.client = client
		auction.client = client
	quest_menu.client = client
	if quest_menu.get_parent() == null:
		add_child(quest_menu)
		quest_menu.service_requested.connect(_open_service)
	if client.remote or bodies.has(Goods.HUNTER):
		client.snapshot_changed.connect(_refresh_hunter)
		_refresh_hunter()
	if RegionState.current_id() != "town":
		var spawn: Vector3 = game.player.global_position
		# Wait for the map to be mounted before adding the gate.
		while not game.links_ready:
			await get_tree().physics_frame
		if client.remote:
			while not RegionState.portal_position.is_finite():
				await get_tree().physics_frame
		var point: Vector3 = RegionState.portal_position if client.remote else RETURN_GATES[RegionState.current_id()]
		var lair := RegionState.current_id() in ["dragon_lair", "dragon_lair_review"]
		var gate := Furniture.new().return_gate(game.map,point,spawn,not lair)
		if lair:
			# The travel anchor stays on walkable ground. The disc itself is
			# several metres above and behind it, so pick its actual geometry.
			var disc := game.map.find_child("SM_PortalSurface",true,false) as MeshInstance3D
			if disc and disc.mesh:
				var hit := CollisionShape3D.new()
				# A solid disc avoids ray misses at the triangle fan's shared tip.
				var shape := CylinderShape3D.new()
				var bounds := disc.get_aabb()
				shape.radius = bounds.get_longest_axis_size() * .5
				shape.height = .24
				hit.shape = shape
				gate.add_child(hit)
				var normals: PackedVector3Array = disc.mesh.surface_get_arrays(0)[Mesh.ARRAY_NORMAL]
				var align := Basis(Quaternion(Vector3.UP, normals[0].normalized()))
				hit.global_transform = disc.global_transform * Transform3D(align, bounds.get_center())
		_register(Goods.PORTAL,gate)
	if road_portals == null:
		road_portals = preload("res://scripts/road_portals.gd").new()
		road_portals.name = "RoadPortals"
		game.map.add_child(road_portals)
		road_portals.setup(game, client)
	if client.local:
		for id in bodies:
			client.local.stations[id] = bodies[id].global_position
		# The offline development client can preview the shipped posts. Live
		# sessions always get the authoritative layout (including editor edits).
		var region := RegionState.current_id()
		if region in ["town","desert"]:
			roster = JSON.parse_string(FileAccess.get_file_as_string(Cast.ROSTER))
			var defaults: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/city_contacts.json"))
			var residents: Array = defaults[region]
			var posts := "res://server/npc_posts.json"
			if region == "town" and FileAccess.file_exists(posts):
				residents.append_array(JSON.parse_string(FileAccess.get_file_as_string(posts)).town)
			for row in residents:
				if row.key == "crown_watch": # Already deployed by CityWatch.
					continue
				var resident := _villager(row.key)
				resident.global_position = Vector3(row.x,row.height,row.z)
				resident.rotation_degrees.y = row.yaw
				_register(int(row.id),resident)
				client.local.stations[int(row.id)] = resident.global_position
				client.local.smugglers[int(row.id)] = row.key

# Fixed world-space anchors shared by offline play and the navigation exporter.
# The First City gate is part of the town furniture.
const RETURN_GATES := {
	"wetlands": Vector3(3.797,1.667,.006),
	"pines": Vector3(0,0,-3.8),
	"sobioor": Vector3(30,0,27),
	"island": Vector3(0,0,-3.8),
	"graveyard": Vector3(3.8,.145,0),
	"desert": Vector3(5.25,.025,2.75),
	"ruins2": Vector3(3.8,2.45,0),
	# Near enough for her safe ring to cover the arrival spot at 0, 0.
	"cave2": Vector3(0,0,-2.6),
	"dragon_lair": Vector3(3.25,0,41.75),
	"dragon_lair_review": Vector3(3.25,0,41.75),
}

func _travel(destination: String) -> void:
	if menu.station != Goods.PORTAL or not _near(Goods.PORTAL) or game.player.defeated:
		menu.client.feedback.emit("Stand beside the portal to travel." if RegionState.current_id() in ["dragon_lair", "dragon_lair_review"] else "Stand beside the teleporter to travel.")
		return
	var current := RegionState.current_id()
	if (current == "town") == (destination == "town") or RegionState.index_of(destination) < 0:
		menu.client.feedback.emit("That route is unavailable.")
		return
	_route_to(destination)

# Road portals are single-link, click-to-travel portals.  Their origin is
# validated by the authoritative server; this client leaf only asks for the
# adjacent destination and lets the server reject a wrong origin.
func road_travel(destination: String, arrival: Vector3 = Vector3.INF) -> void:
	if game.player.defeated:
		return
	if RegionState.index_of(destination) < 0:
		menu.client.feedback.emit("That route is unavailable.")
		return
	_route_to(destination, arrival)

func _route_to(destination: String, arrival: Vector3 = Vector3.INF) -> void:
	var current := RegionState.current_id()
	if menu.client.remote:
		var target: Dictionary = RegionState.regions[RegionState.index_of(destination)]
		if target.get("online", true) == false:
			menu.client.feedback.emit("That route is not open on this server.")
			return
		if game._region_switch_ready():
			menu.client.remote.travel(current,destination)
		return
	var info: Dictionary = RegionState.regions[RegionState.index_of(destination)]
	if not game._region_switch_ready() or not ResourceLoader.exists(info.scene,"PackedScene"):
		menu.client.feedback.emit("The route is not ready yet.")
		return
	# Offline previews have no server zone update; carry the paired road end's
	# approach across the scene reload.
	RegionState.pending_arrival = arrival
	if RegionState.select_by_id(destination) and not RegionState.reload_game_scene():
		RegionState.select_by_id(current)
		RegionState.pending_arrival = Vector3.INF
		menu.client.feedback.emit("Travel failed. Try again.")

func _refresh_hunter() -> void:
	if menu.client.remote:
		return
	var snap: Dictionary = menu.client.snapshot
	match snap.quests.get(Quests.HUNT,Quests.State.NOT_STARTED):
		Quests.State.NOT_STARTED: hunter_title = "!   Hunter"
		Quests.State.IN_PROGRESS:
			hunter_title = "?   Hunter" if Quests.ready_to_finish(snap,Quests.HUNT) else "Hunter"
		Quests.State.COMPLETED: hunter_title = "Hunter"

# Opening a service is a gameplay action. A visual step cannot put us in range.
func _service_position() -> Vector3:
	var net: Node = game.player.network
	if net and net.motion.confirmed.is_finite():
		return net.motion.confirmed
	return game.player.global_position

func _nearest() -> int:
	var best := 0
	var distance := Goods.REACH
	var origin := _service_position()
	for id in bodies:
		var gap: float = origin.distance_to(bodies[id].global_position)
		if gap <= distance:
			distance = gap
			best = id
	return best

func _near(id: int) -> bool:
	return _service_position().distance_to(bodies[id].global_position) <= Goods.REACH

func _caption(id: int) -> String:
	if id in [Goods.BANKER,Goods.AUCTIONEER] and RegionState.current_id() in Furniture.OFFICERS:
		if roster.is_empty():
			roster = JSON.parse_string(FileAccess.get_file_as_string(Cast.ROSTER))
		var key: String = Furniture.OFFICERS[RegionState.current_id()][id]
		return roster[key].name+" · "+("Banker" if id == Goods.BANKER else "Auction House")
	if id == Goods.MARKET and RegionState.current_id()=="ruins2":
		return "Marra Ninekeys · Black Market"
	if id == Goods.PORTAL and RegionState.current_id() in ["dragon_lair", "dragon_lair_review"]:
		return "Obsidian Portal"
	if id >= 1000:
		return roster[bodies[id].get_meta("person")].name
	return NAMES[id]

func _hud_regions() -> Array[Rect2]:
	var regions: Array[Rect2] = []
	if game.combat and game.combat.hud and game.combat.hud.is_visible_in_tree():
		var hud = game.combat.hud
		regions.append_array(hud.occupied)
		regions.append(hud.get_node("Minimap").get_global_rect())
	if game.equipment_panel and game.equipment_panel.dock.visible:
		regions.append(game.equipment_panel.dock.get_global_rect())
	var net = game.player.network
	if net and net.chat and net.chat.visible:
		if net.chat.panel.visible: regions.append(net.chat.panel.get_global_rect())
		regions.append(net.chat.collapse.get_global_rect())
	return regions

# Start late joiners at the same point in the activity. Let the animation
# run normally between corrections so a network stall never freezes a pose.
func _sync_city_loops(tick: float) -> void:
	if tick < 0:
		return
	var seconds := tick * .01
	for idle in city_loops.values():
		if idle.current_animation != "Idle" or not idle.is_playing():
			continue
		var duration: float = idle.current_animation_length
		var phase := fposmod(seconds,duration)
		var drift := absf(phase-idle.current_animation_position)
		if minf(drift,duration-drift) > .15:
			idle.seek(phase,true)
		if idle.has_meta("smoke"):
			idle.get_meta("smoke").set_shader_parameter("plume_time",fposmod(seconds,100.0))

func _process(_delta: float) -> void:
	if RegionState.transition_in_progress:
		return
	if not menu.client:
		return
	if menu.client.remote and game.player.network:
		_apply_layout(game.player.network.npc_layout)
		_apply_gate(game.player.network.teleports)
		if not city_loops.is_empty():
			_sync_city_loops(game.player.network.clock)
		chatter -= _delta
		if chatter <= 0 and not bodies.is_empty():
			chatter = 2.3
			var who: int = bodies.keys()[speaker % bodies.size()]
			speaker += 1
			if who >= 1000 and game.camera.global_position.distance_to(bodies[who].global_position)<42:
				Cast.gesture(bodies[who].get_child(0),"Talk")
	var blocked: bool = game.free_cam or get_tree().has_group("rpg_modal") or (game.equipment_panel and game.equipment_panel.panel.visible)
	var nearest := _nearest()
	var reserved := _hud_regions()
	var in_fight := false
	var picked: Node = null
	var combat_target: Node = null
	if game.combat:
		picked = game.combat.selection()
		combat_target = game.combat.target
		if game.combat.hud:
			in_fight = game.combat.hud.in_combat()
	for id in bodies:
		var tag: Label = labels[id]
		var p: Vector3 = bodies[id].global_position + Vector3.UP*(float(roster[bodies[id].get_meta("person")].height)+.24 if id >= 1000 else 2.48 if id == Goods.ARENA else 3.75 if id >= Goods.SMELTER else 3.2 if id > Goods.MILL else 1.7 if id == Goods.BENCH else 2.25)
		if id == Goods.MARKET and RegionState.current_id()=="ruins2":
			p.y = bodies[id].get_node("marra").global_position.y + 2.85
		var targeted: bool = nearest == id or picked == bodies[id] or combat_target == bodies[id]
		var plate_category: int = Nameplates.Category.TARGET if targeted else Nameplates.Category.NPC
		var show: bool = Nameplates.show_name(plate_category,targeted,in_fight)
		tag.visible = show and not blocked and game.player.global_position.distance_to(p) < 14 and not game.camera.is_position_behind(p)
		if tag.visible:
			var caption: String = hunter_title if id == Goods.HUNTER and not menu.client.remote else _caption(id)
			if id == Goods.PORTAL and RegionState.current_id() != "town":
				caption = "Obsidian Portal" if RegionState.current_id() in ["dragon_lair", "dragon_lair_review"] else "Fairy Brenda"
			if menu.client.remote:
				var badge: Label = tag.get_node("QuestMark")
				var tint := _quest_mark(id)
				badge.visible = tint.a > 0
				if badge.visible:
					badge.modulate = tint
			tag.text = ((Controls.tag(KEY_E)+"  ") if nearest == id else "") + caption
			tag.reset_size()
			var mark: Label = tag.get_node("QuestMark")
			if mark.visible:
				mark.position = Vector2((tag.size.x-mark.size.x)*.5,-mark.size.y+3*sin(Time.get_ticks_msec()*.003))
			tag.position = (game.camera.unproject_position(p)-Vector2(tag.size.x*.5,tag.size.y+17)).round()
			var bounds := tag.get_global_rect()
			if mark.visible: bounds = bounds.merge(mark.get_global_rect())
			for area in reserved:
				if area.grow(3).intersects(bounds):
					tag.hide()
					break
	if blocked or game.player.defeated:
		target = 0
	elif target:
		if _near(target):
			_open(target)
		elif not game.player.is_path_active():
			target = 0

func pick(screen: Vector2) -> int:
	for id in labels:
		if labels[id].visible and labels[id].get_global_rect().has_point(screen):
			return id
	var origin: Vector3 = game.camera.project_ray_origin(screen)
	var ray := PhysicsRayQueryParameters3D.create(origin,origin+game.camera.project_ray_normal(screen)*100,11)
	var hit: Dictionary = game.pick_world(ray)
	if hit.has("collider"):
		for id in bodies:
			if hit.collider == bodies[id]:
				return id
	return 0

func handle(event: InputEvent) -> bool:
	if road_portals != null and road_portals.handle(event):
		return true
	if not menu.client or game.player.defeated or (game.equipment_panel and game.equipment_panel.panel.visible):
		return false
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == Controls.key(KEY_X) and target:
			target = 0
			game.player.cancel_path()
			game._clear_route()
			return true
		if event.keycode in [Controls.key(KEY_E),Controls.key(KEY_N)]:
			var nearest := _nearest()
			if nearest:
				_open(nearest)
				return true
	if event is InputEventMouseButton and event.pressed and event.button_index in [MOUSE_BUTTON_LEFT,MOUSE_BUTTON_RIGHT]:
		if event.button_index==MOUSE_BUTTON_RIGHT:
			var id := pick(event.position)
			if id:
				context(id,event.position)
				return true
			return false
		target = pick(event.position)
		if target:
			# The lair arch is a doorway, with no NPC to inspect first.
			if target == Goods.PORTAL and RegionState.current_id() in ["dragon_lair", "dragon_lair_review"]:
				interact(target)
				return true
			if game.combat:
				# A walking player can select and approach in one left click.
				# Capture movement before inspection sends a target request.
				var redirect: bool = event.button_index == MOUSE_BUTTON_LEFT and game.player.walking_route()
				if game.combat.inspect_node(bodies[target],_caption(target)):
					if not redirect or game.combat.selection() != bodies[target]:
						target = 0
						return true
				else:
					game.combat.cancel()
			interact(target)
			return true
	return false

func context(id: int, point: Vector2) -> void:
	var title := _caption(id)
	bodies[id].set_meta("inspect_name",title)
	actions.present(title,"",[{"id":id,"text":"Talk" if id >= 1000 else "Interact"}],225,point)

func interact(id: int) -> void:
	if not bodies.has(id): return
	target = id
	if _near(target):
		_open(target)
	elif menu.client.remote and (approaches.has(target) or target == Goods.PORTAL):
		var approach: Vector3 = approaches.get(target,RegionState.portal_approach)
		if game.player.move_to(approach):
			game.preview_interaction(approach)
		else:
			target = 0
			menu.client.feedback.emit("Walk closer to interact.")
	else:
		var body: StaticBody3D = bodies[target]
		var goal: Vector3 = body.global_position
		# Walk directly toward spectral gates. Their decorative facing may point off a deck.
		if target != Goods.PORTAL or RegionState.current_id() == "town":
			goal += body.global_basis.z*(1.30 if target >= Goods.EXTRACTOR and RegionState.current_id() == "town" else 1.72)
		goal = game.nav.closest(goal)
		var path: PackedVector3Array = game.nav.path(game.player.global_position,goal)
		if path.size() < 2 or path[-1].distance_to(goal) > .8:
			target = 0
			menu.client.feedback.emit("Walk closer to interact.")
		else:
			game.player.move_along(path)
			game._show_route(path,goal)


func _quest_mark(id: int) -> Color:
	var tint := Color.TRANSPARENT
	for entry in menu.client.quest_entries(id):
		match entry.stage:
			"turnin": return Color("ffcd37")
			"offer": tint = Color("67ef79")
			"progress", "objective":
				if tint.a == 0:
					tint = Color("54b8ff")
	return tint

func _has_service(id: int) -> bool:
	if id >= 1000:
		return Goods.SMUGGLING.npcs.has(bodies[id].get_meta("person"))
	return id not in [Goods.HUNTER, Goods.GUIDE]

func _open(id: int) -> void:
	if game.player.network and game.combat and game.combat.hud.engagement==2:
		target = 0
		game.combat.hud.notify("Finish combat before using services.")
		return
	if menu.client.remote and not menu.client.quest_entries(id).is_empty():
		_open_quest(id)
	else:
		_open_service(id)

func _open_quest(id: int) -> void:
	GameAudio.cue("ui/menu_open")
	target = 0
	if game.combat:
		game.combat.cancel()
	game.player.cancel_path()
	game._clear_route()
	if id >= 1000:
		var key: String = bodies[id].get_meta("person")
		Cast.gesture(bodies[id].get_node(key),"Talk")
	if id == Goods.MARKET and RegionState.current_id() == "ruins2":
		preload("res://scripts/townsfolk.gd").gesture(bodies[id].get_node("marra"),"Talk")
	menu.client.open_quest_npc(id)
	quest_menu.start(id,_caption(id),_has_service(id))

func _open_service(id: int) -> void:
	GameAudio.cue("ui/menu_open")
	target = 0
	if game.combat:
		game.combat.cancel()
	game.player.cancel_path()
	game._clear_route()
	# Dialogs are presentation. The server validates service ID and range for every transaction.
	if id >= 1000:
		var key: String = bodies[id].get_meta("person")
		Cast.gesture(bodies[id].get_node(key),"Talk")
		menu.station = id
		if Goods.SMUGGLING.npcs.has(key):
			menu.smuggler(id,key,roster[key].name)
			return
		menu.present(roster[key].name,roster[key].line,[{"id":"leave","text":"Farewell."}])
	elif id in [Goods.BANKER,Goods.AUCTIONEER]:
		Cast.gesture(bodies[id].get_node("Officer"),"Talk")
		if id == Goods.BANKER:
			bank.open()
		else:
			auction.open("browse")
	elif id == Goods.ARENA:
		if game.player.network:
			game.player.network.arena.open()
		else:
			menu.client.feedback.emit("Arena matches require an online character.")
	elif id >= Goods.EXTRACTOR:
		extractor.open(id)
	elif id >= Goods.SMELTER:
		smelter.open(id)
	elif id >= Goods.MILL:
		mill.open(id)
	else:
		if id == Goods.MARKET and RegionState.current_id()=="ruins2":
			preload("res://scripts/townsfolk.gd").gesture(bodies[id].get_node("marra"),"Talk")
		menu.start(id)
