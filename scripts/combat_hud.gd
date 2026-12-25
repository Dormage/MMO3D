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
	return Rect2(size.x*.5-155,16 if size.x>=1000 else 112,310,78)

var pointer := Vector2.INF

func _input(event: InputEvent) -> void:
	if event is InputEventMouse:
		pointer = get_global_transform_with_canvas().affine_inverse()*event.position
	if not is_visible_in_tree() or not event is InputEventMouseButton or not event.pressed or event.button_index!=MOUSE_BUTTON_RIGHT:
		return
	if get_tree().has_group("rpg_modal") or not target_frame().has_point(event.position): return
	var net = combat.player.network
	var actor = combat.selection()
	if not actor: actor=combat.target
	var town = combat.get_parent().get("town_services")
	if actor and town and town.bodies.values().has(actor):
		get_viewport().set_input_as_handled()
		town.context(town.bodies.find_key(actor),event.position)
		return
	if actor and net and net.chat and not net.arena.active:
		get_viewport().set_input_as_handled()
		net.chat.social.context(actor,event.position)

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
	var heavy := _damage_weight(amount)
	numbers.append({
		"position": where,
		"amount": amount,
		"incoming": incoming,
		"age": 0.0,
		"life": 0.95 + heavy * 0.22,
		"stick": heavy * 0.15,
	})


func _damage_weight(amount: int) -> float:
	return clampf((float(amount) - 80.0) / 120.0, 0.0, 1.0)


func _damage_size(amount: int) -> int:
	return int(round(22.0 + clampf(sqrt(float(maxi(amount, 0))) * 0.7, 0.0, 10.0)))


func _process(delta: float) -> void:
	remaining -= delta
	for entry in breaks:
		entry.age += delta
	while not breaks.is_empty() and breaks.front().age > .85:
		breaks.pop_front()
	for entry in numbers:
		entry.age += delta
	while not numbers.is_empty() and numbers.front().age > float(numbers.front().life):
		numbers.pop_front()
	queue_redraw()


func _text(at: Vector2, text: String, color: Color, font_size := 16, center := false) -> void:
	var font := get_theme_default_font()
	if center:
		at.x -= font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x * 0.5
	draw_string_outline(font, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, 4, Color(0, 0, 0, 0.8))
	draw_string(font, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, color)


func _bar(at: Vector2, width: float, ratio: float, color: Color, height := 10.0, inset := 2.0) -> void:
	draw_rect(Rect2(at, Vector2(width, height)), Color("#05090e"))
	draw_rect(Rect2(at + Vector2.ONE * inset, Vector2((width - inset * 2.0) * ratio, height - inset * 2.0)), color)


func _health_bar(at: Vector2, width: float, ratio: float, color: Color, target := false) -> void:
	var height := 12.75 if target else 7.5
	var inset := 2.0 if target else 1.0
	_bar(at, width, ratio, color, height, inset)
	if target:
		var reach := 5.0
		var pad := 2.0
		var left := at.x - pad
		var top := at.y - pad
		var right := at.x + width + pad
		var bottom := at.y + height + pad
		var edge := 2.0
		for corner in [
			[Vector2(left, top), Vector2(1, 0), Vector2(0, 1)],
			[Vector2(right, top), Vector2(-1, 0), Vector2(0, 1)],
			[Vector2(left, bottom), Vector2(1, 0), Vector2(0, -1)],
			[Vector2(right, bottom), Vector2(-1, 0), Vector2(0, -1)],
		]:
			draw_line(corner[0], corner[0] + corner[1] * reach, GOLD, edge)
			draw_line(corner[0], corner[0] + corner[2] * reach, GOLD, edge)


func monster_bar_ratio(actor: PopulationActor, enemy: Node, origin: Vector3) -> float:
	if not actor.targetable() or (actor != enemy and actor.global_position.distance_squared_to(origin) > 324.0):
		return -1.0
	return float(actor.health) / actor.max_health

# World labels use the same rectangles as the rendered HUD.
var occupied: Array[Rect2] = []

func _draw() -> void:
	occupied.clear()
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
	var hero: Node = combat.player
	var nameplate: String = hero.get_meta("inspect_name","Adventurer")
	var home := Rect2(16,16,294,78)
	_frame(home,nameplate,hero,combat.health,combat.maximum,engagement>0)
	var work: String = combat.gathering.caption()
	_text(Vector2(82,84),work if work else ("%s    ·    %d gold" % ["PvP" if combat.pvp else "Safe",RegionState.inventory.snapshot.gold]),GOLD,12)
	if net and net.chat:
		var y := 128
		for member in net.chat.social.party:
			if member==nameplate: continue
			var peer: Node
			for candidate in net.peers.values():
				if candidate.get_meta("inspect_name","")==member:
					peer = candidate
					break
			_frame(Rect2(16,y,212,56),member,peer,peer.get_meta("inspect_hp",0) if peer else 0,peer.get_meta("inspect_max",0) if peer else 0,false)
			y += 61
	var enemy: Node3D = combat.selection()
	if not enemy and is_instance_valid(combat.target) and combat.target.targetable():
		enemy = combat.target
	var target_effects: Dictionary = combat.effects_for(enemy) if enemy else {}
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
		_frame(frame,title,enemy,hp,maximum,fighting)
	var in_fight: bool = in_combat()
	if combat.health > 0:
		var self_name: bool = Nameplates.show_name(Nameplates.Category.SELF,false,in_fight)
		var self_hp: bool = Nameplates.show_hp(Nameplates.Category.SELF,false,in_fight,combat.health,combat.maximum)
		var self_effects: Dictionary = combat.skills.buffs
		if self_name or self_hp or (Controls.options.bar_effects and not self_effects.is_empty()):
			_player_bar(camera,hero,float(combat.health)/combat.maximum,Color("52ce9b"),self_effects,nameplate,self_name,self_hp)
	if net:
		for peer in net.peers.values():
			if not peer.is_visible_in_tree():
				continue
			var peer_hp: int = peer.get_meta("inspect_hp",0)
			var peer_max: int = peer.get_meta("inspect_max",0)
			var peer_target: bool = peer == enemy
			var peer_category: int = Nameplates.Category.TARGET if peer_target else Nameplates.Category.OTHER_PLAYER
			var peer_name: bool = Nameplates.show_name(peer_category,peer_target,in_fight)
			var peer_hp_bar: bool = Nameplates.show_hp(peer_category,peer_target,in_fight,peer_hp,peer_max)
			var peer_effects: Dictionary = combat.effects_for(peer)
			if not peer_name and not peer_hp_bar and not (Controls.options.bar_effects and not peer_effects.is_empty()):
				continue
			var peer_fighting: bool = foes.has(-int(peer.get_meta("peer_id",0)))
			_player_bar(camera,peer,float(peer_hp)/peer_max if peer_max>0 else 0.0,RED if peer_fighting else GOLD,peer_effects,peer.get_meta("inspect_name","Player"),peer_name,peer_hp_bar,peer_target)
	for actor: PopulationActor in get_tree().get_nodes_in_group("island_enemies"):
		var bar_ratio := monster_bar_ratio(actor, enemy, origin)
		if bar_ratio < 0:
			continue
		var point := actor.global_position + Vector3.UP * (actor.model_height + 0.2)
		if camera.is_position_behind(point):
			continue
		var screen := camera.unproject_position(point)
		var target_mob: bool = actor == enemy
		var mob_category: int = Nameplates.Category.TARGET if target_mob else Nameplates.Category.MOB
		var show_name: bool = Nameplates.show_name(mob_category,target_mob,in_fight)
		var show_bar: bool = Nameplates.show_hp(mob_category,target_mob,in_fight,actor.health,actor.max_health)
		if show_name:
			_text(screen - Vector2(0, 6), actor.display_name, Color.WHITE, 13, true)
		var width := 80.0
		if show_bar:
			_health_bar(screen - Vector2(width / 2.0, 0), width, bar_ratio, RED, target_mob)
		if Controls.options.bar_effects and (target_mob or bar_ratio < 1.0):
			var effects: Dictionary = target_effects if target_mob else combat.effects_for(actor)
			_overhead_effects(screen - Vector2(0,23 if show_name else 3),effects)
	if combat.player.network:
		_draw_warnings(camera,combat.player.network)
	for drop: Node3D in combat.drops:
		var dist := origin.distance_to(drop.global_position)
		if dist < 18.0 and not camera.is_position_behind(drop.global_position):
			var at := camera.unproject_position(drop.global_position) - Vector2(0, 26)
			if not drop.get_node("Caption").visible:
				_text(at, "Loot", GOLD, 15, true)
	_draw_numbers(camera)
	_draw_hotbar(target_effects)
	if net and combat.last_frame.get("duel",false):
		var seconds := ceili((combat.last_frame.get("duelReady",0)-net.clock)*.01)
		if seconds>0:
			_text(size*Vector2(.5,.4),str(mini(3,seconds)),GOLD,78,true)
	if remaining > 0.0 and combat.skills.casting.is_empty():
		_text(Vector2(size.x * 0.5, size.y - 112), message, GOLD, 18, true)


const SLOT_NAMES := ["Attack", "Weapon", "Shield", "Head", "Body", "Legs", "Boots"]
const STEP := 70.0
var icons := {}
const AbilityText := preload("res://scripts/ability_text.gd")
var tooltip := AbilityText.label(328)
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


func _draw_hotbar(target_effects: Dictionary) -> void:
	var skills: RefCounted = combat.skills
	var start := _hotbar_origin()
	var mouse := pointer
	if has_meta("inspect_passive"):
		remove_meta("inspect_passive")
	hover_text = ""
	var bar := Rect2(start - Vector2(6, 6), Vector2(STEP * 7 + 12, 80))
	occupied.append(bar)
	draw_rect(bar, DARK)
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
			var remaining := maxf(cd,skills.global_cd)
			if i == 0:
				remaining = maxf(remaining,skills.basic_remaining)
			if remaining > 0:
				var duration := float(row.get("cooldown_ms",0)) * .001 if cd > skills.global_cd else .5
				if i == 0 and skills.basic_remaining >= remaining:
					duration = skills.basic_interval
				var fraction := clampf(remaining / maxf(.001,duration),0,1)
				draw_rect(Rect2(at, Vector2(66, 66 * fraction)), Color("#040813d9"))
				var tint := Color("#ff5048") if remaining < 3 else (Color.YELLOW if remaining < 5 else Color.WHITE)
				_text(at + Vector2(33, 40), "%.1f" % maxf(.1,remaining), tint, 18, true)
			if hovered:
				hover_text = row.name
				if i > 0:
					hover_text += "   ·   %.1fs cooldown" % (row.cooldown_ms * 0.001)
				if row.description != "":
					hover_text += "\n" + AbilityText.format(key,skills.definitions)
		elif hovered:
			hover_text = "Equip " + SLOT_NAMES[i].to_lower() + " gear to unlock"
		if i == skills.pressed_slot:
			draw_rect(box.grow(-2), Color("#ffdb7033"))
			edge = GOLD
		draw_rect(box, edge, false, 2.0)
		_text(at + Vector2(6, 17), Controls.label(KEY_1+i).left(7), GOLD, 15)
	if not skills.casting.is_empty():
		var progress := 1.0 - float(skills.left) / maxf(skills.duration, 0.001)
		_bar(start+Vector2(0,70),STEP*7,progress,GOLD)
		_text(start+Vector2(245,80),skills.definitions[skills.casting].name,GOLD,11,true)
	var buffs_at := Vector2(size.x-406,18 if size.x>=1160 else 252)
	_effects(skills.buffs,buffs_at)
	var passives = skills.accessories
	passive_icon.visible = not passives.neck.is_empty()
	if passive_icon.visible:
		var box := Rect2(_slot(buffs_at,skills.buffs.size()),Vector2(38,38))
		occupied.append(box.grow_side(SIDE_BOTTOM,12))
		var id: String = passives.neck[0]
		draw_rect(box,DARK)
		var item := {"key":id,"tier":passives.neck[1]}
		if passive_icon.get_meta("inspect_item",{}) != item:
			passive_icon.display(RegionState.inventory.catalog.icon(item),item)
		passive_icon.position = box.position+Vector2(2,2)
		draw_rect(box,GOLD,false,1.0)
		if passives.remaining>0:
			_bar(box.position+Vector2(0,40),38,passives.remaining/2.0,GOLD)
		if box.has_point(mouse):
			set_meta("inspect_passive",{"key":id,"tier":passives.neck[1]})
	_effects(target_effects, target_frame().position+Vector2(0,96))
	tooltip.visible = not hover_text.is_empty() and not get_tree().has_group("open_inventory")
	if tooltip.visible:
		if tooltip.text != hover_text: tooltip.text = hover_text
		tooltip.reset_size()
		tooltip.position = Vector2(clampf(mouse.x - 156, 16, size.x - 350),
				maxf(144, start.y - tooltip.size.y - 18) if mouse.y > size.y * 0.5 else mouse.y + 30)


func in_combat() -> bool:
	if combat.player.network:
		return engagement > 0
	return is_instance_valid(combat.target)


func _player_bar(camera: Camera3D, actor: Node3D, ratio: float, color: Color, effects: Dictionary, caption := "", show_name := false, show_bar := true, target := false) -> void:
	var head: Vector3 = actor.global_position + Vector3.UP * (actor.model_height + .2)
	if camera.is_position_behind(head):
		return
	var screen := camera.unproject_position(head)
	if show_name:
		_text(screen - Vector2(0, 6), caption, Color.WHITE, 13, true)
	if show_bar:
		_health_bar(screen - Vector2(40,0),80,ratio,color,target)
	if Controls.options.bar_effects and not effects.is_empty():
		_overhead_effects(screen - Vector2(0,23 if show_name else 3),effects)

# Grow upward, keeping the name, HP and cast bar clear below the icons.
func _overhead_effects(base: Vector2, group: Dictionary) -> void:
	var index := 0
	for key in group:
		var state: Dictionary = group[key]
		var row: Dictionary = combat.skills.definitions.get(key,{})
		var columns := mini(5,group.size() - index + index%5)
		var offset := Vector2((index%5 - (columns-1)*.5)*29,-26-42*floori(index/5.0))
		var box := Rect2((base + offset - Vector2(13,0)).round(),Vector2(26,26))
		draw_rect(box,DARK)
		_icon(key,box.grow(-2),row.get("name",key).left(2))
		draw_rect(box,GOLD if row.get("target") == "self" else RED,false,1.0)
		if state.time > 0:
			_text(box.position+Vector2(13,-2),"%ds" % ceili(state.time),Color.WHITE,13,true)
		if state.count > 1:
			_text(box.position+Vector2(19,24),str(state.count),GOLD,13,true)
		index += 1

func _effects(group: Dictionary, at: Vector2) -> void:
	var index := 0
	for key in group:
		var row: Dictionary = combat.skills.definitions.get(key,{"name":key.capitalize(),"target":"enemy"})
		var state: Dictionary = group[key]
		var box := Rect2(_slot(at,index), Vector2(38, 38))
		occupied.append(box.grow_side(SIDE_BOTTOM,17))
		draw_rect(box, DARK)
		_icon(key, box.grow(-2), row.name.left(2))
		draw_rect(box, GOLD if row.target == "self" else RED, false, 1.0)
		if state.time > 0:
			_text(box.position + Vector2(18, 52), "%ds" % ceili(state.time), Color.WHITE, 13, true)
		if state.count > 1:
			_text(box.position + Vector2(4, 35), str(state.count), GOLD, 14)
		if box.has_point(pointer):
			hover_text = row.name
			if combat.skills.definitions.has(key):
				hover_text += "\n" + AbilityText.format(key,combat.skills.definitions)
		index += 1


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
		var selected: bool = actor == combat.selection() or (not combat.selection() and actor == combat.target)
		if not selected and camera.is_position_behind(head):
			continue
		var at := target_frame().position+Vector2(180,69) if selected else camera.unproject_position(head)+Vector2(0,23)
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
		var width := 238.0 if selected else 86.0
		_bar(at-Vector2(width*.5,7),width,progress,tint)
		var caption := ability.get_slice(" · ",0) if selected else "%.1fs"%left
		_text(at+Vector2(0,2),caption,Color.WHITE,11,true)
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
		if entry.age > entry.life:
			continue
		var rise: float = maxf(0.0, entry.age - entry.stick)
		var point: Vector3 = entry.position + Vector3.UP * rise
		if not camera.is_position_behind(point):
			_text(camera.unproject_position(point) - Vector2(0, 38), "−%d" % entry.amount,
					RED if entry.incoming else GOLD, _damage_size(entry.amount), true)

func _slot(origin: Vector2, index: int) -> Vector2:
	return origin+Vector2(index%4*44,floori(index/4.0)*56)

func _frame(rect: Rect2, title: String, actor: Node, hp: int, maximum: int, fighting: bool) -> void:
	occupied.append(rect.grow(12 if fighting else 2))
	var at := rect.position
	var center := at+Vector2(31,rect.size.y*.5)
	draw_rect(rect,Color("241711f5"))
	draw_rect(rect,RED if fighting else GOLD,false,2)
	draw_rect(rect.grow(-5),Color("815836"),false,1)
	draw_circle(center,22,GOLD)
	draw_circle(center,20,Color("392228") if fighting else DARK)
	_portrait(center,actor,title)
	var width := rect.size.x-72
	draw_string(get_theme_default_font(),at+Vector2(60,23),title,HORIZONTAL_ALIGNMENT_LEFT,width-26,14,GOLD)
	if actor and "equipment" in actor:
		var tier: int = actor.equipment.get("main_hand",["",1])[1]
		_text(at+Vector2(rect.size.x-33,23),"T%d"%tier,GOLD,12)
	if maximum>0:
		_bar(at+Vector2(60,32),width,float(hp)/maximum,RED if fighting else Color("52ce9b"))
		_text(at+Vector2(60+width*.5,41),"%d / %d"%[hp,maximum],Color.WHITE,11,true)
	elif not actor:
		_text(at+Vector2(60,41),"Out of view",GOLD,11)

var rings := {}
var outlines := {}
var _outline_serial := 0

func _hostility_color(actor: Node) -> Color:
	if actor is PopulationActor or actor.get_meta("hostile",false):
		return RED
	if actor.has_meta("peer_id"):
		return Color("65caff")
	return GOLD

func _outline_root(actor: Node) -> Node3D:
	if actor is PopulationActor or actor == combat.player or actor.has_meta("peer_id"):
		var model = actor.get("_model")
		if model is Node3D:
			return model
	if actor.has_meta("person"):
		var person = actor.get_node_or_null(String(actor.get_meta("person")))
		if person is Node3D:
			return person
	return actor as Node3D

func _outline_parts(root: Node3D) -> Array:
	var parts: Array = []
	if root is MeshInstance3D:
		parts.append(root)
	parts.append_array(root.find_children("*","MeshInstance3D",true,false))
	return parts

func _wants_outline(part: MeshInstance3D) -> bool:
	if part.has_meta("target_outline") or part.mesh == null:
		return false
	if part.layers == 0 or not part.is_visible_in_tree():
		return false
	if part.mesh is PlaneMesh or part.mesh is QuadMesh:
		return false
	return part.mesh.get_surface_count() > 0

# Back-face shell per mesh. Shells hang off the actor, not its model, so the
# player rim, weapon aura and stealth passes do not pick them up.
func _sync_outline(actor: Node, tint: Color) -> void:
	var root := _outline_root(actor)
	if root == null:
		_clear_outline(actor)
		return
	var state: Dictionary = outlines.get(actor,{})
	var material: ShaderMaterial = state.get("material")
	if material == null:
		material = ShaderMaterial.new()
		material.shader = preload("res://shaders/target_outline.gdshader")
		state["material"] = material
	material.set_shader_parameter("tint",tint)
	var shells: Dictionary = state.get("shells",{})
	var keep := {}
	for part: MeshInstance3D in _outline_parts(root):
		if not _wants_outline(part):
			continue
		var id: int = part.get_instance_id()
		keep[id] = true
		if not shells.has(id):
			var shell := MeshInstance3D.new()
			_outline_serial += 1
			shell.name = "TargetOutline_%d" % _outline_serial
			shell.mesh = part.mesh
			shell.skin = part.skin
			shell.material_override = material
			shell.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			shell.set_meta("target_outline",true)
			actor.add_child(shell)
			if part.skeleton != NodePath():
				var skel := part.get_node_or_null(part.skeleton)
				if skel:
					shell.skeleton = shell.get_path_to(skel)
			shell.global_transform = part.global_transform
			shell.layers = part.layers
			shell.visibility_range_begin = part.visibility_range_begin
			shell.visibility_range_begin_margin = part.visibility_range_begin_margin
			shell.visibility_range_end = part.visibility_range_end
			shell.visibility_range_end_margin = part.visibility_range_end_margin
			shell.visibility_range_fade_mode = part.visibility_range_fade_mode
			shells[id] = [shell,part]
		var entry: Array = shells[id]
		var shell: MeshInstance3D = entry[0]
		var source: MeshInstance3D = entry[1]
		if not is_instance_valid(shell) or not is_instance_valid(source):
			if is_instance_valid(shell):
				shell.visible = false
				shell.queue_free()
			shells.erase(id)
			continue
		if shell.mesh != source.mesh:
			shell.mesh = source.mesh
		if shell.skin != source.skin:
			shell.skin = source.skin
		shell.global_transform = source.global_transform
		shell.layers = source.layers
	for id in shells.keys():
		if keep.has(id):
			continue
		var entry: Array = shells[id]
		var shell: MeshInstance3D = entry[0]
		if is_instance_valid(shell):
			shell.visible = false
			shell.queue_free()
		shells.erase(id)
	state["shells"] = shells
	outlines[actor] = state

func _clear_outline(actor: Node) -> void:
	var state: Dictionary = outlines.get(actor,{})
	var shells: Dictionary = state.get("shells",{})
	for id in shells:
		var entry: Array = shells[id]
		var shell: MeshInstance3D = entry[0]
		if is_instance_valid(shell):
			shell.visible = false
			shell.queue_free()
	outlines.erase(actor)

func _exit_tree() -> void:
	for actor in outlines.keys():
		_clear_outline(actor)

func _physics_process(_delta: float) -> void:
	var net = combat.player.network
	var selected = combat.selection()
	if not selected and is_instance_valid(combat.target) and combat.target.targetable():
		selected = combat.target
	var wanted := {}
	var outlined := {}
	var show: bool = is_visible_in_tree() and not combat.player.inspection_freeze and not (net and net.arena and net.arena.watching)
	if show:
		if selected and selected.is_visible_in_tree():
			wanted[selected] = not net and selected==combat.target
			outlined[selected] = _hostility_color(selected)
		if net:
			for id in foes:
				var foe = net.peers.get(-id) if id<0 else net.monsters.actors.get(id)
				if is_instance_valid(foe) and foe.is_visible_in_tree() and (foe.targetable() if foe is PopulationActor else not foe.defeated):
					wanted[foe] = true
	for actor in rings.keys():
		if not wanted.has(actor):
			if is_instance_valid(rings[actor]): rings[actor].queue_free()
			rings.erase(actor)
	for actor in wanted:
		if not rings.has(actor):
			var ring := MeshInstance3D.new()
			ring.mesh = PlaneMesh.new()
			ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			var material := ShaderMaterial.new()
			material.shader = preload("res://shaders/target_floor.gdshader")
			ring.material_override = material
			combat.add_child(ring)
			rings[actor] = ring
		var marker: MeshInstance3D = rings[actor]
		var feet: Vector3 = actor.global_position
		var radius: float = actor.body_radius+.36 if actor is PopulationActor else .72
		var ray := PhysicsRayQueryParameters3D.create(feet+Vector3.UP*.55,feet-Vector3.UP*1.5,1)
		var floor_hit: Dictionary = actor.get_world_3d().direct_space_state.intersect_ray(ray)
		var normal: Vector3 = floor_hit.get("normal",Vector3.UP)
		if normal.y < .55: normal = Vector3.UP
		var surface: Vector3 = floor_hit.get("position",feet)
		marker.global_transform = Transform3D(Basis(Quaternion(Vector3.UP,normal)).scaled(Vector3.ONE*radius),surface+normal*.035)
		marker.material_override.set_shader_parameter("tint",RED if wanted[actor] else _hostility_color(actor))
		marker.material_override.set_shader_parameter("fighting",wanted[actor])
		marker.material_override.set_shader_parameter("selected",actor==selected)
	for actor in outlines.keys():
		if not outlined.has(actor):
			_clear_outline(actor)
	for actor in outlined:
		_sync_outline(actor,outlined[actor])

const Style := preload("res://scripts/hero_style.gd")

func _portrait(center: Vector2, actor: Node, title: String) -> void:
	if actor is PopulationActor:
		var file: String = "res://assets/ui/portraits/"+actor.species+".webp"
		if not icons.has(file):
			icons[file] = load(file) if ResourceLoader.exists(file) else null
			if not icons[file] and FileAccess.file_exists(file):
				var image := Image.new()
				if image.load_webp_from_buffer(FileAccess.get_file_as_bytes(file))==OK:
					icons[file] = ImageTexture.create_from_image(image)
		if icons[file]:
			draw_texture_rect(icons[file],Rect2(center-Vector2.ONE*19,Vector2.ONE*38),false)
			return
	if actor and "look" in actor:
		var code: int = actor.look
		var hair := Color(Style.COLORS[0][Style.value(code,Style.DYE)])
		var skin := Color(Style.COLORS[1][Style.value(code,Style.SKIN)])
		draw_circle(center+Vector2.UP*2,16,hair)
		draw_circle(center+Vector2.DOWN*3,13,skin)
		for side in [-1,1]:
			var eye := center+Vector2(5*side,3)
			draw_circle(eye,2.1,DARK)
			draw_line(eye+Vector2(-3,-4),eye+Vector2(3,-4),hair,2)
			draw_circle(center+Vector2(side*6,-10),7,hair)
		draw_arc(center+Vector2(0,6),4,.45,2.69,10,Color("773936"),1.5,true)
	else:
		_text(center+Vector2(0,6),title.left(1).to_upper(),GOLD,18,true)
