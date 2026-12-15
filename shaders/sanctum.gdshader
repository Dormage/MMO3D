shader_type spatial;
render_mode cull_disabled, specular_disabled;
void fragment(){
	if (!FRONT_FACING) NORMAL = -NORMAL;
	ALBEDO = COLOR.rgb;
	EMISSION = COLOR.rgb * (0.18+UV.x) * (0.85 + 0.18*sin(TIME*2.0));
}
