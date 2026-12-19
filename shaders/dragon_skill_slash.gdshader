shader_type spatial;
// A tapered crescent blade for claw swipes and wing gusts.  Unlike a full
// weapon-arc ring this samples a 135-degree circle segment, so stacked hits
// read as cuts through the air instead of floating hoops.
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;

uniform vec3 tint : source_color;
uniform vec3 hot : source_color;
uniform float gain = 1.0;
uniform float phase = 0.0;
uniform float style = 0.0;

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float angle = atan(p.y, p.x);
	float t = clamp((angle + 1.18) / 2.36, 0.0, 1.0);
	float inside = smoothstep(0.0, 0.035, t) * (1.0 - smoothstep(0.965, 1.0, t));
	float radius = mix(0.88, 0.93, style);
	float width = mix(0.062, 0.155, style) * pow(max(sin(PI * t), 0.0001), 0.72);
	float wobble = style * 0.028 * sin(t * 17.0 + phase * 5.0);
	float d = abs(r - radius - wobble);
	float body = 1.0 - smoothstep(width * 0.42, width, d);
	float core = 1.0 - smoothstep(0.0, width * 0.26, d);
	float echo_d = abs(r - radius + width * 1.35);
	float echo = (1.0 - smoothstep(0.0, width * 0.30, echo_d)) * 0.42 * (1.0 - smoothstep(0.2, 0.85, t));
	// Comb-like feathers along the trailing edge of a wing gust.
	float feather_mask = step(0.5, style) * pow(abs(sin(t * 44.0 + phase * 9.0)), 9.0);
	float feathers = feather_mask * body * 0.42 * t;
	float alpha = (body * 0.50 + core * 0.82 + echo + feathers) * inside * gain;
	vec3 color = mix(tint * 1.22, hot * 1.40, clamp(core + echo * 0.45, 0.0, 1.0));
	ALBEDO = color;
	ALPHA = clamp(alpha, 0.0, 1.0);
}
