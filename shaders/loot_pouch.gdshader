shader_type spatial;
render_mode cull_disabled;
uniform vec4 tint : source_color;

// Red vertex channel marks the gold cord, lip and clasps.
void fragment() {
	float gold = COLOR.r;
	float seam = pow(abs(cos(UV.x * TAU * 5.)), 18.);
	float edge = pow(1.-clamp(abs(dot(NORMAL,VIEW)),0.,1.),2.);
	float sweep = pow(max(0.,cos(UV.x * TAU - 3.4*TIME + UV.y*1.8)),12.);
	vec3 satin = mix(vec3(0.13,0.06,0.12),tint.rgb,0.46);
	ALBEDO = mix(satin,vec3(1.,0.62,0.12),gold);
	ROUGHNESS = mix(0.44,0.18,gold);
	METALLIC = mix(0.14,0.65,gold);
	EMISSION = tint.rgb * (0.23 + 0.6*edge + seam*0.36 + sweep*0.49)
		+ vec3(1.,0.62,0.13)*gold*(0.62+sweep*1.7);
}
