extends Control
## A column of cards that explain a skill and every effect it mentions.
## The hotbar shows all of it. The item card adds the effects of its skills.
const RpgStyle := preload("res://scripts/rpg_skin.gd")
const AbilityText := preload("res://scripts/ability_text.gd")
const WIDTH := 366.0
const PAD := 12.0
const ART := 34.0
const GAP := 6.0
const INK := Color("e6e1d9")
const GOLD := Color("f5cd89")
const FACTS := Color("a7c7df")
## What the column shows now, so that it is only built again after a change.
var shown = null

func _init() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	texture_filter = TEXTURE_FILTER_LINEAR_WITH_MIPMAPS

## `first` may hold title, facts, icon and text (as BBCode). The effects follow
## below it, or above it with `upward`, nearest first.
func present(first: Dictionary, effects: Array, catalog: Dictionary, upward := false) -> void:
	var next := [first,effects,upward]
	if shown == next:
		return
	shown = next.duplicate(true)
	for child in get_children():
		remove_child(child)
		child.queue_free()
	var cards: Array[Panel] = []
	if first:
		cards.append(_card(first,GOLD))
	for id in effects:
		var row: Dictionary = catalog[id] if catalog.has(id) else AbilityText.EXTRA[id]
		cards.append(_card({"title":row.name,"facts":"Effect","icon":row.get("icon",""),
				"text":AbilityText.format(id,catalog)},Color("8d6f45")))
	if upward:
		cards.reverse()
	var y := 0.0
	for card in cards:
		card.position.y = y
		y += card.size.y+GAP
	size = Vector2(WIDTH,maxf(0,y-GAP))

func _card(data: Dictionary, edge: Color) -> Panel:
	var card := Panel.new()
	card.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(card)
	var style := RpgStyle.box(Color("100c0a"),edge)
	style.shadow_color = Color(0,0,0,.6)
	style.shadow_size = 4
	card.add_theme_stylebox_override("panel",style)
	var left := PAD
	var art: String = data.get("icon","")
	if art:
		var icon := TextureRect.new()
		icon.mouse_filter = MOUSE_FILTER_IGNORE
		icon.texture = load("res://assets/ui/abilities/"+art)
		icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		icon.position = Vector2(PAD,PAD)
		icon.size = Vector2.ONE*ART
		card.add_child(icon)
		left += ART+10
	var y := _line(card,data.title,Vector2(left,PAD-3),16,GOLD)
	if data.get("facts",""):
		y = _line(card,data.facts,Vector2(left,y),13,FACTS)
	if art:
		y = maxf(y,PAD+ART)
	if data.get("text",""):
		var body := AbilityText.label(WIDTH-PAD*2)
		body.add_theme_color_override("default_color",INK)
		card.add_child(body)
		body.position = Vector2(PAD,y+5)
		body.text = data.text
		y += 5+body.get_content_height()
	card.size = Vector2(WIDTH,y+PAD-2)
	return card

func _line(card: Panel, value: String, at: Vector2, points: int, color: Color) -> float:
	var label := Label.new()
	label.mouse_filter = MOUSE_FILTER_IGNORE
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.add_theme_font_size_override("font_size",points)
	label.add_theme_color_override("font_color",color)
	label.add_theme_constant_override("line_spacing",0)
	card.add_child(label)
	label.text = value
	var width := WIDTH-at.x-PAD
	var font := label.get_theme_font("font")
	var height := font.get_multiline_string_size(value,HORIZONTAL_ALIGNMENT_LEFT,width,points).y
	label.position = at
	label.size = Vector2(width,height)
	return at.y+height
