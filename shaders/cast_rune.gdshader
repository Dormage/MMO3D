shader_type spatial;
render_mode unshaded, blend_premul_alpha, depth_draw_never, cull_disabled, shadows_disabled;
// Charge circle. The outer ring is the finished cast, the disc grows to fill it
// and the sweep closes at release, so anyone can read how long is left.
uniform vec4 tint : source_color;
uniform float rank;
uniform float gain = 1.0;
uniform float progress = 0.0;
float line(float d, float w) { return 1.0 - smoothstep(w,w + max(fwidth(d),0.004),abs(d)); }
void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float a = atan(p.x,-p.y);
	float turn = a / 6.28318 + 0.5;
	float edge = mix(0.16,0.86,progress);
	float disc = smoothstep(edge,edge - 0.32,r);
	float front = exp(-abs(r - edge) * 26.0);
	float swept = step(turn,progress);
	float ring = line(r - 0.9,0.022) * mix(0.32,1.0,swept);
	float teeth = line(r - 0.8,0.045) * step(0.42,fract((turn + TIME * 0.12) * 14.0)) * mix(0.18,0.8,swept);
	float ang = abs(fract((turn - TIME * 0.05 - progress * 0.35) * 6.0) - 0.5);
	float star = line(r * cos(ang * 1.0472) - edge * 0.6,0.014) * (0.35 + 0.65 * progress);
	float ready = smoothstep(0.82,1.0,progress);
	float hot = ring + teeth + star + front * (0.5 + 0.5 * progress);
	vec3 glow = tint.rgb * (hot * 1.35 + disc * (0.1 + 0.2 * progress) + ready * front * 0.5);
	glow += vec3(1.0) * (ring * swept * 0.4 + ready * star * 0.5);
	float inside = 1.0 - smoothstep(0.9,0.97,r);
	ALBEDO = glow * gain * (0.85 + rank * 0.06) * (1.0 - smoothstep(0.95,1.0,r));
	// Darken the ground underneath, or the circle vanishes on bright grass.
	ALPHA = inside * 0.26 * gain;
}
