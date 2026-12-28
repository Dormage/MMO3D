shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_disabled, depth_draw_never, shadows_disabled;
// Sweep left by a summoned blade. UV.x is 1 at the blade, UV.y is 1 at the tip.
uniform vec3 tone : source_color;
uniform vec3 edge : source_color;
void fragment() {
	float age = UV.x;
	float wisps = .72+.28*sin(UV.y*34.0+age*5.0);
	float a = COLOR.a*pow(age,1.5)*smoothstep(0.0,.75,UV.y)*wisps;
	float rim = smoothstep(.86,.99,UV.y)*age;
	ALBEDO = (tone*.95+edge*(rim+.3*pow(age,6.0)))*a;
	ALPHA = a*.55;
}
