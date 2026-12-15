shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;
uniform float phase;
void fragment() {
	vec2 p = UV*2.0-1.0;
	float r = length(p);
	float a = atan(p.y,p.x+0.00001);
	float spokes = pow(abs(cos(a*12.0)),18.0);
	float edge = 1.0-smoothstep(.009,.028,abs(r-.966));
	float charge = clamp(1.0+phase,0.0,1.0);
	float wave = 1.0-smoothstep(.015,.085,abs(r-phase*2.65));
	float mist = .5+.25*sin(p.x*19.0+phase*6.0)+.25*sin(p.y*14.0+sin(a*7.0)-phase*4.0);
	float frost = edge+spokes*smoothstep(.64,.95,r)+.18*charge;
	if (phase >= 0.0) {
		frost = 1.8*wave+.8*mist+.24*edge+1.2*exp(-phase*14.0);
	}
	ALBEDO = mix(vec3(.18,.62,1.0),vec3(1.25),min(frost*.6,1.0));
	ALPHA = min(frost,1.0)*(1.0-smoothstep(.974,1.0,r))*(1.0-smoothstep(.32,.8,phase));
}
