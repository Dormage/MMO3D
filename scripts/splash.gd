extends CanvasLayer
# Also runs in a temporary empty project before the main import cache exists.
var bar := ProgressBar.new()
var caption := Label.new()
var tray := VBoxContainer.new()
var progress_file := ""

func _ready() -> void:
	layer = 120
	process_mode = Node.PROCESS_MODE_ALWAYS
	var art := TextureRect.new()
	add_child(art)
	art.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	var args := OS.get_cmdline_user_args()
	if args.size() == 3 and args[0] == "--import-display":
		art.texture = ImageTexture.create_from_image(Image.load_from_file(args[1]))
		progress_file = args[2]
	else:
		art.texture = load("res://assets/ui/splash.jpg")
		set_process(false)
	art.add_child(tray)
	tray.set_anchor_and_offset(SIDE_LEFT, .26, 0)
	tray.set_anchor_and_offset(SIDE_RIGHT, .74, 0)
	tray.set_anchor_and_offset(SIDE_TOP, .86, 0)
	tray.add_child(caption)
	caption.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	caption.add_theme_color_override("font_color", Color("ffe4ac"))
	caption.add_theme_constant_override("outline_size", 6)
	caption.add_theme_font_size_override("font_size", 21)
	tray.add_child(bar)
	bar.show_percentage = false
	bar.custom_minimum_size.y = 16
	for key in ["background", "fill"]:
		var style := StyleBoxFlat.new()
		style.bg_color = Color("251221") if key == "background" else Color("f5b946")
		style.border_color = Color("ffd889")
		style.set_border_width_all(2)
		style.set_corner_radius_all(7)
		bar.add_theme_stylebox_override(key, style)
	update_stage("Preparing game assets…", 0)

func update_stage(title: String, percent: float) -> void:
	caption.text = title
	bar.value = percent

func _process(_delta: float) -> void:
	if not FileAccess.file_exists(progress_file):
		get_tree().quit()
		return
	var value := maxi(int(bar.value), FileAccess.get_file_as_string(progress_file).to_int())
	update_stage("Building asset cache   ·   %d%%" % value, value)
