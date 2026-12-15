shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;
uniform vec4 tint : source_color;
uniform float rank;
uniform float gain = 1.0;
uniform bool aggressive;
uniform bool slash;

float line(float d, float width) {
	return 1.0 - smoothstep(width, width + max(fwidth(d), 0.003), abs(d));
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float a = atan(p.y, p.x + 0.00001);
	float hot;
	float glow;
	if (slash) {
		float taper = smoothstep(-0.74, 0.8, p.y);
		float edge = r - 0.89;
		hot = line(edge, 0.018) + 0.45 * line(edge + 0.16 * taper, 0.008);
		glow = exp(-abs(edge) * (edge > 0.0 ? 36.0 : 6.0)) * 1.8;
		hot *= taper;
		glow *= taper;
	} else {
		float spoke = abs(fract((a + TIME * 0.45) * 6.0 / TAU + 0.5) - 0.5);
		float crest = abs(r - 0.78) + spoke * 0.62;
		hot = line(r - 0.76, 0.009) + line(crest - 0.13, 0.014);
		glow = exp(-abs(r - 0.76) * 13.0) * 0.68;
		if (aggressive) {
			float spike = r - 0.62 - 0.36 * pow(1.0 - spoke * 2.0, 3.0);
			hot += line(spike, 0.02);
			glow += exp(-abs(spike) * 14.0);
		}
		if (rank >= 3.0) {
			float band = step(0.33, fract((a - TIME * 0.69) * 18.0 / TAU));
			hot += line(r - 0.61, 0.024) * band;
		}
		if (rank >= 5.0) {
			hot += line(r - 0.94, 0.006) * smoothstep(0.12, 0.18, spoke);
			hot += line(crest - 0.07, 0.018);
		}
	}
	ALBEDO = (tint.rgb * (hot + glow) + vec3(1.0,0.94,0.8) * (aggressive ? 0.11 : 0.36) * hot) * gain * (0.72 + rank * 0.12);
	ALPHA = 1.0 - smoothstep(0.97,1.0,r);
}
