shader_type spatial;
render_mode unshaded, cull_front, depth_draw_never, fog_disabled;

uniform vec4 tint : source_color = vec4(0.92, 0.38, 0.33, 1.0);
uniform float width = 0.018;

void vertex() {
	VERTEX += NORMAL * width;
}

void fragment() {
	ALBEDO = tint.rgb;
}
