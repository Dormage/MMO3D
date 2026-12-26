shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
uniform float charge;
uniform float age = -1.;
uniform bool tithe;

void vertex() {
	// Bias the fitted ground mesh towards the camera to hide sub-tile bumps.
	vec3 p = (MODELVIEW_MATRIX*vec4(VERTEX,1.)).xyz;
	POSITION = PROJECTION_MATRIX*vec4(p*(1.-.113/max(length(p),.2)),1.);
}

float stroke(float v, float w) {
	return 1.-smoothstep(w,w+.009,abs(v));
}

void fragment() {
	vec2 p = UV*2.-1.;
	float d = length(p);
	if (d>1.) discard;
	float a = atan(p.y,p.x+.00001);
	float t = max(age,0.);
	float edge = stroke(d-.98,.007);
	float power = smoothstep(.05,.926,charge);
	float fog = .51+.24*sin(5.*a+26.*d-12.*charge)+.25*sin(13.*a+18.*d+9.*t);
	float chain = stroke(length(vec2(fract(36.*a/TAU)*.15-.075,(d-.907)*1.62))-.055,.008);
	float wave = step(0.,age)*(1.-smoothstep(.0,.113,abs(d-3.98*t)));
	float rim = step(.948,d)*step(d,.98)*step(fract(.25+a/TAU),charge);
	float gold = chain+rim;
	float jade = .48*edge+.41*wave+.31*fog*power;
	float crimson = .0;
	if (tithe) {
		// The eight hour marks lie directly under the suspended coins.
		float theta = mod(a+PI/8.,PI/4.)-PI/8.;
		vec2 q = vec2(cos(theta),abs(sin(theta)))*d;
		float coin = length(q-vec2(.726,0.));
		float ticks = stroke(fract(64.*a/TAU)-.5,.063)*step(.49,d)*step(d,.545);
		float sweep = fract((a+1.5708)/TAU-charge);
		float hand = (1.-smoothstep(.0,.09,sweep))*step(d,.566);
		float spoke = stroke(q.y,.005)*step(.32,d)*step(d,.61);
		float vault = stroke(coin-.129,.004)+.62*stroke(coin-.153,.003);
		float mark = stroke(abs(q.x-.726)+q.y-.071,.008);
		float tear = stroke(q.y-.114+.014*sin(d*60.)+.024*sin(d*91.+a*2.),.004);
		gold += vault+ticks+power*(spoke+hand+stroke(d-.558,.004));
		jade += mark+.52*stroke(d-.48,.005)+edge;
		crimson = smoothstep(.68,.995,charge)*(.52*stroke(d-.873,.011)+tear*step(.23,d));
	} else {
		// Two hooks close on the marked victim.
		float hooks = stroke(d-.62-.18*cos(a*2.-5.*charge),.028);
		crimson = hooks*.73+edge+.58*(1.-smoothstep(.0,.77,d))*power;
		gold += stroke(d-.35,.012);
	}
	vec3 color = vec3(.017,.018,.052)+vec3(.039,1.19,.71)*jade;
	color += vec3(1.33,.628,.081)*gold+vec3(1.45,.039,.096)*crimson;
	color += wave*vec3(.047,.368,.221);
	float spent = smoothstep(.0,.11,t);
	ALBEDO = mix(color,vec3(dot(color,vec3(.21,.72,.07))),spent);
	ALPHA = clamp(.24+.27*power+jade+crimson+gold+edge,0.,1.)*(1.-smoothstep(.991,1.,d))*(1.-smoothstep(.0,.38,t));
}
