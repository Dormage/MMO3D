shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;
uniform bool contract = false;
uniform bool king;
uniform float fracture;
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
		float pulse = pow(max(0.,cos(h*1.4+TIME*3.)),14.);
		float split = sin(PI*fracture);
		ALBEDO = mix(ALBEDO,vec3(2.,.13,.14),pulse+split*.6);
		gold = (gold+.72*pulse+split)*mix(1.,smoothstep(.1,.18,lattice),split)*(1.-fracture);
	}
	if(king){
		float glyph = abs(sin(a)*.95)+abs(h)*.45;
		float plate = smoothstep(.08,.14,lattice);
		float flash = sin(PI*fracture);
		gold += exp(-abs(glyph-.83)*22.)+.9*flash;
		ALBEDO += vec3(.92,.56,.14)*flash;
		gold *= (1.-smoothstep(.0,.92,fracture)) * mix(1.,plate,flash);
	}
	ALPHA=gold*.73;
}
