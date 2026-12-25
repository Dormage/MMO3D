shader_type canvas_item;
render_mode unshaded;
uniform int state; // free, occupied, locked
uniform bool selected;
uniform bool hovered;
uniform vec4 tint : source_color;
#include "res://shaders/item_rim.gdshaderinc"
uniform bool preview_gray = false;
varying float opacity;
void vertex() { opacity = COLOR.a; }
void fragment() {
	COLOR = item_frame(texture(TEXTURE,UV),UV,tint.rgb,state,hovered || selected);
	if (preview_gray) COLOR.rgb = vec3(dot(COLOR.rgb, vec3(0.299, 0.587, 0.114)));
	COLOR.a *= opacity;
}
