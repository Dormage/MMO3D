shader_type spatial;
// Additive glyph seal used by dragon skill wind-ups and ground shocks.  It is
// derived from the shared monster seal but keeps palette colour in the hot
// strokes instead of clipping the whole glyph to white.
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;

uniform vec3 tone : source_color;
uniform vec3 hot : source_color;
uniform float phase = 0.5;
uniform float lobes = 5.0;
uniform float intensity = 1.35;

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float a = atan(p.y, p.x + 0.00001);
	float wave = max(phase - 1.0, 0.0);
	float petal = abs(cos((a + phase * 0.85) * lobes * 0.5));
	float line = 1.0 - smoothstep(0.008, 0.045, abs(r - 0.55 - 0.3 * petal));
	float ring = 1.0 - smoothstep(0.006, 0.034, abs(r - 0.89));
	float pulse = 1.0 - smoothstep(0.01, 0.16, abs(r - wave * 1.65));
	float power = (0.86 * line + ring * petal) * min(phase, 1.0) + step(1.0, phase) * pulse * 1.65;
	float core = smoothstep(1.35, 2.75, power);
	vec3 color = mix(tone * 1.22, hot * 1.36, core);
	ALBEDO = color * intensity;
	ALPHA = min(power, 1.0) * (1.0 - smoothstep(0.95, 1.0, r)) * (1.0 - smoothstep(1.0, 1.76, phase));
}
