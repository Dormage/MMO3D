extends Control
signal dismissed
const RpgStyle := preload("res://scripts/rpg_skin.gd")
const Handle := preload("res://scripts/window_handle.gd")
var shade := ColorRect.new()
var window := Panel.new()
var heading := Handle.new()
var close := Button.new()

func _ready() -> void:
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_STOP
	shade.color = Color("11080448")
	shade.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(shade)
	shade.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	add_child(window)
	RpgStyle.frame(window)
	window.add_child(heading)
	heading.attach(window,_position_key())
	window.add_child(close)
	close.text = "×"
	close.tooltip_text = "Close  ·  Esc"
	close.size = Vector2(30,30)
	RpgStyle.gild(close)
	close.pressed.connect(cancel)
	resized.connect(_layout)
	visibility_changed.connect(_modal_changed)
	hide()

func _position_key() -> String:
	var key: String = get_script().resource_path.get_file().get_basename()
	if key in ["town_menu","quest_dialog"]:
		return "npc_dialog"
	if key == "rpg_dialog" and get_parent().get_script():
		return get_parent().get_script().resource_path.get_file().get_basename()+"_dialog"
	return key

func _layout() -> void:
	pass

## Whether a window is open. Typing in chat blocks game keys too, but is no window.
static func window_open(tree: SceneTree) -> bool:
	return tree.get_nodes_in_group("rpg_modal").any(func(node: Node) -> bool: return not node.is_in_group("chat_entry"))

## Keys belong to the chat while someone types there, whatever window is open.
func _chatting() -> bool:
	var focused := get_viewport().gui_get_focus_owner()
	return focused != null and focused.is_in_group("chat_entry")

func _modal_changed() -> void:
	if is_visible_in_tree():
		add_to_group("rpg_modal")
		var focused := get_viewport().gui_get_focus_owner()
		if focused and not focused.is_in_group("chat_entry"):
			focused.release_focus()
	elif is_in_group("rpg_modal"):
		remove_from_group("rpg_modal")

func _center() -> void:
	heading.place(size,(size-window.size*window.scale)*.5)

func cancel() -> void:
	hide()
	dismissed.emit()

