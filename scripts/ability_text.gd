extends RefCounted

static var templates := {}
static var token := RegEx.new()

static func format(key: String, catalog: Dictionary) -> String:
	if templates.is_empty():
		templates = JSON.parse_string(FileAccess.get_file_as_string("res://data/item_lore.json")).templates
		token.compile("\\[\\[([^|]+)\\|([^]]+)\\]\\]")
	var source: String = templates.get(key,catalog[key].get("description",""))
	var result := ""
	var start := 0
	for part in token.search_all(source):
		result += source.substr(start,part.get_start()-start)
		var fields := part.get_string(1).split(":")
		var color := {"duration":"97d5ff","stacks":"bde492","stat":"ffb787"}.get(fields[0],"f6cf79") as String
		if fields[0] in ["effect","skill"] and fields.size()>1:
			var icon: String = catalog.get(fields[1],{}).get("icon","skills_percise_thrust.png" if fields[1]=="extended_reach" else "")
			if icon:
				result += "[img=19x19]res://assets/ui/abilities/"+icon+"[/img] "
		result += "[color=#"+color+"]"+part.get_string(2)+"[/color]"
		start = part.get_end()
	return result+source.substr(start)

static func label(width: float) -> RichTextLabel:
	var view := RichTextLabel.new()
	view.mouse_filter = Control.MOUSE_FILTER_IGNORE
	view.bbcode_enabled = true
	view.scroll_active = false
	view.fit_content = true
	view.custom_minimum_size.x = width
	view.size.x = width
	view.add_theme_font_size_override("normal_font_size",15)
	return view
