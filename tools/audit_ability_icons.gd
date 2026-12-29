extends SceneTree
## Run after importing the game with godot --headless --path . --script tools/audit_ability_icons.gd
const DIR := "res://assets/ui/abilities/"
const AbilityText := preload("res://scripts/ability_text.gd")
var errors := 0

func check(ok: bool, message: String) -> void:
	if not ok:
		push_error(message)
		errors += 1

func _initialize() -> void:
	var book: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/abilities.json"))
	var equipment: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/equipment.json"))
	for item in equipment.values():
		if item.slot in ["neck", "ring"]:
			continue
		for tier in item.tiers.values():
			for action in ["attack", "skill"]:
				if tier.has(action):
					check(book.has(tier[action]), "Missing action " + tier[action])
	var artwork := {}
	var hashes := {}
	var references := 0
	var tokens := RegEx.new()
	tokens.compile("\\[\\[(?:skill|effect):")
	for key in book:
		var file: String = book[key].get("icon", "")
		check(not file.is_empty(), "Missing icon for " + key)
		var formatted := AbilityText.format(key, book)
		var expected := tokens.search_all(AbilityText._source(key, book)).size()
		check(formatted.count("[img=") == expected, "Missing inline icon in " + key)
		references += expected
		if file.is_empty() or artwork.has(file):
			continue
		artwork[file] = true
		var path := DIR + file
		var texture := load(path) as Texture2D
		check(texture != null, "Missing texture " + path)
		if texture == null:
			continue
		var pixels := texture.get_image()
		check(pixels.get_size() == Vector2i(512, 512), "Unexpected dimensions for " + file)
		check(pixels.has_mipmaps(), "Missing mipmaps for " + file)
		check(pixels.detect_alpha() != Image.ALPHA_NONE and pixels.get_used_rect().has_area(), "Invalid alpha for " + file)
		var hash := FileAccess.get_sha256(path)
		check(not hashes.has(hash), "Duplicate image in " + file)
		hashes[hash] = file
	for file in DirAccess.get_files_at(DIR):
		if file.ends_with(".png"):
			check(artwork.has(file), "Unused icon " + file)
	print("%d definitions, %d images, %d inline references, %d errors" % [book.size(), artwork.size(), references, errors])
	quit(1 if errors else 0)
