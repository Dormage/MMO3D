shader_type spatial;
render_mode cull_disabled, specular_disabled;
varying vec3 paint;
void vertex(){
	paint = sqrt(max(COLOR.rgb,vec3(0.0)));
	float sway = sin(TIME*1.6+VERTEX.x*1.7+VERTEX.z);
	float leaf = step(COLOR.r,COLOR.g)*step(COLOR.b,COLOR.g);
	VERTEX.x += sway*0.024*leaf;
}
void fragment(){
	if (!FRONT_FACING) NORMAL = -NORMAL;
	ALBEDO = paint*0.78;
	BACKLIGHT = paint*0.25;
	EMISSION = paint*0.14;
}
