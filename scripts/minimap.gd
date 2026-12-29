extends Control
## North is -Z. The two horizontal axes are server X/Y, in metres.
const EDGE := 196.0
const CENTER := Vector2.ONE * EDGE * .5
const PIXELS := EDGE / 100.0
const GOLD := Color("daa765")
const PLAYER := Color("51ff77")
const PEER := Color("419cff")
const NPC := Color("ffdb42")
const ENEMY := Color("ff5149")
const Goods := preload("res://scripts/town_goods.gd")

var game: Node
var region := ""
var terrain: Texture2D
var chart_origin := Vector2.ZERO
var chart_step := 0.5
var pixels := PIXELS
var origin := Vector2.ZERO
var coordinates := ""
var place := ""
var elapsed := 1.0

func _ready() -> void:
	name = "Minimap"
	game = get_parent().combat.get_parent()
	set_anchors_preset(PRESET_TOP_RIGHT)
	position = Vector2(get_parent().size.x-EDGE-18,16)
	size = Vector2(EDGE,EDGE+44)
	mouse_filter = MOUSE_FILTER_IGNORE
	texture_filter = TEXTURE_FILTER_LINEAR

func _load_chart(id: String) -> void:
	region = id
	terrain = null
	pixels = PIXELS
	var charts: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/minimaps.json"))
	if not charts.has(id):
		return
	var chart: Dictionary = charts[id]
	var image := Image.new()
	if image.load_png_from_buffer(Marshalls.base64_to_raw(chart.png)) != OK:
		return
	terrain = ImageTexture.create_from_image(image)
	chart_step = chart.step * .001
	chart_origin = Vector2(chart.x,chart.y) * chart_step
	pixels = PIXELS * clampf(float(chart.get("zoom", 1.0)), 0.5, 4.0)

func _process(delta: float) -> void:
	var net: Node = game.player.network
	visible = not game.player.inspection_freeze and not (net and (net.frames.is_empty() or (net.arena and net.arena.watching)))
	if not visible:
		return
	var id := "arena" if net and net.arena and net.arena.active else RegionState.current_id()
	elapsed += delta
	if id != region:
		_load_chart(id)
	elif elapsed < .075:
		return
	elapsed = 0
	var point: Vector3 = game.player.global_position
	if net:
		point = net.frames.back().points[net.self_id]
	origin = Vector2(point.x,point.z)
	place = "Arena" if id == "arena" else RegionState.current_name()
	coordinates = "X  %.2f     Y  %.2f" % [origin.x,origin.y]
	queue_redraw()

func _dot(point: Vector3, color: Color, radius := 3.5) -> void:
	var at := CENTER + (Vector2(point.x,point.z)-origin)*pixels
	if not Rect2(Vector2.ZERO,Vector2.ONE*EDGE).grow(-radius-1).has_point(at):
		return
	draw_circle(at,radius+1.25,Color("100c09"),true,-1,true)
	draw_circle(at,radius,color,true,-1,true)

# Share the world visibility decision, including party changes during stealth.
static func shows_peer(peer: Node3D) -> bool:
	return peer.is_visible_in_tree() and not peer.defeated

static func _alive(actor: Node) -> bool:
	return not actor.chest and not actor._dead and actor.health>0 and not actor.is_queued_for_deletion()

## Everyone friendly in the current region. The world map shows them too.
static func folk(controller: Node) -> Array[Node3D]:
	var people: Array[Node3D] = []
	for group in ["smugglers","city_guards"]:
		for person in controller.get_tree().get_nodes_in_group(group):
			people.append(person)
	for actor in controller.get_tree().get_nodes_in_group("population"):
		if not actor.is_in_group("island_enemies") and _alive(actor):
			people.append(actor)
	if controller.town_services:
		for id in controller.town_services.bodies:
			if id != Goods.BENCH and (id < Goods.MILL or id == Goods.ARENA or id >= 1000):
				people.append(controller.town_services.bodies[id])
	return people

func _draw() -> void:
	var area := Rect2(Vector2.ZERO,Vector2.ONE*EDGE)
	draw_rect(Rect2(Vector2.ZERO,size).grow(4),Color("20140fee"))
	draw_rect(area,Color("141c22"))
	if terrain:
		var scale_px := pixels * chart_step
		var chart := Rect2(CENTER+(chart_origin-origin)*pixels,terrain.get_size()*scale_px)
		var crop := chart.intersection(area)
		if crop.has_area():
			draw_texture_rect_region(terrain,crop,Rect2((crop.position-chart.position)/scale_px,crop.size/scale_px))
	for offset in [-1,0,1]:
		var d: float = EDGE*.5 + offset*25*pixels
		draw_line(Vector2(d,0),Vector2(d,EDGE),Color("ffe5b519"))
		draw_line(Vector2(0,d),Vector2(EDGE,d),Color("ffe5b519"))
	if region == "arena":
		# The town stays loaded behind the court, so only the server's own monsters belong here.
		for actor in get_tree().get_nodes_in_group("server_monsters"):
			if _alive(actor):
				_dot(actor.global_position,ENEMY)
	else:
		for actor in get_tree().get_nodes_in_group("population"):
			# Chests are hidden on purpose. Players have to spot them.
			if actor.is_in_group("island_enemies") and _alive(actor):
				_dot(actor.global_position,ENEMY)
		for person in folk(game):
			_dot(person.global_position,NPC)
	var net: Node = game.player.network
	if net and not net.frames.is_empty():
		var points: Dictionary = net.frames.back().points
		for id in net.peers:
			var peer: Node3D = net.peers[id]
			if points.has(id) and shows_peer(peer):
				var foe: bool = region=="arena" and net.arena and not net.arena.is_mate(id)
				_dot(points[id],ENEMY if foe else PEER,4.0)
	_dot(Vector3(origin.x,0,origin.y),PLAYER,4.75)
	draw_arc(CENTER,7.5,0,TAU,32,Color("dcffcf"),1.2,true)
	draw_rect(area.grow(1),GOLD,false,1.5)
	draw_rect(Rect2(Vector2.ZERO,size).grow(4),Color("885d32"),false,1.5)
	for corner in [area.position,area.end,Vector2(EDGE,0),Vector2(0,EDGE)]:
		draw_circle(corner,3,GOLD)
	draw_string(get_theme_default_font(),Vector2(0,EDGE+19),place,HORIZONTAL_ALIGNMENT_CENTER,EDGE,16,GOLD)
	draw_string(get_theme_default_font(),Vector2(0,EDGE+38),coordinates,HORIZONTAL_ALIGNMENT_CENTER,EDGE,14,Color("ffe4af"))
