extends "res://scripts/rpg_window.gd"
## The world on one sheet: the open regions, its roads, portals and people.
## The roads are painted into the character creation atlas.
const Chart := preload("res://scripts/world_chart.gd")
const Minimap := preload("res://scripts/minimap.gd")
const PORTAL := Color("c58bff")
const CLOSEST := 3.
var game: Node
var view := Control.new()
var legend := Control.new()
var portals: Dictionary = {}
var people: Dictionary = {}
var names := {}
var zoom := 1.
var corner := Vector2.ZERO
var hover := ""
var hovered_gate := ""
var dragging := false

func _ready() -> void:
	super()
	heading.text = "World map"
	window.add_child(view)
	view.clip_contents = true
	view.texture_filter = TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	view.draw.connect(_draw_world)
	view.gui_input.connect(_view_input)
	window.add_child(legend)
	legend.mouse_filter = MOUSE_FILTER_IGNORE # The title bar behind it drags the window.
	legend.draw.connect(_draw_legend)
	view.mouse_exited.connect(_clear_hover)
	for region in RegionState.regions:
		names[region.id] = region.name

func _clear_hover() -> void:
	hover = ""
	hovered_gate = ""
	dragging = false

func open() -> void:
	# The server may have moved them since the map was last open.
	portals = {}
	var gates := preload("res://scripts/road_portals.gd").layout(game)
	for id in gates:
		if gates.has(gates[id].partner) and Chart.TILES.has(gates[id].region):
			portals[id] = gates[id]
	if people.is_empty():
		people = JSON.parse_string(FileAccess.get_file_as_string("res://data/world_map.json")).npcs
	GameAudio.cue("ui/menu_open")
	_clear_hover()
	show()
	_layout()

func _layout() -> void:
	window.size = Vector2(minf(size.x-32,1480),minf(size.y-32,1000)).max(Vector2(420,320))
	# Keep the frame close to the shape of the world.
	var inner := window.size-Vector2(44,104)
	var shape := Chart.WORLD.size
	var fit := minf(inner.x/shape.x,inner.y/shape.y)
	window.size = (shape*fit+Vector2(44,104)).max(Vector2(420,320))
	window.scale = Vector2.ONE
	view.position = Vector2(22,60)
	view.size = window.size-Vector2(44,104)
	legend.size = Vector2(310,24)
	legend.position = Vector2(window.size.x-400,22)
	legend.visible = window.size.x >= 580 # Room for it beside the title.
	heading.size = Vector2(window.size.x-63,58)
	close.position = Vector2(window.size.x-55,21)
	_center()
	_fit()

func _fit() -> void:
	zoom = _least()
	_bound()

func _least() -> float:
	return minf(view.size.x/Chart.WORLD.size.x,view.size.y/Chart.WORLD.size.y)

func _bound() -> void:
	var sheet := Chart.WORLD.size*zoom
	for axis in 2:
		var spare: float = view.size[axis]-sheet[axis]
		corner[axis] = spare*.5 if spare >= 0 else clampf(corner[axis],spare,0)
	view.queue_redraw()

func _process(_delta: float) -> void:
	if visible:
		view.queue_redraw()
		window.queue_redraw()

func _input(event: InputEvent) -> void:
	if visible and not _chatting() and event is InputEventKey and event.pressed and not event.echo and event.keycode in [KEY_ESCAPE,Controls.key(KEY_M)]:
		get_viewport().set_input_as_handled()
		cancel()

func _view_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_LEFT:
			dragging = event.pressed
		elif event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_DOWN]:
			zoom_at(event.position,1.2 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1./1.2)
	elif event is InputEventMouseMotion:
		if dragging:
			corner += event.relative
			_bound()
		hover = _name_at(event.position)

func zoom_at(point: Vector2, factor: float) -> void:
	var spot := (point-corner)/zoom
	zoom = clampf(zoom*factor,_least(),CLOSEST)
	corner = point-spot*zoom
	_bound()
	hover = _name_at(point)

func _to_view(id: String, x: float, z: float) -> Vector2:
	return corner+Chart.place(id,x,z)*zoom

func here() -> String:
	var net: Node = game.player.network
	return "" if net and net.arena and net.arena.active else RegionState.current_id()

## Everyone on the map as [region, x, z, name]. The region the player is in is
## live, the others are where the server puts them.
func folk() -> Array:
	var rows := []
	var current := here()
	for id in people:
		if id != current:
			for row in people[id]:
				rows.append([id,row.x,row.z,_person(row.key,int(row.id))])
	if Chart.TILES.has(current):
		var services: Dictionary = game.town_services.bodies if game.town_services else {}
		for person in Minimap.folk(game):
			var id = services.find_key(person)
			rows.append([current,person.global_position.x,person.global_position.z,_person(person.get_meta("person",""),0 if id == null else id)])
	return rows

func _person(key: String, id: int) -> String:
	if id and id < 1000:
		return game.town_services.NAMES.get(id,"")
	if roster.is_empty():
		roster = JSON.parse_string(FileAccess.get_file_as_string("res://data/townsfolk.json"))
	return roster.get(key,{}).get("name","")
var roster := {}

func _name_at(point: Vector2) -> String:
	hovered_gate = ""
	var nearest := 10.
	for id in portals:
		var gate: Dictionary = portals[id]
		var distance := _to_view(gate.region,gate.position[0],gate.position[2]).distance_to(point)
		if distance < nearest:
			nearest = distance
			hovered_gate = id
	if hovered_gate:
		var to: String = portals[hovered_gate].to
		return "Portal to "+String(names.get(to,to))
	nearest = 7.
	var person := ""
	for row in folk():
		var distance := _to_view(row[0],row[1],row[2]).distance_to(point)
		if distance < nearest and not row[3].is_empty():
			nearest = distance
			person = row[3]
	return person

func _mark(at: Vector2, color: Color, radius: float, sheet: Control = view) -> void:
	sheet.draw_circle(at,radius+1.25,Color("100c09"),true,-1,true)
	sheet.draw_circle(at,radius,color,true,-1,true)

func _draw_world() -> void:
	var font := RpgStyle.font()
	view.draw_rect(Rect2(Vector2.ZERO,view.size),Color("141c22"))
	var current := here()
	view.draw_texture_rect(Chart.ATLAS,Rect2(corner,Chart.WORLD.size*zoom),false)
	for row in folk():
		_mark(_to_view(row[0],row[1],row[2]),Minimap.NPC,3.2)
	for id in portals:
		var gate: Dictionary = portals[id]
		var at := _to_view(gate.region,gate.position[0],gate.position[2])
		if hovered_gate and (id == hovered_gate or gate.partner == hovered_gate):
			view.draw_arc(at,10.,0,TAU,32,Color("ffe4af"),2.,true)
		_draw_portal(at)
	for id in Chart.TILES:
		_draw_name(font,id,id == current)
	_draw_players(font,current)
	if not current.is_empty() and not Chart.TILES.has(current):
		var note := "You are in %s, which is not on this map." % names.get(current,current)
		_plate(font,Vector2(16,view.size.y-16),note,15,Color("ffe4af"))
	if not hover.is_empty():
		_plate(font,view.get_local_mouse_position()+Vector2(14,-8),hover,14,Color("ffe4af"))

func _draw_portal(at: Vector2, sheet: Control = view) -> void:
	sheet.draw_circle(at,7.5,Color("100c09"),true,-1,true)
	sheet.draw_circle(at,6.,Color("3b1d5c"),true,-1,true)
	sheet.draw_arc(at,5.,0,TAU,24,PORTAL,2.2,true)

func _draw_name(font: Font, id: String, current: bool) -> void:
	var tile := Chart.tile(id)
	var text: String = names.get(id,id)
	var wide := font.get_string_size(text,HORIZONTAL_ALIGNMENT_LEFT,-1,15).x
	var top := corner+Vector2(tile.get_center().x,tile.position.y)*zoom
	var foot := top.y+tile.size.y*zoom
	_plate(font,Vector2(top.x-wide*.5,foot-10),text,15,Color("ffdb8a") if current else Color("f3e2c3"))

func _plate(font: Font, at: Vector2, text: String, points: int, color: Color) -> void:
	var wide := font.get_string_size(text,HORIZONTAL_ALIGNMENT_LEFT,-1,points).x
	if text == hover:
		at.x = clampf(at.x,8,maxf(8,view.size.x-wide-8))
		at.y = clampf(at.y,points+1,view.size.y-8)
	view.draw_rect(Rect2(at-Vector2(7,points),Vector2(wide+14,points+7)),Color("160f0bd8"))
	view.draw_string(font,at,text,HORIZONTAL_ALIGNMENT_LEFT,-1,points,color)

func _draw_players(font: Font, current: String) -> void:
	if current.is_empty() or not Chart.tile(current).has_area():
		return
	var net: Node = game.player.network
	var me: Vector3 = game.player.global_position
	if net and not net.frames.is_empty():
		var points: Dictionary = net.frames.back().points
		me = points.get(net.self_id,me)
		for id in net.peers:
			if points.has(id) and Minimap.shows_peer(net.peers[id]):
				_mark(_to_view(current,points[id].x,points[id].z),Minimap.PEER,4.)
	var at := _to_view(current,me.x,me.z)
	var pulse := fmod(Time.get_ticks_msec()*.001,1.6)/1.6
	view.draw_arc(at,4.+16.*pulse,0,TAU,32,Color(Minimap.PLAYER,1.-pulse),2.,true)
	# A pin: its tip is where the player stands.
	for layer in [[9.5,Color("100c09"),1.6],[8.,Minimap.PLAYER,0.]]:
		var head := at-Vector2(0,20)
		view.draw_circle(head,layer[0],layer[1],true,-1,true)
		view.draw_colored_polygon(PackedVector2Array([head+Vector2(-layer[0]*.88,layer[0]*.45),head+Vector2(layer[0]*.88,layer[0]*.45),at+Vector2(0,layer[2])]),layer[1])
	view.draw_circle(at-Vector2(0,20),3.2,Color("0f3d1c"),true,-1,true)

func _draw_legend() -> void:
	var font := RpgStyle.font()
	var at := Vector2(10,12)
	for row in [["You",Minimap.PLAYER],["Players",Minimap.PEER],["People",Minimap.NPC],["Portals",PORTAL]]:
		if row[0] == "Portals":
			_draw_portal(at,legend)
		else:
			_mark(at,row[1],4.,legend)
		legend.draw_string(font,at+Vector2(13,5),row[0],HORIZONTAL_ALIGNMENT_LEFT,-1,13,Color("f3e2c3"))
		at.x += 33+font.get_string_size(row[0],HORIZONTAL_ALIGNMENT_LEFT,-1,13).x
