shader_type spatial;
// Low ground dust shockwave for the Wingstorm landing. Alpha blended so it
// reads as dust rather than a glowing spell seal.
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;

uniform vec4 tint : source_color = vec4(0.42, 0.36, 0.50, 1.0);
uniform float phase = 0.0;
uniform float intensity = 1.0;

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float a = atan(p.y, p.x + 0.0001);
	float wave = 0.22 + 0.62 * phase;
	float ring = 1.0 - smoothstep(0.0, 0.30, abs(r - wave));
	float haze = 1.0 - smoothstep(0.0, 0.80, r);
	float n = 0.58 + 0.42 * sin(a * 4.0 + phase * 5.0) * sin(a * 8.0 - phase * 3.0);
	float grain = 0.78 + 0.22 * sin(p.x * 12.0 + phase * 6.0) * sin(p.y * 9.0 - phase * 3.0);
	float alpha = (ring * 0.70 + haze * haze * 0.30) * n * grain;
	alpha *= smoothstep(1.0, 0.78, r);
	ALBEDO = tint.rgb;
	ALPHA = clamp(alpha * intensity, 0.0, 1.0);
}
