extends RefCounted

static var templates := {}
static var token := RegEx.new()
## Effects that skill texts mention but the ability list does not have.
const EXTRA := {
	"extended_reach":{"name":"Extended Reach","icon":"skills_percise_thrust.png",
		"description":"The farther away the target, the harder the hit: half damage up close, double damage at full range."}
}
const MOST := 6

## Effect names in the ability list, to find them in plain descriptions.
static var names := {}
static var name_token := RegEx.new()
static var plain := RegEx.new()

## The marked up text of a skill or effect. The ability list is the newest, so
## a template that says something else than the description there is ignored.
static func _source(key: String, catalog: Dictionary) -> String:
	if templates.is_empty():
		templates = JSON.parse_string(FileAccess.get_file_as_string("res://data/item_lore.json")).templates
		token.compile("\\[\\[([^|]+)\\|([^]]+)\\]\\]")
		plain.compile("(?i)\\b(lowers|ignores?|by) (\\[\\[[^|]+\\|)?-(?=\\d)")
	var description: String = catalog.get(key,EXTRA.get(key,{})).get("description","")
	var source: String = templates.get(key,"")
	if source.is_empty() or token.sub(source,"$2",true).strip_edges() != description.strip_edges():
		source = _marked(key,description,catalog)
	# "Lowers -3 defense" means "Lowers 3 defense".
	return plain.sub(source,"$1 $2",true).replace("moveSpeed","move speed")

static func _marked(key: String, description: String, catalog: Dictionary) -> String:
	if names.is_empty():
		var tiered := RegEx.create_from_string("_t\\d+$")
		for id: String in catalog:
			var label: String = catalog[id].get("name","")
			if label and not tiered.search(id) and not names.has(label) and catalog[id].get("icon",""):
				names[label] = id
		var labels := names.keys()
		labels.sort_custom(func(a,b): return a.length() > b.length())
		name_token.compile("\\b("+"|".join(labels)+")\\b")
	var result := ""
	var start := 0
	for part in name_token.search_all(description):
		var id: String = names[part.get_string()]
		if id == key:
			continue
		result += description.substr(start,part.get_start()-start)+"[[effect:%s|%s]]"%[id,part.get_string()]
		start = part.get_end()
	return result+description.substr(start)

## Every effect these skills mention, then the ones those effects mention.
static func references(keys: Array, catalog: Dictionary) -> Array:
	var found := []
	var queue := keys.duplicate()
	while queue and found.size() < MOST:
		var source := _source(queue.pop_front(),catalog)
		for part in token.search_all(source):
			var fields := part.get_string(1).split(":")
			if fields[0] not in ["effect","skill"] or fields.size() < 2:
				continue
			var id := fields[1]
			if (catalog.has(id) or EXTRA.has(id)) and id not in keys and id not in found and found.size() < MOST:
				found.append(id)
				queue.append(id)
	return found

## Power, range, cast time and cooldown in one line.
static func facts(row: Dictionary, basic: bool) -> String:
	var parts := PackedStringArray()
	if row.get("base_power",0)>0:
		parts.append("%d power"%row.base_power)
	if row.get("trigger_range",0)>0:
		parts.append("%d m range"%row.trigger_range)
	var duration := int(row.get("cast_time_ms",0))+int(row.get("execution_time_ms",0))
	if duration>0 and basic:
		parts.append(_seconds(duration)+" attack")
	elif row.get("cast_time_ms",0)>0:
		parts.append(_seconds(row.cast_time_ms)+" cast")
	if row.get("cooldown_ms",0)>0:
		parts.append(_seconds(row.cooldown_ms)+" cooldown")
	# Lines break between the parts, never inside one.
	for i in parts.size():
		parts[i] = parts[i].replace(" ","\u00a0")
	return "  ·  ".join(parts)

static func _seconds(ms: float) -> String:
	return String.num(ms*.001,2).trim_suffix(".0")+" s"

static func format(key: String, catalog: Dictionary) -> String:
	var source := _source(key,catalog)
	var result := ""
	var start := 0
	for part in token.search_all(source):
		result += source.substr(start,part.get_start()-start)
		var fields := part.get_string(1).split(":")
		var color := {"duration":"97d5ff","stacks":"bde492","stat":"ffb787"}.get(fields[0],"f6cf79") as String
		if fields[0] in ["effect","skill"] and fields.size()>1:
			var icon: String = catalog.get(fields[1],EXTRA.get(fields[1],{})).get("icon","")
			if icon:
				result += "[img=19x19]res://assets/ui/abilities/"+icon+"[/img] "
		result += "[color=#"+color+"]"+part.get_string(2)+"[/color]"
		start = part.get_end()
	return result+source.substr(start)

static func label(width: float) -> RichTextLabel:
	var view := RichTextLabel.new()
	view.mouse_filter = Control.MOUSE_FILTER_IGNORE
	view.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	view.bbcode_enabled = true
	view.scroll_active = false
	view.fit_content = true
	view.custom_minimum_size.x = width
	view.size.x = width
	view.add_theme_font_size_override("normal_font_size",15)
	return view
