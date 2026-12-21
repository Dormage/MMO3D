shader_type spatial;
render_mode unshaded, fog_disabled, shadows_disabled, cull_disabled, depth_draw_never;

#include "res://shaders/depth_compat.gdshaderinc"

uniform sampler2D foreground_depth : hint_depth_texture, filter_nearest, repeat_disable;
uniform sampler2D revealed : source_color, filter_linear, repeat_disable;
uniform vec2 center;
uniform vec2 extent;
uniform float cut_depth;
uniform float strength;
uniform bool wide;

void vertex() {
	if (wide) {
		POSITION = PROJECTION_MATRIX * MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	} else {
		vec2 uv = center + (UV - 0.5) * extent;
		POSITION = vec4(uv*2.0-1.0, 1.0, 1.0);
	}
}

void fragment() {
	float depth = texture(foreground_depth, SCREEN_UV).r;
	vec4 view = INV_PROJECTION_MATRIX * vec4(depth_to_ndc(SCREEN_UV, depth), 1.0);
	float ahead = cut_depth + view.z / view.w;
	float radius = length(UV*2.0-1.0);
	float mask = (1.0-smoothstep(.43,.98,radius))*smoothstep(.0,.48,ahead);
	if (wide) {
		mask = smoothstep(-.05,.05,ahead);
	}
	ALBEDO = texture(revealed,wide ? SCREEN_UV : UV).rgb;
	ALPHA = strength * mask;
}
