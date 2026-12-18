shader_type spatial;
// glTF COLOR_0 contains linear paint values. Compatibility shades in sRGB.
void fragment() {
	ALBEDO = OUTPUT_IS_SRGB ? pow(COLOR.rgb, vec3(1.0 / 2.2)) : COLOR.rgb;
	ROUGHNESS = 0.68;
}
