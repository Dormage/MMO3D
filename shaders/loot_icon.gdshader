shader_type spatial;
render_mode unshaded, cull_disabled;
#include "res://shaders/item_effect.gdshaderinc"
#include "res://shaders/item_rim.gdshaderinc"
uniform sampler2D art : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D frame : source_color, filter_linear_mipmap, repeat_disable;
void vertex() {
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0],INV_VIEW_MATRIX[1],INV_VIEW_MATRIX[2],MODEL_MATRIX[3]);
}
void fragment() {
	// Match the 4% inset on each side of the inventory art.
	vec2 coords = (UV - .5) / .92 + .5;
	vec4 icon = item_art(texture(art,item_uv(coords)),coords);
	vec4 backing = item_frame(texture(frame,UV),UV,tint.rgb,1,false);
	ALBEDO = mix(backing.rgb,icon.rgb,icon.a);
	ALPHA = icon.a + backing.a*(1.-icon.a);
}
