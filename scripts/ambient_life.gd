extends Node3D
## Entirely visual. No bodies, timers, AI actors or replicated state.
const Sculpt := preload("res://scripts/critter_mesh.gd")
const MOTH := ["azure","ghost","ash","butterfly"]
const RUNNER := ["rat","skink"]
# Mode and tint of the drift around each habitat. The market is sheltered.
const AIR := {
	"town":[1,"ffb7a0"], "island":[0,"ffefa8"], "graveyard":[0,"b8edc7"],
	"wetlands":[0,"bfef95"], "desert":[2,"ffd391"], "ruins2":[1,"ec8352"],
	"pines":[0,"ffe98e"], "sobioor":[3,"ff8534"], "dragon_lair":[3,"fa5729"],
	"cave2":[0,"71e9ff"]
}

class Site:
	var kind: String
	var home: Vector3
	var axis: Vector3
	var seed: float
	var alert := 0.0
	var hold := 0.0
	var away := Vector3.ZERO

var player: Node3D
var peers: Dictionary
var visitors := PackedVector3Array()
var next_check := 0.
var region: String
var sites: Array[Site] = []
var nearby: Array[Site] = []
var batches: Dictionary[String,MultiMesh] = {}
var air: MultiMesh
var elapsed := 0.
var refresh := 0.
var settings: Node

func setup(map_id: String, actor: Node3D, visible_peers: Dictionary = {}) -> void:
	name = "AmbientLife"
	player = actor
	peers = visible_peers
	region = map_id
	settings = actor.get_node("/root/Controls")
	var layout: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/ambient_life.json"))
	for row in layout.get(region, []):
		var site := Site.new()
		site.kind = row[0]
		site.home = Vector3(row[1],row[2],row[3])
		site.axis = Vector3.RIGHT if row[4] == 0 else Vector3.BACK
		site.seed = fposmod(sites.size()*.618034+.07,1.)
		sites.append(site)
		if not batches.has(site.kind):
			var mat := ShaderMaterial.new()
			mat.shader = preload("res://shaders/critter.gdshader")
			mat.set_shader_parameter("moth",site.kind in MOTH)
			mat.set_shader_parameter("runner",site.kind in RUNNER)
			batches[site.kind] = _batch(site.kind,Sculpt.new().make(site.kind),mat,64)
	var drift := ShaderMaterial.new()
	drift.shader = preload("res://shaders/habitat_air.gdshader")
	drift.set_shader_parameter("vapor",preload("res://assets/worlds/island/vapor.png"))
	air = _batch("Drift",QuadMesh.new(),drift,512,true)

func _batch(label: String, mesh: Mesh, mat: Material, slots: int, colored := false) -> MultiMesh:
	var draw := MultiMeshInstance3D.new()
	draw.name = label
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_custom_data = true
	# Compatibility renderer needs explicit white instance colors for painted meshes.
	mm.use_colors = true
	mm.instance_count = slots
	if not colored:
		for i in slots:
			mm.set_instance_color(i,Color.WHITE)
	mm.visible_instance_count = 0
	mm.mesh = mesh
	draw.multimesh = mm
	draw.material_override = mat
	if colored or label in MOTH:
		draw.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	draw.extra_cull_margin = 11 if colored else 1
	add_child(draw)
	return mm

func _collect() -> void:
	var focus := player.global_position
	var lens := get_viewport().get_camera_3d()
	if lens and lens.global_basis.z.y > .18:
		focus = lens.global_position - lens.global_basis.z * clampf((lens.global_position.y-focus.y)/lens.global_basis.z.y,0.,80.)
	var radius := 21. if settings.quality == 1 else (43. if settings.quality == 2 else 31.)
	nearby.clear()
	var index := 0
	for site in sites:
		if focus.distance_squared_to(site.home) > radius*radius:
			site.alert = 0.
			site.hold = 0.
			continue
		nearby.append(site)
		if not settings.options.particles:
			continue
		var style: Array = AIR[region]
		if region == "desert" and site.kind in ["rat","dove"]:
			style = [0,"ffe5ac"]
		var count := 4 if style[0] == 2 else (6 if settings.quality == 1 else 16)
		var tint := Color(style[1])
		for j in count:
			if index >= air.instance_count:
				break
			air.set_instance_transform(index,Transform3D(Basis.IDENTITY,site.home))
			air.set_instance_color(index,tint)
			air.set_instance_custom_data(index,Color(fposmod(site.seed+j*.618,1.),fposmod(site.seed*32.+j*.413,1.),style[0]*.25))
			index += 1
	air.visible_instance_count = index

func _process(delta: float) -> void:
	if not is_visible_in_tree() or not is_instance_valid(player):
		return
	elapsed += delta
	refresh -= delta
	if refresh <= 0.:
		refresh = .22
		_collect()
	# Only read rendered avatars. Never let a hidden enemy disturb a flock.
	next_check -= delta
	if next_check <= 0.:
		next_check = .09
		visitors.clear()
		for id in peers:
			var actor: CharacterBody3D = peers[id]
			if is_instance_valid(actor) and actor.is_visible_in_tree() and actor.collision_layer != 0:
				visitors.append(actor.global_position)
	var counts := {}
	for kind in batches:
		counts[kind] = 0
	for site in nearby:
		_startle(site,delta)
		var kind := site.kind
		var count := 1 if kind in RUNNER else (3 if kind in MOTH else 2)
		for i in count:
			var slot: int = counts[kind]
			if slot >= batches[kind].instance_count:
				break
			_pose(site,i,batches[kind],slot)
			counts[kind] = slot+1
	for kind in batches:
		batches[kind].visible_instance_count = counts[kind]

func _startle(site: Site, delta: float) -> void:
	var offset := site.home - player.global_position
	for point in visitors:
		var other := site.home - point
		if other.length_squared() < offset.length_squared():
			offset = other
	var runner := site.kind in RUNNER
	if offset.length_squared() < (13. if runner else 22.):
		if site.hold <= 0. and site.alert < .05:
			offset.y = 0.
			site.away = offset.normalized() if offset.length_squared() > .001 else site.axis
			if runner:
				site.away = site.axis if offset.dot(site.axis) >= 0. else -site.axis
		site.hold = 1.6 + site.seed*1.7
	else:
		site.hold = maxf(0.,site.hold-delta)
	var rate := (1.45 if runner else .83) if site.hold > 0. else .34
	site.alert = move_toward(site.alert,1. if site.hold > 0. else 0.,delta*rate)

func _pose(site: Site, i: int, mm: MultiMesh, slot: int) -> Transform3D:
	var seed := fposmod(site.seed+i*.382,1.)
	var phase := seed*TAU
	var t := elapsed*(.83+.28*seed)+phase
	var lift := smoothstep(.08*i,1.,site.alert)
	var pos := site.home
	var size := .84+.3*seed
	var angle := phase
	var bank := 0.
	var activity := 1.
	if site.kind in RUNNER:
		# Pause and sniff before the next short dash.
		var step := sin(t*1.65+.65*sin(t*1.3))
		var scurry := .54*(smoothstep(-.46,.46,step)*2.-1.)
		pos += site.axis*scurry*(1.-lift) + site.away*2.92*lift
		pos.y += .106 + .012*sin(t*34.)*lift
		var direction := site.axis*signf(cos(t*1.65+.65*sin(t*1.3)))
		if lift > .005:
			direction = site.away if site.hold > 0. else -site.away
		angle = atan2(direction.x,direction.z)
		activity = maxf(1.-smoothstep(.15,.55,absf(step)),lift)
		size *= 1.-smoothstep(.88,1.,lift)
	elif site.kind in MOTH or site.kind == "bat":
		var bat := site.kind == "bat"
		var a := t*(1.52 if bat else 1.05) + .27*sin(t*2.)
		pos += Vector3(sin(a),0,cos(a)*.71)*(2.6 if bat else 1.12)
		pos.y += (3.3 if bat else .89)+.32*sin(t*2.32)+.14*sin(t*6.2)
		pos += (site.away*2.4+Vector3.UP*1.52)*lift
		angle = atan2(cos(a),-.71*sin(a))
		bank = -.28+.18*sin(t*3.)
	else:
		# Folded, pecking pair. Fan out into separate banking circles, then land.
		var dir := site.away.rotated(Vector3.UP, .48 if i else -.48)
		var orbit := dir.rotated(Vector3.UP,t*1.34)
		var hop := maxf(0.,sin(t*3.1))**6 * (1.-lift)
		pos += site.axis*((.53 if i else -.53) + .09*hop)
		pos.y += .083*hop
		pos += (dir*3.2 + orbit*2.1*lift)*lift
		pos.y += .129 + (4.8+.51*sin(t*2.9))*lift
		activity = smoothstep(0.,.19,lift)
		var launch := dir if site.hold > 0. else -dir
		var aim := launch.lerp(Vector3.UP.cross(orbit),smoothstep(.42,.95,lift))
		angle = lerp_angle(phase+.24*sin(t*2.),atan2(aim.x,aim.z),activity)
		bank = -.38*lift
	var basis := Basis(Vector3.UP,angle)*Basis(Vector3.BACK,bank)
	var pose := Transform3D(basis.scaled(Vector3.ONE*maxf(.001,size)),pos)
	mm.set_instance_transform(slot,pose)
	mm.set_instance_custom_data(slot,Color(seed,activity,seed))
	return pose
