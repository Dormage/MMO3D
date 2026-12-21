extends Control
const ItemIcon := preload("res://scripts/item_icon.gd")

const GOLD := Color("#f0ce8b")
const DARK := Color("#101a25ed")
const RED := Color("#eb6055")
var passive_icon := ItemIcon.new()
var combat: Node3D
var engagement := 0
var foes: Array = []
var message := ""

func target_frame() -> Rect2:
	return Rect2(maxf(size.x*.5-155,535 if size.x>=1170 else 0),22 if size.x>=1170 else 111,310,64)

func _input(event: InputEvent) -> void:
	if not is_visible_in_tree() or not event is InputEventMouseButton or not event.pressed or event.button_index!=MOUSE_BUTTON_RIGHT:
		return
	if get_tree().has_group("rpg_modal") or not target_frame().has_point(event.position): return
	var net = combat.player.network
	var actor = combat.selection()
	if not actor: actor=combat.target
	if actor and net and net.chat and not net.arena.active:
		get_viewport().set_input_as_handled()
		net.chat.social.context(actor)

var remaining := 0.0
var windups := {}
var stuns := {}
var breaks := []
var numbers: Array[Dictionary] = []


func _ready() -> void:
	add_to_group("item_huds")
	add_child(passive_icon)
	passive_icon.size = Vector2(34,34)
	passive_icon.hide()
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_IGNORE
	add_child(preload("res://scripts/minimap.gd").new())
	texture_filter = TEXTURE_FILTER_NEAREST
	tooltip.mouse_filter = MOUSE_FILTER_IGNORE
	tooltip.custom_minimum_size.x = 328
	tooltip.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	tooltip.add_theme_font_size_override("font_size", 15)
	var style := StyleBoxFlat.new()
	style.bg_color = DARK
	style.border_color = GOLD
	style.set_border_width_all(1)
	style.set_content_margin_all(12)
	tooltip.add_theme_stylebox_override("normal", style)
	tooltip.hide()
	add_child(tooltip)


func notify(text: String, duration := 2.4) -> void:
	message = text
	remaining = duration


func number(where: Vector3, amount: int, incoming: bool) -> void:
	numbers.append({"position": where, "amount": amount, "incoming": incoming, "age": 0.0})


func _process(delta: float) -> void:
	remaining -= delta
	for entry in breaks:
		entry.age += delta
	while not breaks.is_empty() and breaks.front().age > .85:
		breaks.pop_front()
	for entry in numbers:
		entry.age += delta
	while not numbers.is_empty() and numbers.front().age > 0.95:
		numbers.pop_front()
	queue_redraw()


func _text(at: Vector2, text: String, color: Color, font_size := 16, center := false) -> void:
	var font := get_theme_default_font()
	if center:
		at.x -= font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x * 0.5
	draw_string_outline(font, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, 4, Color(0, 0, 0, 0.8))
	draw_string(font, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, color)


func _bar(at: Vector2, width: float, ratio: float, color: Color) -> void:
	draw_rect(Rect2(at, Vector2(width, 10)), Color("#05090e"))
	draw_rect(Rect2(at + Vector2.ONE * 2, Vector2((width - 4) * ratio, 6)), color)


func monster_bar_ratio(actor: PopulationActor, enemy: Node, origin: Vector3) -> float:
	if not actor.targetable() or (actor != enemy and actor.global_position.distance_squared_to(origin) > 324.0):
		return -1.0
	return float(actor.health) / actor.max_health

func _draw() -> void:
	if combat.player.inspection_freeze:
		passive_icon.hide()
		tooltip.hide()
		return
	var net = combat.player.network
	if net and net.arena and net.arena.watching:
		tooltip.hide()
		passive_icon.hide()
		_draw_numbers(net.arena.camera)
		return
	var camera: Camera3D = combat.camera
	var origin: Vector3 = combat.player.global_position
	if engagement:
		var tint := RED if engagement==2 else Color("ffce40")
		for i in 14:
			tint.a = .31*pow(1.-i/14.,2.)
			draw_rect(Rect2(Vector2.ZERO,size).grow(-2.-3.*i),tint,false,3.)
	draw_set_transform(Vector2(216,0))
	draw_rect(Rect2(22, 22, 289, 76), DARK)
	draw_rect(Rect2(22, 22, 3, 76), GOLD)
	_text(Vector2(38, 47), "HP   %d / %d" % [combat.health, combat.maximum], Color.WHITE)
	_text(Vector2(210, 47), "%d gold" % RegionState.inventory.snapshot.gold, GOLD)
	_bar(Vector2(38, 55), 256, float(combat.health) / combat.maximum, RED if engagement else Color("#52ce9b"))
	var hint := "Click to select · Click again to act"
	if combat.player.network:
		hint = ("PvP" if combat.pvp else "Safe") + "  ·  %s Attack  ·  %s Duel  ·  %s Clear" % [Controls.label(KEY_1),Controls.label(KEY_J),Controls.label(KEY_X)]
	var work: String = combat.gathering.caption()
	if not work.is_empty():
		hint = work
	_text(Vector2(38,86),hint,RED if combat.pvp and work.is_empty() else Color("#b9cbdb"),13)
	draw_set_transform(Vector2.ZERO)
	var enemy: Node3D = combat.selection()
	if not enemy and is_instance_valid(combat.target) and combat.target.targetable():
		enemy = combat.target
	if enemy:
		var mob := enemy as PopulationActor
		var title: String = mob.display_name if mob else enemy.get_meta("inspect_name","Player")
		var hp: int = mob.health if mob else enemy.get_meta("inspect_hp",0)
		var maximum: int = mob.max_health if mob else enemy.get_meta("inspect_max",0)
		var frame := target_frame()
		var key := -int(enemy.get_meta("peer_id",0)) if enemy.has_meta("peer_id") else int(enemy.get_meta("server_id",0))
		var fighting: bool = foes.has(key) if net else enemy==combat.target
		if fighting:
			for pad in [4,8,12]:
				draw_rect(frame.grow(pad),Color(1,.08,.04,.16),false,4.)
		draw_rect(frame,Color("251710f5"))
		draw_rect(frame.grow(-1),RED if fighting else GOLD,false,2.)
		draw_rect(frame.grow(-5),Color("8b613d"),false,1.)
		var at := frame.position
		draw_string(get_theme_default_font(),at+Vector2(14,26),title,HORIZONTAL_ALIGNMENT_LEFT,184,15,GOLD)
		if maximum > 0:
			draw_string(get_theme_default_font(),at+Vector2(195,26),"%d / %d" % [hp, maximum],HORIZONTAL_ALIGNMENT_RIGHT,100,13,Color.WHITE)
			_bar(at+Vector2(14,34),282,float(hp)/maximum,RED if fighting else Color("#52ce9b"))
		if net:
			_text(at+Vector2(14,56),"Right-click for options",GOLD,11)
		else:
			_text(at+Vector2(14,56),"Click again to interact",Color.WHITE,11)
		var center := enemy.global_position + Vector3.UP * 0.08
		if not camera.is_position_behind(center):
			var ring := PackedVector2Array()
			for i in 41:
				var angle := TAU * i / 40.0
				var offset := Vector3(cos(angle), 0.0, sin(angle)) * (mob.body_radius + 0.36 if mob else 0.72)
				ring.append(camera.unproject_position(center + offset))
			var tint := GOLD
			if enemy.is_in_group("island_enemies") or enemy.get_meta("hostile",false): tint = Color("ff6252")
			elif enemy.has_meta("peer_id"): tint = Color("65caff")
			draw_polyline(ring,Color("160e16ce"),6.0,true)
			draw_polyline(ring,tint,3.0,true)
	for actor: PopulationActor in get_tree().get_nodes_in_group("island_enemies"):
		var bar_ratio := monster_bar_ratio(actor, enemy, origin)
		if bar_ratio < 0:
			continue
		var point := actor.global_position + Vector3.UP * (actor.model_height + 0.2)
		if camera.is_position_behind(point):
			continue
		var screen := camera.unproject_position(point)
		var title := actor.display_name
		_text(screen - Vector2(0, 6), title, Color.WHITE, 13, true)
		var width := 80.0
		_bar(screen - Vector2(width / 2.0, 0), width, bar_ratio, RED)
	if combat.player.network:
		_draw_warnings(camera,combat.player.network)
	for drop: Node3D in combat.drops:
		var dist := origin.distance_to(drop.global_position)
		if dist < 18.0 and not camera.is_position_behind(drop.global_position):
			var at := camera.unproject_position(drop.global_position) - Vector2(0, 26)
			if not drop.get_node("Caption").visible:
				_text(at, "Loot", GOLD, 15, true)
	_draw_numbers(camera)
	_draw_hotbar()
	if remaining > 0.0 and combat.skills.casting.is_empty():
		_text(Vector2(size.x * 0.5, size.y - 112), message, GOLD, 18, true)


const SLOT_NAMES := ["Attack", "Weapon", "Shield", "Head", "Body", "Legs", "Boots"]
const STEP := 70.0
var icons := {}
var tooltip := Label.new()
var hover_text := ""


func _hotbar_origin() -> Vector2:
	return Vector2(size.x * 0.5 - STEP * 3.5, size.y - 86)


func slot_at(point: Vector2) -> int:
	var local := point - _hotbar_origin()
	if Rect2(0, 0, STEP * 7, 68).has_point(local):
		return floori(local.x / STEP)
	return -1


func _icon(key: String, rect: Rect2, fallback: String) -> void:
	var row: Dictionary = combat.skills.definitions.get(key, {})
	if row.has("icon"):
		if not icons.has(row.icon):
			icons[row.icon] = load("res://assets/ui/abilities/" + row.icon)
		draw_texture_rect(icons[row.icon], rect, false)
	else:
		_text(rect.get_center() + Vector2(0, 4), fallback, Color("#a7b3c5"), 12, true)


func _draw_hotbar() -> void:
	var skills: RefCounted = combat.skills
	var start := _hotbar_origin()
	var mouse := get_local_mouse_position()
	if has_meta("inspect_passive"):
		remove_meta("inspect_passive")
	hover_text = ""
	draw_rect(Rect2(start - Vector2(6, 6), Vector2(STEP * 7 + 12, 80)), DARK)
	for i in skills.actions.size():
		var key: String = skills.actions[i]
		var at := start + Vector2(STEP * i + 2, 0)
		var box := Rect2(at, Vector2(66, 66))
		var hovered := box.has_point(mouse)
		var edge := GOLD if hovered or (i == 0 and (combat.selection() != null or combat.target != null)) else Color("#55647b")
		draw_rect(box, Color("#192736"))
		_icon(key, box.grow(-6), SLOT_NAMES[i])
		if not key.is_empty():
			var row: Dictionary = skills.definitions[key]
			var cd: float = skills.cooldowns.get(key, 0.0)
			if i > 0 and (cd > 0 or skills.global_cd > 0):
				var fraction: float = cd / maxf(0.001, row.cooldown_ms * 0.001) if cd > 0 else skills.global_cd * 2.0
				draw_rect(Rect2(at, Vector2(66, 66 * fraction)), Color("#040813d9"))
				if cd > 0:
					_text(at + Vector2(33, 40), "%.1f" % cd, Color.WHITE, 18, true)
			if hovered:
				hover_text = row.name
				if i > 0:
					hover_text += "   ·   %.1fs cooldown" % (row.cooldown_ms * 0.001)
				if row.description != "":
					hover_text += "\n" + row.description
		elif hovered:
			hover_text = "Equip " + SLOT_NAMES[i].to_lower() + " gear to unlock"
		draw_rect(box, edge, false, 2.0)
		_text(at + Vector2(6, 17), Controls.label(KEY_1+i).left(7), GOLD, 15)
	if not skills.casting.is_empty():
		var progress := 1.0 - float(skills.left) / maxf(skills.duration, 0.001)
		_bar(start + Vector2(95, -24), 300, progress, GOLD)
		_text(start + Vector2(245, -30), skills.definitions[skills.casting].name, GOLD, 15, true)
	_effects(skills.buffs, Vector2(240, 106))
	var passives = skills.accessories
	passive_icon.visible = passives.remaining > 0.0
	if passive_icon.visible:
		var box := Rect2(240+44*skills.buffs.size(),106,38,38)
		var id: String = passives.neck[0]
		draw_rect(box,DARK)
		var item := {"key":id,"tier":passives.neck[1]}
		if passive_icon.get_meta("inspect_item",{}) != item:
			passive_icon.display(RegionState.inventory.catalog.icon(item),item)
		passive_icon.position = box.position+Vector2(2,2)
		draw_rect(box,GOLD,false,1.0)
		_bar(box.position+Vector2(0,40),38,passives.remaining/2.0,GOLD)
		if box.has_point(mouse):
			set_meta("inspect_passive",{"key":id,"tier":passives.neck[1]})
	_effects(skills.debuffs, Vector2(size.x * 0.5 - 152, 84))
	tooltip.visible = not hover_text.is_empty()
	if tooltip.visible:
		tooltip.text = hover_text
		tooltip.reset_size()
		tooltip.position = Vector2(clampf(mouse.x - 156, 16, size.x - 350),
				maxf(144, start.y - tooltip.size.y - 18) if mouse.y > size.y * 0.5 else mouse.y + 30)


func _effects(group: Dictionary, at: Vector2) -> void:
	for key in group:
		var row: Dictionary = combat.skills.definitions[key]
		var state: Dictionary = group[key]
		var box := Rect2(at, Vector2(38, 38))
		draw_rect(box, DARK)
		_icon(key, box.grow(-2), row.name.left(2))
		draw_rect(box, GOLD if row.target == "self" else RED, false, 1.0)
		if state.time > 0:
			_text(at + Vector2(18, 52), "%ds" % ceili(state.time), Color.WHITE, 13, true)
		if state.count > 1:
			_text(at + Vector2(4, 35), str(state.count), GOLD, 14)
		if box.has_point(get_local_mouse_position()):
			hover_text = row.name + "\n" + row.description
		at.x += 44


func interruption(actor: Node3D) -> void:
	breaks.append({"at":actor.global_position + Vector3.UP * actor.model_height,"age":0.0})


func _draw_warnings(camera: Camera3D, net: Node) -> void:
	var now: float = net.clock
	for actor in windups:
		if not is_instance_valid(actor) or actor.health <= 0:
			continue
		var cast: Dictionary = windups[actor]
		var left: float = (cast.end-now)*.01
		var mine: bool = cast.victim == net.self_id or cast.key in ["eclipse_nova","shared_tithe","tempest_break","crown_of_totality","bone_cathedral","faultline_crown","rimefang","winters_maw"]
		if left <= 0 or (not mine and actor.global_position.distance_squared_to(combat.player.global_position)>324):
			continue
		var progress := clampf((now-cast.start)/maxf(1,cast.end-cast.start),0,1)
		var tint := Color("#ff653d").lerp(Color("#ffe7a4"),progress*progress) if mine else GOLD
		if mine and not actor.dragon_fx:
			_reach_ring(camera,actor.global_position+Vector3.UP*.06,cast.reach,progress,tint)
		var head: Vector3 = actor.global_position + Vector3.UP*(actor.model_height+.25)
		var selected: bool = actor == combat.target
		if not selected and camera.is_position_behind(head):
			continue
		var at := Vector2(size.x*.5,100) if selected else camera.unproject_position(head)+Vector2(0,39)
		var ability: String = "Frost Eruption" if cast.key == "rimefang" else combat.skills.definitions.get(cast.key,{}).get("name","Strike")
		if actor.dragon_fx:
			ability = {"call_brood":"Call the Brood", "rend":"Obsidian Rend", "nullfire":"Nullfire",
				"wingstorm":"Wingstorm · Stun", "cataclysm":"Cataclysm · Stun"}.get(cast.key,actor.dragon_element+" "+str(cast.key).capitalize())
		if actor.strike and cast.key == actor.species:
			ability = actor.strike.move[0]
		if cast.key in ["rimefang","winters_maw"]:
			ability = ("Winter’s Maw" if cast.key=="winters_maw" else "Frost Eruption") + " · Escape the ice"
			mine = false
		if cast.key=="crown_of_totality":
			ability = "Crown of Totality · Leave the shadow"
			mine = false
		if cast.key=="bone_cathedral":
			ability = "Cathedral of Bones · Escape the ribs"
			mine = false
		if cast.key=="faultline_crown":
			ability = "Faultline Crown · Escape the crystals"
			mine = false
		if cast.key=="tempest_break":
			ability = "Tempest Break · Escape the storm"
			mine = false
		if cast.key=="shared_tithe":
			ability = "Shared Tithe · Split the toll or escape"
			mine = false
		if cast.key=="eclipse_nova":
			ability = "Eclipse Nova · Leave the circle"
			mine = false
		var caption := "%s%s  %.1fs" % ["On you  ·  " if mine else "",ability,left]
		var width := maxf(154,get_theme_default_font().get_string_size(caption,HORIZONTAL_ALIGNMENT_LEFT,-1,14).x+24)
		draw_rect(Rect2(at-Vector2(width/2,19),Vector2(width,35)),DARK)
		_text(at,caption,tint,14,true)
		_bar(at+Vector2(6-width/2,3),width-12,progress,tint)
	for actor in stuns:
		if not is_instance_valid(actor) or stuns[actor] <= now:
			continue
		var head: Vector3 = actor.global_position+Vector3.UP*(actor.model_height+.3)
		if camera.is_position_behind(head):
			continue
		var at := camera.unproject_position(head)-Vector2(0,28)
		_text(at-Vector2(0,17),"Stunned  %.1fs" % ((stuns[actor]-now)*.01),GOLD,14,true)
		for i in 3:
			var angle := now*.055+TAU*i/3
			var star := at+Vector2(20*cos(angle),6*sin(angle))
			draw_line(star-Vector2(5,0),star+Vector2(5,0),GOLD,2,true)
			draw_line(star-Vector2(0,5),star+Vector2(0,5),Color.WHITE,2,true)
	for entry in breaks:
		if not camera.is_position_behind(entry.at):
			_text(camera.unproject_position(entry.at)-Vector2(0,76+entry.age*36),"Interrupted",Color("#ffb577"),18,true)


# The rim shows maximum reach, not an area attack. Only the victim sees it.
func _reach_ring(camera: Camera3D, center: Vector3, radius: float, progress: float, tint: Color) -> void:
	var previous := center+Vector3.RIGHT*radius
	for i in range(1,49):
		var angle := TAU*i/48
		var point := center+Vector3(cos(angle),0,sin(angle))*radius
		if not camera.is_position_behind(previous) and not camera.is_position_behind(point):
			var a := camera.unproject_position(previous)
			var b := camera.unproject_position(point)
			if i <= progress*48:
				draw_line(a,b,Color("#601519"),5,true)
				draw_line(a,b,tint,2.5,true)
			elif i%2 == 0:
				draw_line(a,b,Color("#ff754799"),2,true)
		previous = point


func _draw_numbers(camera: Camera3D) -> void:
	for entry in numbers:
		var point: Vector3 = entry.position + Vector3.UP * entry.age
		if not camera.is_position_behind(point):
			_text(camera.unproject_position(point) - Vector2(0, 38), "−%d" % entry.amount,
					RED if entry.incoming else GOLD, 24, true)
