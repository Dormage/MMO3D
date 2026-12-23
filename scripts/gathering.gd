extends Node3D
## Online resource positions come from the server. Offline uses the bundled sites.
const Art := preload("res://scripts/gather_art.gd")
const TOOLS := {"ore":"pickaxe","wood":"woodcutting_axe"}
var config: Dictionary
var sites: Dictionary
var models := {}
var active := {}
var battle: Node
var player: CharacterBody3D
var online := false
var focus := 0
var serial := 0
var respawns := []
var local_tick := 0.0
var last_frame := -1

func _ready() -> void:
	battle = get_parent()
	player = battle.player
	online = RegionState.inventory.remote != null
	config = JSON.parse_string(FileAccess.get_file_as_string("res://data/gathering.json"))
	var biome := RegionState.current_id()
	sites = config.regions.get(biome,{})
	if online or has_meta("world_preview"):
		return
	if sites.is_empty():
		set_physics_process(false)
		return
	for kind in sites:
		models[kind] = Art.new().model(kind=="ore",biome)
		for i in int(config.active_per_kind):
			_spawn_local(kind,-1)

func _spawn_local(kind: String, previous: int) -> void:
	var free := range(sites[kind].size())
	free.erase(previous)
	for node in active.values():
		if node.kind==kind:
			free.erase(node.site)
	serial += 1
	_spawn(serial,kind,free.pick_random(),config.health)

func _spawn(id: int, kind: String, site: int, hp: int, coords: Array = []) -> void:
	if coords.is_empty():
		coords = sites[kind][site]
	if not models.has(kind):
		models[kind] = Art.new().model(kind=="ore",RegionState.current_id())
	var model := MeshInstance3D.new()
	model.name = "IronVein" if kind=="ore" else "Heartwood"
	model.mesh = models[kind]
	model.rotation.y = site*2.39
	model.visibility_range_end = 48
	add_child(model)
	model.global_position = Vector3(coords[0],coords[1],coords[2])*.001
	var ring := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2.ONE*(2.45 if kind=="ore" else 2.12)
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/gather_ring.gdshader")
	mat.set_shader_parameter("tint",Color("ff9939") if kind=="ore" else Color("4dffc3"))
	mat.set_shader_parameter("health",float(hp)/config.health)
	plane.material = mat
	ring.mesh = plane
	ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ring.visibility_range_end = 35
	add_child(ring)
	ring.global_position = model.global_position+Vector3.UP*.105
	active[id] = {"id":id,"kind":kind,"site":site,"model":model,"ring":ring,"hp":hp,
		"start":0,"contact":0,"next":0,"worker":0,"dir":Vector3.FORWARD}

func _swing(node: Dictionary, actor: CharacterBody3D, duration: float, elapsed: float) -> void:
	var point: Vector3 = node.model.global_position
	node.dir = (point-actor.global_position).slide(Vector3.UP).normalized()
	actor.face_point(point)
	actor.play_gather(node.kind,duration,elapsed)

func _hit(node: Dictionary, hp: int) -> void:
	var model: MeshInstance3D = node.model
	var ore: bool = node.kind=="ore"
	var point: Vector3 = model.global_position + Vector3.UP*.83-node.dir*(.51 if ore else .22)
	Art.burst(self,point,ore,hp==0)
	node.hp = hp
	node.model.set_meta("inspect_hp",hp)
	var anim := model.create_tween()
	if hp==0:
		active.erase(node.id)
		node.ring.queue_free()
		if not ore:
			var axis: Vector3 = Vector3.UP.cross(node.dir)
			if axis.is_zero_approx():
				axis = Vector3.RIGHT
			var start := model.quaternion
			var finish := Quaternion(axis,1.49)*start
			anim.tween_property(model,"quaternion",finish,.78).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
			anim.tween_callback(Art.burst.bind(self,model.global_position+node.dir*2.3+Vector3.UP*.32,false,true))
			anim.tween_interval(.18)
		anim.tween_property(model,"scale",Vector3.ONE*.001,.22)
		anim.tween_callback(model.queue_free)
	else:
		node.ring.mesh.material.set_shader_parameter("health",float(hp)/config.health)
		if not ore:
			anim.tween_property(model,"rotation:z",.079,.062)
			anim.tween_property(model,"rotation:z",-.044,.095)
			anim.tween_property(model,"rotation:z",0.0,.14)
		else:
			anim.tween_property(model,"scale",Vector3(1.05,.89,1.05),.06)
			anim.tween_property(model,"scale",Vector3.ONE,.14)

func caption() -> String:
	var id := focus
	if online and player.network and player.network.self_id:
		for n in active.values():
			if n.worker == player.network.self_id:
				id = n.id
				break
	if not active.has(id):
		return ""
	var target: Dictionary = active[id]
	return "%s   %d / %d   ·   Esc to stop" % ["Iron ore" if target.kind=="ore" else "Heartwood",target.hp,config.health]

func pick(screen: Vector2) -> int:
	if active.is_empty():
		return 0
	var ray: Vector3 = battle.camera.project_ray_origin(screen)
	var direction: Vector3 = battle.camera.project_ray_normal(screen)
	var closest := 60.0
	var id := 0
	for node in active.values():
		var p: Vector3 = node.model.global_position
		var ore: bool = node.kind=="ore"
		var box := AABB(p-Vector3(.73,0,.73),Vector3(1.46,1.4 if ore else 3.55,1.46))
		var hit: Variant = box.intersects_ray(ray,direction)
		if hit!=null and ray.distance_to(hit)<closest:
			closest = ray.distance_to(hit)
			id = node.id
	if id==0:
		return 0
	var query := PhysicsRayQueryParameters3D.create(ray,ray+direction*closest,3)
	query.exclude = [player.get_rid()]
	if not battle.get_parent().pick_world(query).is_empty():
		return 0
	return id

func click(screen: Vector2, left_click := true) -> bool:
	var id := pick(screen)
	if not id:
		return false
	var n: Dictionary = active[id]
	n.model.set_meta("inspect_hp",n.hp)
	n.model.set_meta("inspect_max",config.health)
	# Inspection sends a network request, which can itself make is_path_active true.
	var redirect: bool = left_click and player.walking_route()
	if battle.inspect_node(n.model,"Iron Ore" if n.kind == "ore" else "Heartwood"):
		if not redirect or battle.selection() != n.model:
			return true
	if not _tool(n):
		battle.hud.notify("Equip a pickaxe" if n.kind=="ore" else "Equip a woodcutting axe")
		return true
	if online:
		player.network.gather(id,n.model.global_position)
		battle.get_parent().preview_interaction(n.model.global_position)
	elif focus!=id:
		battle.cancel()
		stop_local()
		focus = id
		if player.move_to(n.model.global_position):
			battle.get_parent().preview_interaction(n.model.global_position)
	return true

func _tool(n: Dictionary) -> bool:
	return player.equipment.get("main_hand",[""])[0]==TOOLS[n.kind]

func stop_local() -> void:
	if focus and active.has(focus):
		if player.is_path_active():
			player.cancel_path()
		active[focus].contact=0
		if player.melee_motion.action in ["mine","chop"]:
			player.stop_skill()
	focus=0

func _physics_process(delta: float) -> void:
	if online:
		var frame: Dictionary = battle.last_frame
		if not frame.is_empty() and frame.tick!=last_frame:
			last_frame=frame.tick
			if frame.get("resourcesPresent", true):
				_sync(frame.get("resources",[]))
		return
	local_tick+=delta*100
	for entry in respawns.duplicate():
		if entry.due<=local_tick:
			respawns.erase(entry)
			_spawn_local(entry.kind,entry.site)
	if not focus:
		return
	var n: Dictionary = active[focus]
	if not _tool(n) or battle.target or player.defeated or not battle.skills.casting.is_empty() or Controls.held(KEY_W) or Controls.held(KEY_A) or Controls.held(KEY_S) or Controls.held(KEY_D):
		stop_local()
		return
	var point: Vector3 = n.model.global_position
	if player.global_position.distance_to(point)>1.85 or not battle._clear_sight(player.global_position,point):
		if not player.is_path_active():
			stop_local()
		return
	if player.is_path_active():
		player.cancel_path()
	var pair: Array = player.equipment.main_hand
	var stats: Dictionary = battle.catalog[pair[0]].tiers[str(pair[1])].stats
	if local_tick>=n.next and not n.contact:
		n.next = local_tick+stats.gather_speed_ms*.1
		n.contact = local_tick+stats.gather_speed_ms*.06
		_swing(n,player,stats.gather_speed_ms*.001,0)
	if n.contact and local_tick>=n.contact:
		n.contact=0
		_hit(n,n.hp-1)
		if n.hp==0:
			focus=0
			respawns.append({"kind":n.kind,"site":n.site,"due":local_tick+config.respawn_seconds*100})
			RegionState.inventory.gather_drop(n.kind,randi_range(1,2+int(stats.gather_power)),point)
			battle.hud.notify("Gathered   ·   L to collect loot")

func _sync(rows: Array) -> void:
	var live := {}
	for row in rows:
		live[row.id]=true
		if not active.has(row.id):
			_spawn(row.id,row.kind,row.site,row.hp,row.get("coords",[]))
		var n: Dictionary = active[row.id]
		if row.hp<n.hp:
			_hit(n,row.hp)
		if row.contact>0 and n.start!=row.start:
			var actor: CharacterBody3D = battle._hero(player.network,row.worker)
			if actor:
				n.start=row.start
				n.worker=row.worker
				_swing(n,actor,(row.contact-row.start)/60.0,maxf(0,(player.network.clock-row.start)*.01))
		if row.worker==0 and n.worker:
			var old: CharacterBody3D = battle._hero(player.network,n.worker)
			if old and old.melee_motion.action in ["mine","chop"]:
				old.stop_skill()
			n.worker=0
	for id in active.keys():
		if not live.has(id):
			_hit(active[id],0)
