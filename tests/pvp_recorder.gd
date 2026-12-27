extends RefCounted
## Real time, including stalls. MovieWriter's fixed clock would desync a live server.
var folder: String
var audio := AudioEffectCapture.new()
var pcm: FileAccess
var timeline: FileAccess
var window: Window
var frames := 0

func start(game, slot: int, path: String) -> void:
	folder = path
	window = game.get_window()
	game.cam_dist = [6.1,6.1,8.6][slot]
	game.camera.h_offset = [.5,-.5,-3.3][slot]
	game.player.network.chat._collapse(true)
	pcm = FileAccess.open(folder+"/effects.f32",FileAccess.WRITE)
	timeline = FileAccess.open(folder+"/frames.txt",FileAccess.WRITE)
	timeline.store_line(str(int(AudioServer.get_mix_rate())))
	audio.buffer_length = 2.
	AudioServer.add_bus_effect(AudioServer.get_bus_index("Effects"),audio)
	RenderingServer.frame_post_draw.connect(capture)

func capture() -> void:
	var timestamp := roundi(Time.get_unix_time_from_system()*1000000.)
	var count := audio.get_frames_available()
	if count:
		pcm.store_buffer(audio.get_buffer(count).to_byte_array())
	timeline.store_line("%d %d" % [timestamp,pcm.get_position()/8])
	var image := window.get_texture().get_image()
	if image.save_jpg(folder+"/%05d.jpg"%frames,.95) != OK:
		push_error("Cannot write duel frame")
	frames += 1

func finish() -> void:
	RenderingServer.frame_post_draw.disconnect(capture)
	var bus := AudioServer.get_bus_index("Effects")
	AudioServer.remove_bus_effect(bus,AudioServer.get_bus_effect_count(bus)-1)
	pcm.close()
	timeline.close()
	print("CAPTURE ",frames," frames, dropped samples ",audio.get_discarded_frames())
	assert(audio.get_discarded_frames()==0)
