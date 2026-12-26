extends Node
## One photographic setup for the whole party. Only render on appearance changes.
const Portrait := preload("res://scripts/hero_portrait.gd")
var studio: Portrait
var photos := {}
var pending := {}
var busy := false

func get_photo(title: String, actor: Node) -> Texture2D:
	var previous: Dictionary = photos.get(title,{})
	# Keep the last known face when a party member leaves replication range.
	if actor and "look" in actor and "equipment" in actor and not pending.has(title):
		if previous.get("look") != actor.look or previous.get("gear") != actor.equipment:
			pending[title] = {"look":actor.look,"gear":actor.equipment.duplicate(true)}
			if not busy:
				busy = true
				_capture.call_deferred()
	return previous.get("texture")

func _capture() -> void:
	while not pending.is_empty():
		var title: String = pending.keys()[0]
		var look: int = pending[title].look
		var gear: Dictionary = pending[title].gear
		if not studio:
			studio = Portrait.new()
			add_child(studio)
			studio.hide()
			studio.build()
			studio.preview.size = Vector2i(160,160)
			studio.mannequin.rotation.y = .24
			studio.focus_face(true)
		studio.preview.process_mode = PROCESS_MODE_INHERIT
		studio.mannequin.set_look(look)
		studio.mannequin.apply_inventory(gear)
		# Allow bone attachments to settle before photographing the idle pose.
		studio.preview.render_target_update_mode = SubViewport.UPDATE_DISABLED
		await get_tree().process_frame
		studio.preview.render_target_update_mode = SubViewport.UPDATE_ONCE
		await RenderingServer.frame_post_draw
		studio.preview.process_mode = PROCESS_MODE_DISABLED
		pending.erase(title)
		var image := studio.preview.get_texture().get_image()
		if image == null or image.is_empty():
			continue
		if photos.size() >= 16 and not photos.has(title):
			photos.erase(photos.keys()[0])
		photos[title] = {"look":look,"gear":gear,"texture":ImageTexture.create_from_image(image)}
	busy = false
