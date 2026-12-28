shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;
// Soft round puffs. COLOR carries the sand colour and its strength.
varying flat float seed;
void vertex() {
	seed = fract(float(INSTANCE_ID)*.618);
	vec3 c = (MODELVIEW_MATRIX*vec4(0.0,0.0,0.0,1.0)).xyz;
	float turn = seed*6.28;
	vec2 q = mat2(vec2(cos(turn),sin(turn)),vec2(-sin(turn),cos(turn)))*VERTEX.xy;
	POSITION = PROJECTION_MATRIX*vec4(c+vec3(q*length(MODEL_MATRIX[0].xyz),0.0),1.0);
}
void fragment() {
	vec2 p = UV*2.0-1.0;
	float a = atan(p.y,p.x+.0001);
	float r = length(p)*(1.0+.13*sin(a*3.0+seed*20.0)+.08*sin(a*7.0+seed*50.0));
	ALBEDO = COLOR.rgb*(1.0+.22*(p.y*-1.0));
	ALPHA = COLOR.a*(1.0-smoothstep(.35,.95,r));
}
