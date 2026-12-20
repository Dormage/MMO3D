shader_type canvas_item;
render_mode unshaded;
uniform bool close_up;

float band(float r, float d, float w) {
	return 1.0-smoothstep(w,w+.003,abs(r-d));
}

void fragment() {
	vec2 p = (UV-.5)*vec2(.72,1.);
	float dist = length(p);
	float a = atan(p.y,p.x);
	vec3 gold = vec3(.96,.72,.36);
	vec3 col = mix(vec3(.065,.047,.093),vec3(.245,.35,.386),exp(-9.0*dist*dist));
	// Turned brass astrolabe and a quiet pool of light beneath the boots.
	float rim = band(dist,.299,.0008)+band(dist,.278,.0006);
	float tick = pow(abs(cos(a*48.)),22.)*band(dist,.283,.004);
	col += gold*(rim*.27+.20*tick);
	col += gold*.18*band(dist,.237+.02*cos(8.*a),.0004);
	vec2 stars = UV*vec2(17.,23.);
	float seed = fract(sin(dot(floor(stars),vec2(17.3,93.1)))*2555.);
	float glint = 1.-smoothstep(.0,.062,length(fract(stars)-.5));
	col += gold*glint*step(.74,seed)*(.45+.35*sin(TIME*1.6+seed*79.));
	if (!close_up) {
		float dais = length((p-vec2(0.,.26))*vec2(1.,5.3));
		col = mix(col,vec3(.17,.142,.135)+.1*gold*(1.-dais/.25),1.-smoothstep(.23,.24,dais));
		col += gold*(.53*band(dais,.23,.004)+.32*band(dais,.211,.001));
		col *= .6+.4*smoothstep(.03,.20,dais);
	}
	float edge = min((.5-abs(UV.x-.5))*.72,.5-abs(UV.y-.5));
	col += gold*.57*band(edge,.009,.0008);
	COLOR=vec4(col,1.);
}
