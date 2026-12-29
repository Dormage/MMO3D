shader_type spatial;
render_mode unshaded, fog_disabled, shadows_disabled, cull_disabled, depth_draw_never;

#include "res://shaders/depth_compat.gdshaderinc"

uniform sampler2D foreground_depth : hint_depth_texture, filter_nearest, repeat_disable;
uniform sampler2D revealed : source_color, filter_linear, repeat_disable;
uniform vec2 center;
uniform vec2 extent;
uniform float cut_depth;

void vertex() {
	vec2 uv = center + (UV - 0.5) * extent;
	POSITION = vec4(uv*2.0-1.0, 1.0, 1.0);
}

void fragment() {
	float depth = texture(foreground_depth, SCREEN_UV).r;
	vec4 view = INV_PROJECTION_MATRIX * vec4(depth_to_ndc(SCREEN_UV, depth), 1.0);
	float ahead = cut_depth + view.z / view.w;
	// Blend once regardless of how many roofs, leaves or walls overlap.
	float radius = length(UV*2.0-1.0);
	float reveal = 1.0 - smoothstep(.50, 1.0, radius);
	ALBEDO = texture(revealed,UV).rgb;
	ALPHA = .97 * reveal * smoothstep(.0,.32,ahead);
}
