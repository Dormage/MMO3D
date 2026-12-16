shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;
uniform bool contract = false;
void fragment(){
	float rim=pow(1.-abs(dot(NORMAL,VIEW)),3.);
	float a=UV.x*TAU*12.+TIME*1.6;
	float h=(UV.y-.5)*36.;
	float lattice=abs(sin(a+h)*sin(a-h));
	float band=1.-smoothstep(.0,.08,lattice);
	float gold=.12+.48*band+.82*rim;
	ALBEDO=mix(vec3(.86,.14,.012),vec3(1.,.79,.16),rim+band*.34);
	if(contract){
		ALBEDO=mix(vec3(.015,.41,.35),vec3(.21,1.,.73),band);
		gold+=.6*step(.91,cos(h*2.7+TIME*2.));
	}
	ALPHA=gold*.73;
}
