shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

// Fake volumetric key-light shaft.  Several crossed cards make the beam read
// from every camera angle; soft edges, dust noise and a near-camera fade hide
// the card boundaries.  The real SpotLight3D still does the lighting.

uniform sampler2D vapor : repeat_enable, filter_linear_mipmap;
uniform vec4 tint : source_color = vec4(0.55, 0.53, 0.90, 1.0);
uniform float opacity = 0.085;
uniform float near_fade_start = 2.5;
uniform float near_fade_end = 8.0;
uniform float far_fade_start = 42.0;
uniform float far_fade_end = 72.0;

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float side = 1.0 - smoothstep(0.42, 1.0, abs(UV.x * 2.0 - 1.0));
	float vertical = smoothstep(0.01, 0.18, UV.y)
		* (1.0 - smoothstep(0.72, 1.0, UV.y));
	vec2 uv = vec2(world_pos.x * 0.045 + world_pos.z * 0.035,
		world_pos.y * 0.050 - TIME * 0.014);
	float n1 = texture(vapor, uv).r;
	float n2 = texture(vapor, uv * 2.3 + vec2(TIME * 0.011, 0.0)).g;
	float dust = 0.36 + 0.64 * smoothstep(0.16, 0.78, mix(n1, n2, 0.42));
	float dist = length(CAMERA_POSITION_WORLD - world_pos);
	float near = smoothstep(near_fade_start, near_fade_end, dist);
	float far = 1.0 - smoothstep(far_fade_start, far_fade_end, dist);
	ALBEDO = tint.rgb;
	ALPHA = clamp(opacity * side * vertical * dust * near * far, 0.0, 1.0);
}
