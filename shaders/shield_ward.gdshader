shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;

#include "res://shaders/glow_coverage.gdshaderinc"
uniform vec4 tint : source_color;
uniform float tier;
uniform bool solar;

// All distances are relative to the disc radius. Widen the hairlines at
// gameplay distance, including when the shield turns almost edge-on.
float stroke(float d, float half_width, float aa) {
	return 1.0 - smoothstep(half_width, half_width + aa, abs(d));
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float angle = atan(p.y, p.x + 0.00001);
	float aa = clamp(fwidth(r)*0.51, 0.005, 0.048);
	float spin = TIME*(0.62 + 0.12*tier);
	float phase = angle - spin;
	float rank = (tier - 2.) * 0.25;
	vec3 accent = tier >= 6. ? vec3(0.18,0.42,1.0) : mix(tint.rgb,vec3(1.),0.5);
	// A pair of bright leading stones leave comet tails on the outer track.
	float tail = fract(-phase / PI);
	float arc = (1.-smoothstep(0.0,0.72,tail))*smoothstep(0.,0.035,tail);
	float radius = r - 0.794;
	float main = stroke(radius,0.011,aa);
	float haze = exp(-abs(radius)*16.);
	float gem = abs(radius) + abs(sin(phase))*0.72;
	float stone = stroke(gem,0.049,aa) + 0.75*stroke(gem-0.106,0.010,aa);
	float flare = exp(-gem*8.) * 1.7;
	vec3 light = tint.rgb * (0.32+arc) * (main+0.78*haze);
	light += accent * (stone + flare + 0.64*arc*main);
	if (tier >= 4.) {
		// Counter-rotating inner seal with broken arcs and four diamond marks.
		float inner = r-0.668;
		float rune = angle + spin*0.57;
		if (solar) {
			float rays = pow(abs(cos(6.*rune)),12.);
			light += accent*rays*stroke(r-.736,.029,aa)*.73;
		} else {
			float spiral = fract(rune/PI);
			light += tint.rgb*stroke(r-.71-.067*spiral,.007,aa)*sin(PI*spiral);
		}
		float gate = smoothstep(0.23,0.38,abs(sin(2.*rune)));
		float diamonds = abs(inner) + 0.32*abs(sin(2.*rune));
		light += accent * (0.61*gate*stroke(inner,0.007,aa) + stroke(diamonds-0.056,0.009,aa));
		light += tint.rgb * 0.22 * smoothstep(0.48,0.74,r) * (1.-smoothstep(0.75,0.81,r));
	}
	ALBEDO = light;
	ALPHA = (0.43 + 0.56*rank) * (1.-smoothstep(0.92,1.,r));
	vec3 light_out = ALBEDO;
	float alpha_out = ALPHA;
	cover(light_out,alpha_out);
	ALBEDO = light_out;
	ALPHA = alpha_out;
}
