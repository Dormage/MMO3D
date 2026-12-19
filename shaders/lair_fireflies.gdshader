shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

// One MultiMesh per colour family.  Fireflies drift on independent Lissajous
// paths and blink slowly; the CPU never touches them after setup.  They are
// emissive billboards only, so they animate the room's light perception
// without spending an OmniLight slot (the lair is already at the 8-light cap).

uniform vec4 tint : source_color = vec4(1.0, 0.83, 0.36, 1.0);
uniform float size = 0.085;
uniform float swirl = 0.85;
uniform float bob = 0.55;
uniform float speed = 0.32;
uniform float alpha = 0.90;
uniform float brightness = 2.2;
uniform float near_fade_start = 1.2;
uniform float near_fade_end = 3.8;
uniform float far_fade_start = 30.0;
uniform float far_fade_end = 52.0;

varying float fade;
varying float twinkle;

void vertex() {
	vec3 seed = INSTANCE_CUSTOM.xyz;
	float t = TIME * (speed * (0.60 + seed.y * 0.80)) + seed.x * 18.0;
	vec3 offset = vec3(
		sin(t + seed.z * 5.2) * swirl + sin(t * 1.7 + seed.x * 8.0) * swirl * 0.28,
		sin(t * 1.3 + seed.z * 8.0) * bob + sin(t * 2.4 + seed.y * 5.0) * bob * 0.22,
		cos(t * 0.83 + seed.y * 6.0) * swirl + cos(t * 1.55 + seed.z * 4.0) * swirl * 0.26);
	vec3 base = MODEL_MATRIX[3].xyz + offset;
	vec4 center = VIEW_MATRIX * vec4(base, 1.0);
	float dist = length(center.xyz);
	fade = smoothstep(near_fade_start, near_fade_end, dist)
		* (1.0 - smoothstep(far_fade_start, far_fade_end, dist));
	float blink = 0.5 + 0.5 * sin(t * 1.9 + seed.x * 12.0 + seed.z * 23.0);
	twinkle = 0.26 + 0.74 * blink * blink;
	POSITION = PROJECTION_MATRIX * (center + vec4(VERTEX.xy * size * (0.72 + seed.z * 0.56), 0.0, 0.0));
}

void fragment() {
	vec2 p = abs(UV - 0.5) * 2.0;
	float r = length(p);
	float core = pow(max(0.0, 1.0 - r), 3.4);
	float halo = pow(max(0.0, 1.0 - r), 1.35) * 0.22;
	ALBEDO = tint.rgb * brightness;
	ALPHA = clamp(fade * twinkle * alpha * (core + halo), 0.0, 1.0);
}
