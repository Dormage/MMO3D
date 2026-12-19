shader_type spatial;
// Alpha-blended dust puff for the Wingstorm landing. The controller billboards
// the quad; this shader only gives it an irregular, slowly shifting edge.
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;

uniform vec4 tint : source_color = vec4(0.42, 0.36, 0.50, 1.0);
uniform vec4 core : source_color = vec4(0.58, 0.52, 0.64, 1.0);
uniform float seed = 0.0;
uniform float fade = 1.0;

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float a = atan(p.y, p.x + 0.0001);
	// Cheap procedural uncertainty: no extra texture sampler or engine light.
	float lumps = sin(p.x * 4.6 + seed * 7.1) * sin(p.y * 5.2 - seed * 3.7);
	lumps += 0.55 * sin((p.x - p.y) * 7.4 + seed * 11.3);
	float edge = 1.0 - smoothstep(0.18, 0.90, r + lumps * 0.12);
	float wisp = 0.58 + 0.42 * sin(a * 3.0 + seed * 9.0 + TIME * 1.1);
	float body = edge * (0.55 + 0.45 * wisp);
	ALBEDO = mix(tint.rgb, core.rgb, edge * 0.55);
	ALPHA = clamp(body * fade, 0.0, 1.0);
}
