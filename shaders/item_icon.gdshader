shader_type canvas_item;
render_mode unshaded;
#include "res://shaders/item_effect.gdshaderinc"
uniform bool preview_gray = false;
varying float opacity;
void vertex() { opacity = COLOR.a; }
void fragment() {
	COLOR = item_art(texture(TEXTURE,item_uv(UV)),UV);
	if (preview_gray) COLOR.rgb = vec3(dot(COLOR.rgb, vec3(0.299, 0.587, 0.114)));
	COLOR.a *= opacity;
}
