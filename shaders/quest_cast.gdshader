shader_type spatial;
render_mode cull_disabled;
void fragment() {
	vec3 paint = OUTPUT_IS_SRGB ? pow(COLOR.rgb, vec3(1.0 / 2.2)) : COLOR.rgb;
	ALBEDO = paint * (OUTPUT_IS_SRGB ? .68 : .53);
	ROUGHNESS = .78;
	float edge = pow(1.0 - clamp(dot(NORMAL,VIEW),0.0,1.0),3.0);
	EMISSION = paint * edge * .13;
	if (paint.g > .85 && paint.b > .85 && paint.r < .5) {
		EMISSION += paint * (.55 + .22 * sin(TIME * 5.0));
	}
}
