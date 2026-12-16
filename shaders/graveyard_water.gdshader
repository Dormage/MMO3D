shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
#include "res://shaders/depth_compat.gdshaderinc"
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
uniform sampler2D vapor : filter_linear_mipmap, repeat_enable;
uniform vec4 water_color : source_color;
uniform vec4 water_glow_color : source_color;
uniform float water_glow_strength;
uniform float water_bubble_strength;
uniform float water_bubble_scale;
uniform float water_bubble_density;
uniform float water_bubble_speed;
varying vec3 w;

void vertex() {
	w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

// Keep each expanding ring inside its cell so no neighbour sampling is needed.
float bubbles(vec2 pos) {
	vec2 cell = pos / max(water_bubble_scale, 0.1);
	vec3 seed = fract(floor(cell).xyx * vec3(0.1031, 0.1030, 0.0973));
	seed += dot(seed, seed.yzx + 33.33);
	seed = fract((seed.xxy + seed.yzz) * seed.zyx);
	float phase = fract(TIME * water_bubble_speed * (0.8 + seed.x * 0.5) + seed.y);
	float d = length(fract(cell) - mix(vec2(0.26), vec2(0.74), seed.xy));
	float radius = 0.018 + 0.048 * phase + 0.15 * smoothstep(0.68, 1.0, phase);
	float aa = max(fwidth(d), 0.006);
	float ring = 1.0 - smoothstep(0.006, 0.012 + aa, abs(d - radius));
	float dome = (1.0 - smoothstep(0.0, radius, d)) * (1.0 - smoothstep(0.62, 0.72, phase));
	return (ring + dome) * step(seed.z, water_bubble_density)
			* smoothstep(0.0, 0.2, phase) * (1.0 - smoothstep(0.72, 1.0, phase));
}

void fragment() {
	vec4 view = INV_PROJECTION_MATRIX * vec4(depth_to_ndc(SCREEN_UV, texture(depth_tex, SCREEN_UV).r), 1.0);
	float depth = max(0.0, VERTEX.z - view.z / view.w);
	float v = texture(vapor, w.xz * 0.06 + TIME * vec2(0.007, -0.009)).r;
	float r = texture(vapor, w.zx * 0.16 - TIME * 0.012).r;
	float band = depth + 0.23 * (v - 0.45);
	float shallows = 1.0 - smoothstep(0.0, 1.35, band);
	float rim = 1.0 - smoothstep(0.015, 0.12, abs(band - 0.08));
	float swirls = smoothstep(0.30, 0.83, v * 0.62 + r * 0.38);
	float foam = water_bubble_strength * bubbles(w.xz);
	// Unshaded colour stays luminous under the Graveyard's low exposure.
	vec3 glow = water_glow_color.rgb * water_glow_strength;
	ALBEDO = water_color.rgb * (0.52 + v) + glow * (0.15 + 0.68 * swirls + 0.52 * shallows)
			+ (glow + vec3(0.2, 0.24, 0.05)) * (0.74 * rim + 0.94 * foam);
	ALPHA = 0.92;
}
