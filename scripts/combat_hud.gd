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

## Name colours by how many tiers a monster is above the player's weapon.
const TIER_GAP := {-2:Color("#74d66b"),-1:Color("#a3a7ad"),0:Color("#ffe066"),1:Color("#ff9d3c"),2:Color("#ff5548")}

## [tier, is a boss] from the server, or empty while it is not known.
func monster_tier(actor: Node) -> Array:
	var net = combat.player.network
	if not net or not actor is PopulationActor or not "monster_tiers" in net:
		return []
	return net.monster_tiers.get(actor.species,[])

func monster_color(actor: Node, unknown: Color) -> Color:
	var row := monster_tier(actor)
	if row.is_empty():
		return unknown
	return TIER_GAP[clampi(row[0]-weapon_tier(combat.player),-2,2)]

func weapon_tier(actor: Node) -> int:
	return actor.equipment.get("main_hand",["",1])[1]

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
var zone_text := ""
var zone_color := GOLD
var zone_left := 0.0
const ZONE_TIME := 2.6
var windups := {}
var stuns := {}
var breaks := []
var numbers: Array[Dictionary] = []
const Tuning := preload("res://scripts/combat_tuning.gd")
const MAX_NUMBERS := 60
var fonts := {}


func _ready() -> void:
	add_to_group("item_huds")
	add_child(portraits)
	add_child(passive_icon)
	passive_icon.size = Vector2(34,34)
	passive_icon.hide()
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_IGNORE
	add_child(preload("res://scripts/minimap.gd").new())
	var hidden_monsters := preload("res://scripts/hidden_monsters.gd").new()
	hidden_monsters.name = "HiddenMonsters"
	hidden_monsters.combat = combat
	add_child(hidden_monsters)
	texture_filter = TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	tooltip.hide()
	add_child(tooltip)


func notify(text: String, duration := 2.4) -> void:
	message = text
	remaining = duration


## A large line above the hero, for crossing the edge of a safe zone.
func announce_zone(safe: bool) -> void:
	zone_text = "Entered safe zone" if safe else "Left safe zone  ·  PvP"
	zone_color = Color("63dcad") if safe else RED
	zone_left = ZONE_TIME


## `style` may hold kind (tick, basic, skill, crit, heal or note), mine, direction,
## text and gold. Everything has a plain default.
func number(where: Vector3, amount: int, incoming: bool, style := {}) -> void:
	var heavy := _damage_weight(amount)
	var kind: String = style.get("kind","basic")
	# Numbers that land together on one body fan out instead of stacking.
	var lane := 0
	for entry in numbers:
		if kind != "note" and entry.kind != "note" and entry.age < .16 and entry.position.distance_squared_to(where) < 1.:
			lane += 1
		elif kind not in ["tick","note","heal"] and entry.kind != "note" and entry.position.distance_squared_to(where) < 1.:
			entry.lift += 58. # Make room: the newest hit is the one to read.
	if numbers.size() >= MAX_NUMBERS:
		numbers.pop_front()
	numbers.append({
		"position": where,
		"amount": amount,
		"incoming": incoming,
		"age": 0.0,
		"life": (.65 if kind=="tick" else 1.1) + heavy * 0.25,
		# Stay put for the burst, then fly.
		"stick": (.04 if kind=="tick" else .13) + heavy * 0.15,
		"scatter": Vector2.ZERO if kind=="note" else Vector2(randf_range(-1,1),randf_range(-1,1))*Tuning.number_scatter,
		"vary": 1. if kind=="note" else randf_range(1.-Tuning.number_size_scatter,1.+Tuning.number_size_scatter),
		"kind": kind,
		"mine": style.get("mine",true),
		"direction": style.get("direction",Vector3.ZERO),
		"text": style.get("text",""),
		"gold": style.get("gold",false),
		"lane": lane,
		"lift": 0.,
		"raised": 0.,
	})


func _damage_weight(amount: int) -> float:
	return clampf((float(amount) - 80.0) / 120.0, 0.0, 1.0)


func _process(delta: float) -> void:
	zone_left = maxf(0.0,zone_left-delta)
	remaining -= delta
	for entry in breaks:
		entry.age += delta
	while not breaks.is_empty() and breaks.front().age > .85:
		breaks.pop_front()
	for entry in numbers:
		entry.age += delta
		entry.raised = lerpf(entry.raised,entry.lift,1.-exp(-delta*22.))
	# Lifetimes differ, so an old one can sit behind a younger one.
	numbers = numbers.filter(func(entry: Dictionary): return entry.age <= entry.life)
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
	_frame(home,nameplate,hero,combat.health,combat.maximum,engagement>0,combat.gathering.caption())
	if net and net.chat:
		var y := 128
		var by_name := {}
		for peer in net.peers.values():
			by_name[peer.get_meta("inspect_name","")] = peer
		var members: Array = net.chat.social.party
		if net.arena and net.arena.active:
			members = net.arena.mates().map(func(row): return row.name)
		for member in members:
			if member==nameplate: continue
			var peer: Node = by_name.get(member)
			_frame(Rect2(16,y,212,56),member,peer,
				peer.get_meta("inspect_hp",0) if peer else 0,
				peer.get_meta("inspect_max",0) if peer else 0,false)
			y += 61
	var enemy: Node3D = combat.selection()
	if not enemy and is_instance_valid(combat.target) and combat.target.targetable():
		enemy = combat.target
	var target_effects: Dictionary = combat.effects_for(enemy) if enemy else {}
	if enemy:
		var mob := enemy as PopulationActor
		var title: String = mob.display_name if mob else enemy.get_meta("inspect_name","Player")
		var hp: int = mob.health if mob else enemy.get_meta("inspect_hp",0)
		var maximum: int = (0 if mob.chest else mob.max_health) if mob else enemy.get_meta("inspect_max",0)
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
			var peer_fighting: bool = foes.has(-int(peer.get_meta("peer_id",0)))
			var tone := RED if peer_fighting else GOLD
			if net.arena and net.arena.active:
				# Tell the teams apart at a glance.
				var mate: bool = net.arena.is_mate(int(peer.get_meta("peer_id",0)))
				tone = Color("52ce9b") if mate else RED
				peer_hp_bar = peer_hp > 0
			if not peer_name and not peer_hp_bar and not (Controls.options.bar_effects and not peer_effects.is_empty()):
				continue
			_player_bar(camera,peer,float(peer_hp)/peer_max if peer_max>0 else 0.0,tone,peer_effects,peer.get_meta("inspect_name","Player"),peer_name,peer_hp_bar,peer_target)
	var mobs := get_tree().get_nodes_in_group("island_enemies")
	if enemy is PopulationActor and enemy in mobs:
		mobs.erase(enemy) # Last, so no other bar or name covers the target's.
		mobs.append(enemy)
	for actor: PopulationActor in mobs:
		var bar_ratio := monster_bar_ratio(actor, enemy, origin)
		if bar_ratio < 0:
			continue
		var point := actor.global_position + Vector3.UP * (actor.model_height + 0.2)
		if camera.is_position_behind(point):
			continue
		var screen := camera.unproject_position(point)
		var target_mob: bool = actor == enemy
		if actor.chest:
			# Named like an NPC, but only up close: finding one is the fun.
			if target_mob or (actor.global_position.distance_to(origin) < 9.0 and Nameplates.show_name(Nameplates.Category.NPC,false,in_fight)):
				_text(screen - Vector2(0,6),actor.display_name,actor.chest.tint.lerp(Color.WHITE,.45),14,true)
			continue
		var mob_category: int = Nameplates.Category.TARGET if target_mob else Nameplates.Category.MOB
		var show_name: bool = Nameplates.show_name(mob_category,target_mob,in_fight)
		var show_bar: bool = Nameplates.show_hp(mob_category,target_mob,in_fight,actor.health,actor.max_health)
		if show_name:
			_text(screen - Vector2(0, 6), actor.display_name, monster_color(actor,Color.WHITE), 13, true)
		var width := 80.0
		if show_bar:
			_health_bar(screen - Vector2(width / 2.0, 0), width, bar_ratio, Tuning.calm_glow if calm(actor) else RED, target_mob)
		if Controls.options.bar_effects and (target_mob or bar_ratio < 1.0):
			var effects: Dictionary = target_effects if target_mob else combat.effects_for(actor)
			_overhead_effects(screen - Vector2(0,23 if show_name else 3),effects)
	if combat.player.network:
		_draw_warnings(camera,combat.player.network)
	for drop: Node3D in combat.drops:
		if not drop.is_visible_in_tree() or not camera.is_position_in_frustum(drop.global_position):
			continue
		var at := camera.unproject_position(drop.global_position)
		if Controls.held(KEY_ALT):
			_draw_loot(at, drop.get_meta("loot_lines"))
		elif origin.distance_to(drop.global_position) < 18.0 and not drop.get_node("Caption").visible:
			_text(at - Vector2(0, 40), "Loot", GOLD, 15, true)
	_draw_numbers(camera)
	_draw_hotbar(target_effects)
	if net and combat.last_frame.get("duel",false):
		var seconds := ceili((combat.last_frame.get("duelReady",0)-net.clock)*.01)
		if seconds>0:
			_text(size*Vector2(.5,.4),str(mini(3,seconds)),GOLD,78,true)
		_draw_duel_exit(net.clock)
	if zone_left > 0.0:
		var shown := Color(zone_color,minf(1.0,zone_left/.6))
		_text(Vector2(size.x*.5,size.y*.3),zone_text,shown,30,true)
	if remaining > 0.0 and combat.skills.casting.is_empty():
		_text(Vector2(size.x * 0.5, size.y - 112), message, GOLD, 18, true)


## Three seconds to come back after leaving the duel area.
func _draw_loot(anchor: Vector2, lines: Array) -> void:
	var font := get_theme_default_font()
	var width := 0.0
	for line in lines:
		width = maxf(width, font.get_string_size(line[0], HORIZONTAL_ALIGNMENT_LEFT, -1, 15).x)
	var extent := Vector2(ceilf(width)+20, lines.size()*21+8)
	var limit := (size-extent-Vector2.ONE*4).max(Vector2.ONE*4)
	var pos := Vector2(anchor.x-extent.x*0.5, anchor.y-46-extent.y)
	var box := Rect2(pos.clamp(Vector2.ONE*4, limit), extent)
	# Try above, below, then either side of another pouch or unit frame.
	var best := INF
	for offset in [Vector2.ZERO, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT]:
		var start: Vector2 = pos + offset * (extent+Vector2(5,92))
		for step in range(6):
			var dir := 1 if offset == Vector2.DOWN else -1
			var trial := Rect2((start+Vector2(0,dir*step*(extent.y+4))).clamp(Vector2.ONE*4,limit).round(),extent)
			var overlap := 0.0
			for other in occupied:
				overlap += trial.intersection(other).get_area()
			if overlap < best:
				best = overlap
				box = trial
			if best == 0.: break
		if best == 0.: break
	occupied.append(box.grow(2))
	draw_line(anchor, anchor.clamp(box.position,box.end),Color(GOLD,.65),1.5,true)
	draw_rect(box,DARK)
	draw_rect(box,Color(GOLD,.62),false)
	for i in lines.size():
		_text(box.position + Vector2(10,20+i*21),lines[i][0],lines[i][1],15)


func _draw_duel_exit(clock: int) -> void:
	var area: Dictionary = combat.last_frame.get("duelArea",{})
	if area.is_empty():
		return
	if area.leave:
		_text(size*Vector2(.5,.27),"Go back to the duel area or you lose",RED,22,true)
		_text(size*Vector2(.5,.36),str(clampi(ceili((area.leave-clock)*.01),0,3)),RED,64,true)
	elif area.rivalLeave:
		_text(size*Vector2(.5,.27),"%s left the duel area: %d" % [combat.last_frame.opponentName,
			clampi(ceili((area.rivalLeave-clock)*.01),0,3)],GOLD,20,true)

const SLOT_NAMES := ["Attack", "Weapon", "Shield", "Head", "Body", "Legs", "Boots"]
const STEP := 70.0
var icons := {}
const AbilityText := preload("res://scripts/ability_text.gd")
var tooltip := preload("res://scripts/effect_cards.gd").new()
## The card under the pointer (title, facts, icon, text), and its skill or effect.
var hover := {}
var hover_key := ""

func _hover(key: String, basic := false, about := "") -> void:
	var definitions: Dictionary = combat.skills.definitions
	hover_key = key
	var row: Dictionary = definitions.get(key,{})
	var facts := AbilityText.facts(row,basic)
	hover = {"title":row.get("name",key.capitalize()),"icon":row.get("icon",""),
		"facts":"  ·  ".join([about,facts].filter(func(part): return part != "")),
		"text":AbilityText.format(key,definitions) if row else ""}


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
	hover = {}
	hover_key = ""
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
				_hover(key,i==0,SLOT_NAMES[i] if i==0 else SLOT_NAMES[i]+" skill")
		elif hovered:
			hover = {"title":SLOT_NAMES[i],"text":"Equip " + ("a weapon" if i < 2 else "a shield" if i == 2 else SLOT_NAMES[i].to_lower() + " gear") + " to unlock this slot."}
		if i == skills.pressed_slot:
			draw_rect(box.grow(-2), Color("#ffdb7033"))
			edge = GOLD
		draw_rect(box, edge, false, 2.0)
		var key_text := Controls.tag(KEY_1+i)
		var points := 15
		while points > 9 and get_theme_default_font().get_string_size(key_text,HORIZONTAL_ALIGNMENT_LEFT,-1,points).x > 58:
			points -= 1
		_text(at + Vector2(4, 17), key_text, GOLD, points)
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
	tooltip.visible = not hover.is_empty() and not get_tree().has_group("open_inventory")
	if tooltip.visible:
		# The skill sits next to the pointer. Its effects go above it at the hotbar and below it elsewhere.
		var above := mouse.y > size.y*.5
		var definitions: Dictionary = skills.definitions
		tooltip.present(hover,AbilityText.references([hover_key],definitions) if hover_key else [],definitions,above)
		var room := start.y-26.0 if above else size.y-mouse.y-46.0
		tooltip.scale = Vector2.ONE*minf(1,room/tooltip.size.y)
		var span: Vector2 = tooltip.size*tooltip.scale
		tooltip.position = Vector2(clampf(mouse.x-span.x*.5,16,size.x-span.x-16),
				start.y-18-span.y if above else mouse.y+30).round()
		occupied.append(tooltip.get_global_rect())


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
			_hover(key,false,"Active effect")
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
		var mine: bool = cast.victim == net.self_id or cast.key in ["eclipse_nova","shared_tithe","tempest_break","crown_of_totality","bone_cathedral","lantern_corona","faultline_crown","rimefang","winters_maw"]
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
			ability = "Dusk Reap" if actor.strike.role=="reap" else actor.strike.move[0]
		if cast.key in ["rimefang","winters_maw"]:
			ability = ("Winter’s Maw" if cast.key=="winters_maw" else "Frost Eruption") + " · Escape the ice"
			mine = false
		if cast.key=="crown_of_totality":
			ability = "Crown of Totality · Leave the shadow"
			mine = false
		if cast.key=="bone_cathedral":
			ability = "Cathedral of Bones · Escape the ribs"
			mine = false
		if cast.key=="lantern_corona":
			ability = "Lantern Corona · Leave the circle"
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


## Thrown up and away from the blow, slowing down and then sagging a little.
static func number_path(entry: Dictionary, sideways: float) -> Vector2:
	var t: float = maxf(0.0, entry.age - entry.stick)
	var speed: float = Tuning.number_speed*(.55 if entry.kind in ["tick","note"] else 1.)
	var travel := speed*.24*(1.-exp(-t/.24))
	var fan: float = ceilf(entry.lane*.5)*(1. if entry.lane%2 else -1.)
	return Vector2(sideways*travel*1.1+fan*(16.+travel*.7),-travel*1.5+42.*t*t-absf(fan)*6.)


## Zooms in, bursts past full size, dips a touch and settles.
static func number_scale(entry: Dictionary) -> float:
	var kind: String = "hurt" if entry.incoming and entry.kind != "note" else entry.kind
	var pop: float = Tuning.number_pop[kind]
	if kind != "note":
		pop += .25*smoothstep(80.,600.,entry.amount)
	var t: float = entry.age
	if t < Tuning.number_zoom:
		return lerpf(.45,1.,t/Tuning.number_zoom)
	if t < Tuning.number_burst:
		return lerpf(1.,pop,smoothstep(Tuning.number_zoom,Tuning.number_burst,t))
	if t < Tuning.number_settle:
		var back := (t-Tuning.number_burst)/(Tuning.number_settle-Tuning.number_burst)
		return lerpf(pop,1.,1.-pow(1.-back,2.))-.1*sin(back*PI)*back
	if kind == "crit" and t < Tuning.number_settle+.2:
		return 1.+Tuning.number_beat*sin((t-Tuning.number_settle)/.2*PI)
	return 1.


## 1 at the peak of the burst, 0 once settled.
static func number_glow(entry: Dictionary) -> float:
	var t: float = entry.age
	var glow := smoothstep(0.,Tuning.number_burst,t)*(1.-smoothstep(Tuning.number_burst,Tuning.number_settle+.05,t))
	if entry.kind == "crit" and t > Tuning.number_settle:
		glow = maxf(glow,.7*sin(clampf((t-Tuning.number_settle)/.2,0.,1.)*PI))
	return glow


static func number_heat(kind: String, amount: int) -> Color:
	var heat := maxi(amount,Tuning.number_heat_floor.get(kind,0))
	var rows: Array = Tuning.number_heat
	for i in range(1,rows.size()):
		if heat < rows[i][0]:
			return rows[i-1][1].lerp(rows[i][1],clampf(inverse_lerp(rows[i-1][0],rows[i][0],heat),0.,1.))
	return rows[-1][1]


static func number_points(entry: Dictionary) -> float:
	if entry.kind == "note":
		return Tuning.number_size.note
	var points: float = Tuning.number_size[entry.kind]
	if entry.incoming:
		points = maxf(points,Tuning.number_size.hurt)
	return (points+minf(sqrt(maxf(entry.amount,0.))*Tuning.number_growth,Tuning.number_growth_limit))*entry.vary


func _number_font(kind: String) -> Font:
	if fonts.is_empty():
		for name in ["basic","skill","crit"]:
			var face := FontVariation.new()
			face.base_font = get_theme_default_font()
			face.variation_embolden = {"basic":.25,"skill":.75,"crit":1.1}[name]
			if name != "basic":
				face.variation_transform = Transform2D(Vector2(1,0),Vector2(.2 if name=="crit" else .1,1),Vector2.ZERO)
			fonts[name] = face
	return fonts.get(kind,fonts.basic)


func _draw_numbers(camera: Camera3D) -> void:
	for entry in numbers:
		if entry.age > entry.life or camera.is_position_behind(entry.position):
			continue
		var kind: String = entry.kind
		var sideways := clampf(entry.direction.dot(camera.global_basis.x),-1.,1.)
		var at: Vector2 = camera.unproject_position(entry.position)-Vector2(0,42)+entry.scatter-Vector2(0,entry.raised)+number_path(entry,sideways)
		var hurt: bool = entry.incoming and kind != "note"
		var color: Color = Tuning.number_color.hurt if hurt else (Tuning.number_color[kind] if Tuning.number_color.has(kind) else number_heat(kind,entry.amount))
		if entry.gold:
			color = Color("ffd45e")
		var points := number_points(entry)
		if entry.gold:
			points *= 1.35
		if not entry.mine:
			points *= Tuning.bystander_number
			color.a *= .72
		# Whole steps keep the glyph cache small and the digits sharp.
		var font_size := int(snappedf(points*number_scale(entry),2.))
		color.a *= 1.-smoothstep(.65,1.,entry.age/entry.life)
		var text: String = entry.text
		if text.is_empty():
			text = ("−%d" if hurt else ("%d!" if kind=="crit" else ("+%d" if kind=="heal" else "%d")))%entry.amount
		var font := _number_font(kind)
		var wide := font.get_string_size(text,HORIZONTAL_ALIGNMENT_LEFT,-1,font_size).x
		var middle: Vector2 = at-Vector2(0,points*.35)
		at.x -= wide*.5
		at.y += (font_size-points)*.35 # Grow from the middle, not the baseline.
		if kind == "note":
			at.y -= 34. # Above the number of the same hit.
		var border := 9 if kind in ["crit","note"] else (7 if kind=="skill" else 6)
		var glow := number_glow(entry) if entry.mine and kind not in ["tick","note"] else 0.
		if kind == "heal":
			glow *= smoothstep(8.,60.,entry.amount) # Resting ticks stay quiet.
		if glow > .02 and Controls.options.hit_flash:
			if not hurt:
				_number_burst(middle,maxf(wide*.62,points*.8),Color(color if kind=="heal" else number_heat("skill",entry.amount),color.a),glow,entry)
			draw_string_outline(font,at,text,HORIZONTAL_ALIGNMENT_LEFT,-1,font_size,border+12,Color(color,.55*glow*color.a))
			color = color.lerp(Color(1,1,1,color.a),.85*glow)
		draw_string_outline(font,at,text,HORIZONTAL_ALIGNMENT_LEFT,-1,font_size,border,Color(.07,.03,.02,.9*color.a))
		draw_string(font,at,text,HORIZONTAL_ALIGNMENT_LEFT,-1,font_size,color)

## Rays thrown out behind a number at the peak of its burst.
func _number_burst(center: Vector2, reach: float, color: Color, glow: float, entry: Dictionary) -> void:
	var count: int = {"basic":6,"skill":9,"crit":13}.get(entry.kind,6)
	var open := smoothstep(0.,Tuning.number_settle,entry.age)
	for i in count:
		# Uneven, but the same on every frame of one number.
		var angle: float = TAU*(i+.35*sin(i*7.3+entry.vary*90.))/count+entry.vary*40.
		var way := Vector2(cos(angle),sin(angle)*.62)
		var side := Vector2(-way.y,way.x).normalized()*reach*.055
		var from := center+way*reach*(.55+.4*open)
		var to := center+way*reach*(1.05+.75*open+.22*sin(i*4.1))
		draw_primitive(PackedVector2Array([from-side,from+side,to]),
			PackedColorArray([Color(color,.85*glow*color.a),Color(color,.85*glow*color.a),Color(color.lerp(Color.WHITE,.5),0.)]),PackedVector2Array())

func _slot(origin: Vector2, index: int) -> Vector2:
	return origin+Vector2(index%4*44,floori(index/4.0)*56)

const HudSkin := preload("res://scripts/rpg_skin.gd")
var portraits := preload("res://scripts/hud_portraits.gd").new()

func _panel(rect: Rect2, cut: float, color: Color) -> void:
	var a := rect.position
	var b := rect.end
	draw_colored_polygon(PackedVector2Array([
		Vector2(a.x+cut,a.y),Vector2(b.x-cut,a.y),Vector2(b.x,a.y+cut),
		Vector2(b.x,b.y-cut),Vector2(b.x-cut,b.y),Vector2(a.x+cut,b.y),
		Vector2(a.x,b.y-cut),Vector2(a.x,a.y+cut)]),color)

func _frame(rect: Rect2, title: String, actor: Node, hp: int, maximum: int, fighting: bool, caption := "") -> void:
	occupied.append(rect.grow(12 if fighting else 2))
	var small := rect.size.y < 70.
	var at := rect.position
	var accent := RED if fighting else Color("daa65b")
	var center := at+Vector2(rect.size.y*.5+1,rect.size.y*.5)
	var radius := 22. if small else 32.
	var left := at.x+rect.size.y+1
	var right := rect.end.x-12.
	_panel(rect.grow(1),9,Color("100c0bf2"))
	_panel(rect,8,accent)
	_panel(rect.grow(-2),7,Color("482719"))
	_panel(rect.grow(-4),6,Color("835539"))
	_panel(rect.grow(-5),5,Color("321c1b") if fighting else Color("20191afc"))
	draw_line(at+Vector2(9,1),Vector2(rect.end.x-9,at.y+1),Color("ffe7a0"),1.)
	draw_circle(center,radius+2,Color("0c0808"),true,-1,true)
	draw_circle(center,radius+1,accent,true,-1,true)
	draw_circle(center,radius-1,Color("17222e"),true,-1,true)
	draw_circle(center+Vector2.DOWN*radius*.18,radius*.79,Color("384354"),true,-1,true)
	_portrait(center,radius-1,actor,title)
	draw_arc(center,radius,-2.9,-.35,40,Color("ffe7a0"),1.5,true)
	var baseline := at.y+(21 if small else 25)
	var row := monster_tier(actor)
	var tier: int = weapon_tier(actor) if actor != null and "equipment" in actor else row[0] if row else 0
	var has_tier := tier > 0
	var title_width := right-left-(32 if has_tier else 0)
	var points := 16 if small else 19
	while points > 12 and HudSkin.font().get_string_size(title,HORIZONTAL_ALIGNMENT_LEFT,-1,points).x > title_width:
		points -= 1
	draw_string(HudSkin.font(),Vector2(left,baseline),title,HORIZONTAL_ALIGNMENT_LEFT,title_width,points,monster_color(actor,HudSkin.PALE))
	if has_tier:
		var badge := Vector2(right-13,baseline-6)
		_panel(Rect2(badge-Vector2(14,9),Vector2(28,18)),4,accent)
		_panel(Rect2(badge-Vector2(13,8),Vector2(26,16)),3,Color("432817"))
		_text(badge+Vector2(0,4),"T%d"%tier,GOLD,11,true)
	var bar := Rect2(left,baseline+5,right-left,19 if small else 21)
	if maximum > 0:
		_panel(bar,4,Color("936738"))
		_panel(bar.grow(-1),3,Color("100d12"))
		var fill := bar.grow(-3)
		fill.size.x *= clampf(float(hp)/maximum,0.,1.)
		var danger := hp*4 <= maximum
		draw_rect(fill,Color("ae3333") if danger or fighting else Color("15825d"))
		draw_rect(Rect2(fill.position,Vector2(fill.size.x,fill.size.y*.45)),Color("ea6050") if danger or fighting else Color("40b786"))
		draw_line(fill.position,fill.position+Vector2(fill.size.x,0),Color("ffffff77"))
		_text(bar.get_center()+Vector2(0,4),"%d / %d"%[hp,maximum],Color.WHITE,12,true)
	elif not actor or small:
		_text(bar.position+Vector2(0,14),"Out of view",HudSkin.MUTED,12)
	if actor == combat.player:
		var y := rect.end.y-11
		if caption:
			draw_string(get_theme_default_font(),Vector2(left,y),caption,HORIZONTAL_ALIGNMENT_LEFT,right-left,12,GOLD)
		else:
			var dot := Vector2(left+5,y-4)
			draw_circle(dot,4,RED if combat.pvp else Color("63dcad"),true,-1,true)
			_text(Vector2(left+15,y),"PvP" if combat.pvp else "Safe",HudSkin.MUTED,12)
			var gold := "%d gold" % RegionState.inventory.snapshot.gold
			draw_string(get_theme_default_font(),Vector2(left,y),gold,HORIZONTAL_ALIGNMENT_RIGHT,right-left,12,GOLD)

var rings := {}
var outlines := {}
var _outline_serial := 0
var _marked: Node
var _marked_age := 1.0

## The one hostile actor the player is attacking or has selected. Friendly
## players, NPCs and chests keep their quiet ring.
func marks(actor: Node) -> bool:
	if actor is PopulationActor:
		return actor.chest == null
	return actor != null and actor.get_meta("hostile",false)

## A monster that never attacks first.
func calm(actor: Node) -> bool:
	var net = combat.player.network
	return net != null and actor is PopulationActor and actor.chest == null \
		and net.calm_monsters.get("region","") == RegionState.current_id() and net.calm_monsters.species.has(actor.species)

func _target_color(actor: Node) -> Color:
	if marks(actor):
		return Tuning.calm_glow if calm(actor) else Tuning.target_glow
	return _hostility_color(actor)

## 1 the moment a target is picked, then quickly 0.
func mark_pop() -> float:
	return pow(1.-clampf(_marked_age/Tuning.target_pop,0.,1.),2.)

func _hostility_color(actor: Node) -> Color:
	if actor is PopulationActor and actor.chest:
		return actor.chest.tint
	if calm(actor):
		return Tuning.calm_glow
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
	if part.has_meta("target_outline") or part.name == "BossRelic" or part.mesh == null:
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
	var strong := marks(actor)
	var pop := mark_pop() if strong else 0.
	material.set_shader_parameter("tint",tint.lerp(Color.WHITE,pop*.8))
	material.set_shader_parameter("width",Tuning.target_outline*(1.+pop) if strong else Tuning.quiet_outline)
	if strong and not material.next_pass:
		var edge := ShaderMaterial.new()
		edge.shader = material.shader
		edge.set_shader_parameter("tint",Color("140a05"))
		material.next_pass = edge
	elif not strong:
		material.next_pass = null
	if strong:
		material.next_pass.set_shader_parameter("width",Tuning.target_outline*(1.6+pop))
	# Sunk into the body, only the silhouette is left and not every fold.
	var sunk: float = clampf(actor.body_radius,.3,1.6) if strong and actor is PopulationActor else .35 if strong else 0.
	material.set_shader_parameter("behind",sunk)
	if strong: material.next_pass.set_shader_parameter("behind",sunk+.06)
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
		var shell = entry[0]
		var source = entry[1]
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
		var shell = entry[0]
		if is_instance_valid(shell):
			shell.visible = false
			shell.queue_free()
		shells.erase(id)
	state["shells"] = shells
	outlines[actor] = state

# Untyped on purpose: a target can be freed while outlined, taking its shells
# with it, and a freed object cannot be passed or assigned to a typed name.
func _clear_outline(actor) -> void:
	var state: Dictionary = outlines.get(actor,{})
	var shells: Dictionary = state.get("shells",{})
	for id in shells:
		var entry: Array = shells[id]
		var shell = entry[0]
		if is_instance_valid(shell):
			shell.visible = false
			shell.queue_free()
	outlines.erase(actor)

func _exit_tree() -> void:
	for actor in outlines.keys():
		_clear_outline(actor)

func _physics_process(delta: float) -> void:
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
			outlined[selected] = _target_color(selected)
		if net:
			for id in foes:
				var foe = net.peers.get(-id) if id<0 else net.monsters.actors.get(id)
				if is_instance_valid(foe) and foe.is_visible_in_tree() and (foe.targetable() if foe is PopulationActor else not foe.defeated):
					wanted[foe] = true
	var marked: Node = selected if outlined.has(selected) and marks(selected) else null
	_marked_age += delta
	if not is_instance_valid(_marked) or marked != _marked:
		_marked = marked
		_marked_age = 0.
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
		var strong: bool = actor == marked
		if strong: radius = (radius+.1)*1.5*(1.+mark_pop()*.6)
		marker.global_transform = Transform3D(Basis(Quaternion(Vector3.UP,normal)).scaled(Vector3.ONE*radius),surface+normal*(.05 if strong else .035))
		marker.material_override.render_priority = 1 if strong else 0
		marker.material_override.set_shader_parameter("tint",_target_color(actor) if strong else Tuning.calm_glow if calm(actor) else RED if wanted[actor] else _hostility_color(actor))
		marker.material_override.set_shader_parameter("marked",strong)
		marker.material_override.set_shader_parameter("pop",mark_pop() if strong else 0.)
		marker.material_override.set_shader_parameter("fade",Tuning.bystander_ring if marked else 1.)
		marker.material_override.set_shader_parameter("fighting",wanted[actor])
		marker.material_override.set_shader_parameter("selected",actor==selected)
	for actor in outlines.keys():
		if not outlined.has(actor):
			_clear_outline(actor)
	for actor in outlined:
		_sync_outline(actor,outlined[actor])

func _portrait(center: Vector2, radius: float, actor: Node, title: String) -> void:
	if actor is PopulationActor:
		var file: String = "res://assets/ui/portraits/"+actor.species+".webp"
		if not icons.has(file):
			icons[file] = load(file) if ResourceLoader.exists(file) else null
			if not icons[file] and FileAccess.file_exists(file):
				var image := Image.new()
				if image.load_webp_from_buffer(FileAccess.get_file_as_bytes(file))==OK:
					icons[file] = ImageTexture.create_from_image(image)
		if icons[file]:
			draw_texture_rect(icons[file],Rect2(center-Vector2.ONE*radius,Vector2.ONE*radius*2.),false)
			return
	var photo := portraits.get_photo(title,actor) if not actor or "look" in actor else null
	if photo:
		var points := PackedVector2Array()
		var uv := PackedVector2Array()
		for i in 48:
			var v := Vector2.from_angle(i*TAU/48.)
			points.append(center+v*radius)
			uv.append((Vector2.ONE+v)*.5)
		draw_colored_polygon(points,Color.WHITE,uv,photo)
	else:
		_text(center+Vector2(0,6),title.left(1).to_upper(),GOLD,18,true)
