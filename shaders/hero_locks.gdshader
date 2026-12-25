shader_type spatial;
render_mode cull_disabled;
uniform sampler2D original : source_color;
uniform bool painted;
uniform vec3 dye : source_color;
void fragment() {
	float value = COLOR.r;
	float kind = round(COLOR.g*5.);
	if (painted) {
		float painted_value = texture(original,UV).r;
		value = clamp((OUTPUT_IS_SRGB ? painted_value : sqrt(painted_value))*1.28,.16,1.15);
		kind = 0.;
	}
	vec3 base = dye;
	if (kind==1.) base = vec3(1.,.51,.092);
	if (kind==2.) base = vec3(.02,.85,.66);
	if (kind==3.) base = vec3(.049,.019,.016);
	ALBEDO = base*(.18+1.08*value*value);
	METALLIC = kind==1. ? .62 : .06;
	ROUGHNESS = kind==1. ? .32 : .57;
#ifdef STEALTH
	ALPHA = 0.36;
#endif
}
