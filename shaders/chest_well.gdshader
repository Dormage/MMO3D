shader_type spatial;
render_mode unshaded, depth_draw_never, cull_disabled, shadows_disabled;
// The glow inside the chest: a slow whirl of light over the lining.
uniform vec4 tint : source_color;
uniform float open = 0.0;
uniform float rank = 1.0;

void fragment() {
	vec2 p = (UV * 2.0 - 1.0) * vec2(1.35, 1.0);
	float r = length(p);
	float a = atan(p.y, p.x);
	float swirl = 0.5 + 0.5 * sin(a * 3.0 + 7.0 * r - TIME * (1.4 + 0.4 * rank));
	float fine = 0.5 + 0.5 * sin(a * 5.0 - 11.0 * r + TIME * 2.3);
	float core = exp(-2.6 * r * r);
	float light = core * 1.15 + (swirl * 0.42 + fine * 0.22) * (0.3 + 0.12 * rank) * smoothstep(1.7, 0.1, r);
	vec2 border = smoothstep(vec2(1.0), vec2(0.72), abs(UV * 2.0 - 1.0));
	ALBEDO = mix(tint.rgb * (0.35 + light), vec3(1.0, 0.95, 0.82), clamp(core * 0.85 * (0.45 + 0.1 * rank), 0.0, 0.9));
	ALPHA = clamp((0.35 + light) * border.x * border.y * open, 0.0, 1.0);
}
