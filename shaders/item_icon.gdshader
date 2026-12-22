shader_type canvas_item;
render_mode unshaded;
#include "res://shaders/item_effect.gdshaderinc"
varying float opacity;
void vertex() { opacity = COLOR.a; }
void fragment() {
	COLOR = item_art(texture(TEXTURE,item_uv(UV)),UV);
	COLOR.a *= opacity;
}
