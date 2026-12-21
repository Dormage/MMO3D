shader_type canvas_item;
render_mode unshaded;
uniform int state; // free, occupied, locked
uniform bool selected;
uniform bool hovered;
uniform vec4 tint : source_color;
#include "res://shaders/item_rim.gdshaderinc"
varying float opacity;
void vertex() { opacity = COLOR.a; }
void fragment() {
	COLOR = item_frame(texture(TEXTURE,UV),UV,tint.rgb,state,hovered || selected);
	COLOR.a *= opacity;
}
