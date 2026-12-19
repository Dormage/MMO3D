shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

// Shallow ground mist.  Like the other authored maps in this project it is a
// stack of animated surfaces rather than an expensive volumetric fog volume:
// low overdraw, no lighting cost, soft edges and camera-distance fades.

uniform sampler2D vapor : repeat_enable, filter_linear_mipmap;
uniform vec4 tint : source_color = vec4(0.32, 0.31, 0.48, 1.0);
uniform float opacity = 0.20;
uniform float drift = 0.015;
uniform float near_fade_start = 3.0;
uniform float near_fade_end = 8.0;
uniform float far_fade_start = 46.0;
uniform float far_fade_end = 78.0;

varying vec3 world_pos;

void vertex() {
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	VERTEX.y += 0.10 * sin(wp.x * 0.27 + TIME * 0.21)
		+ 0.07 * cos(wp.z * 0.33 - TIME * 0.17);
	world_pos = wp;
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float edge = 1.0 - smoothstep(0.62, 1.0, r);
	vec2 uv = world_pos.xz * 0.060 - vec2(TIME * drift, TIME * drift * 0.63);
	float n1 = texture(vapor, uv).r;
	float n2 = texture(vapor, uv * 1.73 + vec2(TIME * 0.006, -TIME * 0.004)).g;
	float body = smoothstep(0.18, 0.78, mix(n1, n2, 0.38));
	float dist = length(CAMERA_POSITION_WORLD - world_pos);
	float near = smoothstep(near_fade_start, near_fade_end, dist);
	float far = 1.0 - smoothstep(far_fade_start, far_fade_end, dist);
	ALBEDO = tint.rgb;
	ALPHA = clamp(opacity * edge * body * near * far, 0.0, 1.0);
}
