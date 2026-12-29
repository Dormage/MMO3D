shader_type spatial;
// Leaves, grass and hanging cloth. Instance colour tints each piece; vertex alpha is how far it sways.
render_mode cull_disabled, specular_disabled;
uniform float sway = .05;
void vertex() {
	vec3 at = (MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;
	float gust = sin(TIME*1.5+at.x*.7+at.z*.5)+.4*sin(TIME*3.7+at.x*2.1+at.y*2.0);
	VERTEX += (inverse(MODEL_MATRIX)*vec4(gust*sway*COLOR.a,0.0,gust*sway*.6*COLOR.a,0.0)).xyz;
}
void fragment() {
	ALBEDO = COLOR.rgb;
	EMISSION = COLOR.rgb*.1;
	ROUGHNESS = .9;
	if (!FRONT_FACING) NORMAL = -NORMAL;
}
