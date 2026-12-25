shader_type spatial;
render_mode cull_disabled;
uniform sampler2D atlas : source_color;
uniform vec3 tint : source_color;
void fragment() {
	vec3 base = texture(atlas, UV).rgb;
	float iris = smoothstep(.002,.026,base.g-base.r);
	ALBEDO = mix(base,tint*base.g*(OUTPUT_IS_SRGB ? 1.65 : 3.25),iris);
	ROUGHNESS = .29;
#ifdef STEALTH
	ALPHA = 0.36;
#endif
}
