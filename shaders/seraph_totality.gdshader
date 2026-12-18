shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled;
uniform bool sun;
uniform float charge;
uniform float age = -1.;
void vertex(){
	if(sun){
		MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0]*length(MODEL_MATRIX[0].xyz),
			INV_VIEW_MATRIX[1]*length(MODEL_MATRIX[1].xyz),INV_VIEW_MATRIX[2],MODEL_MATRIX[3]);
	}
}
void fragment(){
	vec2 p = UV*2.-1.;
	float d = length(p);
	float a = atan(p.y,p.x+.00001);
	vec3 gold = vec3(2.2,1.12,.26);
	vec3 night = vec3(.64,.18,1.8);
	vec3 tint = mix(night,gold,smoothstep(-.2,.2,p.x+.19*sin(4.*a+charge*6.)));
	if(sun){
		float rays = .58+.25*sin(15.*a+charge*8.-d*10.)+.17*sin(33.*a-charge*12.);
		float fire = exp(-abs(d-.54)*(13.-8.*rays));
		float edge = exp(-abs(d-.54)*95.);
		float glint = exp(-abs(p.y)*55.)*smoothstep(.48,.6,d);
		ALBEDO = vec3(.023,.005,.056)+tint*(fire+glint)+vec3(2.)*edge;
		ALPHA = (1.-smoothstep(.85,1.,d))*min(1.,1.-smoothstep(.54,.56,d)+fire+glint);
	}else{
		float t = max(0.,age);
		float angle = a+charge*.52;
		float petal = abs(cos(6.*angle));
		float rose = exp(-100.*abs(d-.24-.54*petal));
		float rays = exp(-38.*abs(sin(12.*angle)))*smoothstep(.64,.92,d);
		float rim = exp(-145.*abs(d-.984));
		float ripple = exp(-29.*abs(d-t*2.7));
		float flare = age<0.?0.:ripple+.62*exp(-t*12.);
		float ink = rim+rays+.7*rose*charge+flare;
		ALBEDO = vec3(.055,.014,.11)+tint*ink+vec3(.7)*flare;
		ALPHA = clamp(.18+.24*charge+ink,0.,1.)*(1.-smoothstep(.988,1.,d))*(1.-smoothstep(.27,1.45,t));
	}
}
