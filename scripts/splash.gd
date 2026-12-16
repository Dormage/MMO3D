extends CanvasLayer
# Also runs in a temporary empty project before the main import cache exists.
var bar := ColorRect.new()
var magic := ShaderMaterial.new()
var progress := 0.0
var caption := Label.new()
var tray := VBoxContainer.new()
var progress_file := ""

func _ready() -> void:
	layer = 120
	process_mode = Node.PROCESS_MODE_ALWAYS
	# Avoid letterboxing the splash on ultrawide and tall windows.
	var window := get_window()
	var previous := window.content_scale_aspect
	window.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_EXPAND
	tree_exiting.connect(func(): window.content_scale_aspect = previous, CONNECT_ONE_SHOT)
	var art := TextureRect.new()
	add_child(art)
	art.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	var args := OS.get_cmdline_user_args()
	if args.size() >= 3 and args[0] == "--import-display":
		art.texture = ImageTexture.create_from_image(Image.load_from_file(args[1]))
		progress_file = args[2]
		# The standalone cache viewer has neither GameAudio nor imported resources.
		if args.size() >= 4 and FileAccess.file_exists(args[3]):
			var track := AudioStreamMP3.load_from_file(args[3])
			if track:
				track.loop = true
				var music := AudioStreamPlayer.new()
				add_child(music)
				music.stream = track
				music.volume_db = -15.0
				music.play()
	else:
		art.texture = load("res://assets/ui/splash.jpg")
		set_process(false)
	art.add_child(tray)
	# Pin both vertical anchors to the bottom. Let the container grow upward
	# with the caption and reserve equal margins in the live viewport.
	tray.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
	tray.grow_vertical = Control.GROW_DIRECTION_BEGIN
	tray.set_anchor_and_offset(SIDE_LEFT, .05, 0)
	tray.set_anchor_and_offset(SIDE_RIGHT, .95, 0)
	tray.offset_bottom = -18
	tray.offset_top = -18
	tray.add_theme_constant_override("separation", 0)
	caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	tray.add_child(caption)
	caption.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	caption.add_theme_color_override("font_color", Color("ffe4ac"))
	caption.add_theme_constant_override("outline_size", 6)
	caption.add_theme_font_size_override("font_size", 21)
	tray.add_child(bar)
	bar.custom_minimum_size.y = 56
	magic.shader = preload("res://shaders/loading_magic.gdshader")
	bar.material = magic
	bar.resized.connect(func(): magic.set_shader_parameter("bar_size", bar.size))
	update_stage("Preparing game assets…", 0)

func update_stage(title: String, percent: float) -> void:
	caption.text = title
	progress = clampf(percent, 0.0, 100.0)
	magic.set_shader_parameter("fill", progress / 100.0)

func _process(_delta: float) -> void:
	if not FileAccess.file_exists(progress_file):
		get_tree().quit()
		return
	var value := maxi(int(progress), FileAccess.get_file_as_string(progress_file).to_int())
	update_stage("Building asset cache   ·   %d%%" % value, value)
