extends Node3D
## Online resource positions come from the server. Offline uses the bundled sites.
const Art := preload("res://scripts/gather_art.gd")
const Motion := preload("res://scripts/gather_motion.gd")
const Sparks := preload("res://scripts/hit_fx.gd")
const NOTCH := .95 # where the axe lands, below the forester's bands
const STUMP_SECONDS := 12.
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
var sparks := Sparks.new()
var falling := []
var stumps := {}
var settled := false # the first resources are simply there, later ones grow in

func _ready() -> void:
	battle = get_parent()
	player = battle.player
	add_child(sparks)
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
	settled = true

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
	model.material_override = models[kind].surface_get_material(0).duplicate()
	model.material_override.set_shader_parameter("fade",0.)
	add_child(model)
	model.global_position = Vector3(coords[0],coords[1],coords[2])*.001
	var old: MeshInstance3D = stumps.get(Vector3i((model.global_position*10.).round()))
	if old:
		_clear_stump(old)
	if settled:
		model.scale = Vector3.ONE*.15
		var grow := model.create_tween()
		grow.tween_property(model,"scale",Vector3.ONE,.5).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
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
		"start":0,"contact":0,"next":0,"worker":0,"dir":Vector3.FORWARD,
		"home":model.global_position,"actor":null,"strike":-1.,"struck":false,"age":-1.}

func _swing(node: Dictionary, actor: CharacterBody3D, duration: float, elapsed: float) -> void:
	var point: Vector3 = node.model.global_position
	var flat := (point-actor.global_position).slide(Vector3.UP)
	node.dir = flat.normalized() if flat.length() > .05 else actor._pivot.global_basis.z
	node.actor = actor
	node.strike = maxf(0.,duration*Motion.CONTACT-elapsed)
	node.struck = false
	actor.face_point(point)
	# The strokes are drawn for a resource at arm's length on level ground.
	var offset := Vector2(clampf(flat.length()-Motion.REACH,-.5,.08),clampf(point.y-actor.global_position.y,-.35,.35))
	actor.play_gather(node.kind,duration,elapsed,int(node.id)*31+int(node.start),offset)

## The tool lands. Runs on the swing's own clock, which is the server's, so it
## meets the picture exactly. The health change follows in `_hit`.
func _impact(node: Dictionary) -> void:
	node.strike = -1.
	node.struck = true
	var ore: bool = node.kind == "ore"
	var dir: Vector3 = node.dir
	var actor: Node3D = node.actor if is_instance_valid(node.actor) else null
	var point: Vector3 = node.model.global_position+Vector3.UP*.95-dir*(.55 if ore else .2)
	if actor and actor.gather_rig.weight > .5:
		var edge: Vector3 = actor.gather_rig.bite()
		if edge.distance_to(point) < .8:
			point = edge
	node.point = point
	node.age = 0.
	if actor: GameAudio.gather(actor,"pickaxe_ore" if ore else "axe_wood")
	if ore:
		# The tooth bites in. Sparks leave from where it entered.
		point += Vector3.UP*.16-dir*.10
		sparks.piece(sparks.Kind.STAR,point,-dir,.13,.34,Color("ffb65c"),Vector2(.35,0))
		if Controls.options.particles:
			for i in 20:
				var ray := (-dir).rotated(Vector3.UP,randfn(0.,.75))
				ray = (ray+Vector3.UP*randf_range(.15,1.25)).normalized()
				sparks.piece(sparks.Kind.SPARK,point,ray*randf_range(3.,9.5),randf_range(.18,.46),randf_range(.018,.034),
					Color("ff9a36").lerp(Color("ffe6a0"),randf()),Vector2(.03,0))
		Art.chips(self,point,-dir,"rock",7,Color("7d7a94"))
	else:
		# Chips leave the notch on the side the axe came from.
		var side := dir.cross(Vector3.UP)
		Art.chips(self,point,-dir*.7-side*.5,"wood",14,Color("e2ac6a"))
		Art.chips(self,node.model.global_position+Vector3.UP*2.3,dir,"leaf",5,_leaf())

func _land(node: Dictionary) -> void:
	if not node.struck and active.get(node.id) == node:
		_impact(node)

func _leaf() -> Color:
	return Color(Art.LEAVES.get(RegionState.current_id(),"e58b32"))

func _hit(node: Dictionary, hp: int) -> void:
	if not node.struck and is_instance_valid(node.get("actor")):
		_impact(node)
	node.strike = -1.
	node.hp = hp
	node.model.set_meta("inspect_hp",hp)
	if hp > 0:
		node.ring.mesh.material.set_shader_parameter("health",float(hp)/config.health)
		return
	active.erase(node.id)
	node.ring.queue_free()
	if node.kind == "ore":
		if is_instance_valid(node.get("actor")): GameAudio.gather(node.actor,"ore_break")
		_crumble(node)
	else:
		_fell(node)

func _crumble(node: Dictionary) -> void:
	var model: MeshInstance3D = node.model
	var middle: Vector3 = model.global_position+Vector3.UP*.55
	Art.chips(self,middle,-node.dir*.3,"rock",22,Color("6f6c88"),1.25)
	Art.chips(self,middle,Vector3.UP,"rock",8,Color("ff9d45"),1.15)
	Art.chips(self,middle-Vector3.UP*.3,Vector3.UP,"dust",9,Color("9c93a6"),1.1)
	var paint: ShaderMaterial = model.material_override
	var anim := model.create_tween().set_parallel()
	anim.tween_property(model,"scale",Vector3(1.12,.3,1.12),.34).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	anim.tween_property(paint,"shader_parameter/fade",1.,.3).set_delay(.14)
	anim.chain().tween_callback(model.queue_free)

## The trunk breaks at the notch and tips away from the woodcutter. The stump
## stays until something grows there again, or for a while.
func _fell(node: Dictionary) -> void:
	var stump: MeshInstance3D = node.model
	var dir: Vector3 = node.dir
	var hinge := Node3D.new()
	add_child(hinge)
	hinge.global_position = stump.global_position+Vector3.UP*NOTCH+dir*.16
	# The tree owns both sounds, so walking away never carries them with the axe.
	GameAudio.gather(hinge,"tree_crack")
	var trunk: MeshInstance3D = stump.duplicate()
	trunk.material_override = stump.material_override.duplicate()
	hinge.add_child(trunk)
	trunk.global_transform = stump.global_transform
	trunk.material_override.set_shader_parameter("low",NOTCH)
	stump.material_override.set_shader_parameter("high",NOTCH)
	stump.material_override.set_shader_parameter("sway",Vector2.ZERO)
	stump.material_override.set_shader_parameter("rustle",0.)
	stump.visibility_range_end = 48
	# Uneven ground: rest where the crown will actually meet it.
	var land := stump.global_position+dir*2.6
	var ray := PhysicsRayQueryParameters3D.create(land+Vector3.UP*2.,land-Vector3.UP*3.,1)
	var floor_hit := get_world_3d().direct_space_state.intersect_ray(ray) if is_inside_tree() else {}
	var rise: float = floor_hit.position.y-stump.global_position.y if floor_hit else 0.
	falling.append({"hinge":hinge,"trunk":trunk,"axis":Vector3.UP.cross(dir).normalized(),"dir":dir,
		"angle":0.,"speed":.22,"rest":clampf(1.56-atan(rise/2.6),1.1,1.9),"landed":-1.,"bend":Vector2.ZERO})
	stumps[Vector3i((stump.global_position*10.).round())] = stump
	var anim := stump.create_tween()
	anim.tween_interval(STUMP_SECONDS)
	anim.tween_callback(func(): _clear_stump(stump))

func _clear_stump(stump: MeshInstance3D) -> void:
	if not is_instance_valid(stump):
		return
	stumps.erase(Vector3i((stump.global_position*10.).round()))
	var anim := stump.create_tween()
	anim.tween_property(stump.material_override,"shader_parameter/fade",1.,.5)
	anim.tween_callback(stump.queue_free)

func _process(delta: float) -> void:
	for node in active.values():
		if node.strike >= 0.:
			node.strike -= delta
			if node.strike < 0. and is_instance_valid(node.actor) and node.actor.gather_rig.working():
				# Wait for this frame's pose, so the sparks leave the tool itself.
				node.actor._sk.skeleton_updated.connect(_land.bind(node),CONNECT_ONE_SHOT)
		if node.age >= 0.:
			_shake(node,delta)
	for fall in falling.duplicate():
		_topple(fall,delta)

## A struck trunk is knocked away, springs back and rings down.
func _shake(node: Dictionary, delta: float) -> void:
	node.age += delta
	var t: float = node.age
	var paint: ShaderMaterial = node.model.material_override
	if t > 1.5:
		node.age = -1.
		t = 9.
	if node.kind == "ore":
		var jolt: float = exp(-t*26.)*sin(t*95.)
		node.model.global_position = node.home+node.dir*.028*jolt+Vector3.UP*.012*absf(jolt)
		paint.set_shader_parameter("heat",.55*exp(-t*7.))
		return
	var local: Basis = node.model.global_basis.inverse()
	var push: Vector3 = local*node.dir
	var across: Vector3 = local*node.dir.cross(Vector3.UP)
	var weak: float = 1.+.6*(1.-float(node.hp)/config.health)
	var swing: float = exp(-t*3.6)*sin(t*19.)*.042*weak
	var twist: float = exp(-t*4.4)*sin(t*25.+.6)*.012*weak
	paint.set_shader_parameter("sway",Vector2(push.x,push.z)*swing+Vector2(across.x,across.z)*twist)
	paint.set_shader_parameter("rustle",.044*exp(-t*4.)*smoothstep(0.,.05,t)*weak)

func _topple(fall: Dictionary, delta: float) -> void:
	var paint: ShaderMaterial = fall.trunk.material_override
	delta = minf(delta,.05)
	if fall.landed < 0.:
		# A creak, then it goes: gravity on a leaning pole.
		fall.speed += (.5+5.6*sin(fall.angle))*delta
		fall.angle += fall.speed*delta
		# The crown trails behind the trunk while it gathers speed.
		var local: Vector3 = fall.trunk.global_basis.inverse()*(fall.axis.cross(Vector3.UP.rotated(fall.axis,fall.angle)))
		paint.set_shader_parameter("sway",-Vector2(local.x,local.z)*fall.speed*.011)
		paint.set_shader_parameter("rustle",.012*fall.speed)
		if fall.angle >= fall.rest:
			fall.angle = fall.rest
			fall.landed = 0.
			var crown: Vector3 = fall.hinge.global_position+Vector3.UP.rotated(fall.axis,fall.angle)*2.
			crown.y -= .5
			var impact := Marker3D.new()
			impact.name = "CrownImpact"
			fall.hinge.add_child(impact)
			impact.top_level = true
			impact.global_position = crown
			GameAudio.gather(impact,"tree_crash")
			Art.chips(self,crown+Vector3.UP*.8,Vector3.UP,"leaf",34,_leaf().lightened(.12),1.8)
			Art.chips(self,Vector3(crown.x,fall.hinge.global_position.y-NOTCH+.25,crown.z),Vector3.UP,"dust",18,Color("cdbd9c"),2.4)
	else:
		fall.landed += delta
		var t: float = fall.landed
		# One heavy bounce, and the butt slips off the stump.
		var bounce := absf(sin(minf(t*9.,PI)))*.075*exp(-t*2.)
		fall.hinge.quaternion = Quaternion(fall.axis,fall.rest-bounce+.10*smoothstep(.1,.5,t))
		fall.trunk.material_override.set_shader_parameter("sway",Vector2.ZERO)
		paint.set_shader_parameter("rustle",.045*exp(-t*6.))
		var drop := smoothstep(.12,.42,t)
		fall.hinge.global_position += Vector3.DOWN*.34*(drop-fall.get("dropped",0.))
		fall.dropped = drop
		paint.set_shader_parameter("fade",smoothstep(1.15,1.9,t))
		if t > 1.95:
			falling.erase(fall)
			fall.hinge.queue_free()
		return
	fall.hinge.quaternion = Quaternion(fall.axis,fall.angle)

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
	return "%s   %d / %d   ·   [Esc] to stop" % ["Iron ore" if target.kind=="ore" else "Heartwood",target.hp,config.health]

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
	return player.weapon_key()==TOOLS[n.kind]

func stop_local() -> void:
	if focus and active.has(focus):
		if player.is_path_active():
			player.cancel_path()
		active[focus].contact=0
		active[focus].strike=-1.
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
			battle.hud.notify("Gathered   ·   %s to collect loot" % Controls.tag(KEY_L))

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
			n.strike=-1.
	for id in active.keys():
		if not live.has(id):
			if active[id].hp<=2:
				_hit(active[id],0)
			else:
				# Taken away without being worked down.
				active[id].model.queue_free()
				active[id].ring.queue_free()
				active.erase(id)
	settled=true
