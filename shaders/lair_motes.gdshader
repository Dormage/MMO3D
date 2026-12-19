shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

// GPU-animated motes, sparkles and coin glints.  One MultiMesh per field, one
// draw call; the vertex shader does the slow drift and the billboard so the
// CPU is never touched after set-up.  style 0 = soft dust, style 1 = glint.

uniform vec4 tint : source_color = vec4(0.72, 0.74, 1.0, 1.0);
uniform float style = 0.0;
uniform float size = 0.08;
uniform float radius = 1.2;
uniform float rise = 5.0;
uniform float speed = 0.075;
uniform float alpha = 0.75;
uniform float brightness = 1.15;
uniform float near_fade_start = 1.4;
uniform float near_fade_end = 4.5;
uniform float far_fade_start = 34.0;
uniform float far_fade_end = 58.0;

varying float fade;
varying float twinkle;

void vertex() {
	vec3 seed = INSTANCE_CUSTOM.xyz;
	float t = TIME * (speed * (0.62 + seed.y * 0.76)) + seed.x;
	float h = fract(t);
	float phase = t * 6.2831853 + seed.z * 11.0;
	vec3 offset = vec3(cos(phase) * radius, h * rise, sin(phase) * radius);
	vec3 base = MODEL_MATRIX[3].xyz + offset;
	vec4 center = VIEW_MATRIX * vec4(base, 1.0);
	float dist = length(center.xyz);
	float near = smoothstep(near_fade_start, near_fade_end, dist);
	float far = 1.0 - smoothstep(far_fade_start, far_fade_end, dist);
	fade = sin(h * 3.14159265) * near * far;
	twinkle = 0.70 + 0.30 * sin(TIME * 1.65 + seed.z * 17.0 + seed.x * 9.0);
	POSITION = PROJECTION_MATRIX * (center + vec4(VERTEX.xy * size * (0.68 + seed.z * 0.64), 0.0, 0.0));
}

void fragment() {
	vec2 p = abs(UV - 0.5) * 2.0;
	float r = length(p);
	float soft = pow(max(0.0, 1.0 - r), 2.15);
	float cross = max(0.0, 1.0 - p.x * 7.0) * max(0.0, 1.0 - p.y * 1.15)
		+ max(0.0, 1.0 - p.y * 7.0) * max(0.0, 1.0 - p.x * 1.15);
	float shape = mix(soft, max(soft * 0.48, cross), style);
	ALBEDO = tint.rgb * brightness;
	ALPHA = clamp(fade * twinkle * alpha * shape, 0.0, 1.0);
}
