extends Button
## Shared dialogue choice. Keep the text, focus and icon layout native to Button.
const RpgStyle := preload("res://scripts/rpg_skin.gd")
var key_text := ""
var badge_width := 0.
var highlight: RpgStyle.ButtonGlow

func setup(key: String, has_icon: bool, compact: bool) -> void:
	key_text = key
	if not key.is_empty():
		badge_width = maxf(22.,get_theme_default_font().get_string_size(key,HORIZONTAL_ALIGNMENT_LEFT,-1,12).x+10.)
	alignment = HORIZONTAL_ALIGNMENT_LEFT
	autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	custom_minimum_size.y = 31 if compact else (38 if has_icon else 34)
	highlight = RpgStyle.gild(self,false,12. if key.is_empty() else 18.+badge_width,9. if has_icon else 26.)

func _draw() -> void:
	var glow := highlight.intensity()
	var gold := Color("907455") if disabled else Color("daa15e").lerp(Color("ffecab"),glow)
	var mid := floorf(size.y*.5)
	if not key_text.is_empty():
		var box := Rect2(9,mid-10,badge_width,20)
		draw_rect(box,Color("28130cf0"))
		draw_rect(box,Color(gold,.64),false,1.)
		var font := get_theme_default_font()
		var baseline := mid+roundf((font.get_ascent(12)-font.get_descent(12))*.5)
		draw_string(font,Vector2(box.position.x,baseline),key_text,HORIZONTAL_ALIGNMENT_CENTER,badge_width,12,gold)
	if not icon and not disabled:
		var tip := Vector2(size.x-14.+glow*3.,mid)
		draw_polyline(PackedVector2Array([tip+Vector2(-4,-5),tip,tip+Vector2(-4,5)]),gold,1.6,true)
