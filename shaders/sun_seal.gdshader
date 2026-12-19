shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;
uniform bool contract = false;
uniform bool king;
uniform bool maw;
uniform float fracture;
uniform float remaining = 1.;
void fragment(){
	float rim=pow(1.-abs(dot(NORMAL,VIEW)),3.);
	float a=UV.x*TAU*12.+TIME*1.6;
	float h=(UV.y-.5)*36.;
	float lattice=abs(sin(a+h)*sin(a-h));
	float band=1.-smoothstep(.0,.08,lattice);
	float gold=.12+.48*band+.82*rim;
	ALBEDO=mix(vec3(.86,.14,.012),vec3(1.,.79,.16),rim+band*.34);
	if(contract){
		// The same hourglass is stamped on Veyl's hat and his coins.
		// Drain its upper chamber in server time and fill the lower one.
		float tilt = (1.-remaining)*TAU;
		float v = h+1.6+1.3*sin(UV.x*TAU+tilt);
		float x = abs(fract(10.*UV.x+remaining*1.4)-.5);
		float chamber = max(abs(x-.157*abs(v)),abs(v)-1.12);
		float frame = 1.-smoothstep(.013,.035,min(chamber,max(abs(abs(v)-1.11),x-.21)));
		float inside = step(x,.15*abs(v))*step(abs(v),1.08);
		float sand = inside*step(-v,1.08*(remaining-step(0.,v)));
		float braid = 1.-smoothstep(.037,.129,abs(abs(v)-1.56-.14*sin(UV.x*TAU*45.)));
		float warning = 1.-smoothstep(.0,.41,remaining);
		float pulse = warning*(.62+.38*cos(remaining*TAU*21.));
		float split = sin(PI*fracture);
		vec3 blood = vec3(1.34,.019,.063);
		ALBEDO = mix(vec3(.024,.86,.61),blood,max(braid,pulse));
		ALBEDO = mix(ALBEDO,vec3(1.,.57,.14),frame)+blood*sand;
		ALBEDO += vec3(.92,.67,.47)*split;
		gold = .031+.79*rim+.17*band+.82*frame+.86*sand+.71*braid+.56*pulse;
		gold = (gold+split)*mix(1.,smoothstep(.1,.18,lattice),split)*(1.-fracture);
	}
	if(king){
		// Twelve turquoise eyes count down the rescue window in both hemispheres.
		float step_index = UV.x*12.+(1.-remaining)*2.;
		float x = abs(fract(step_index)-.5);
		float y = abs(abs(h)-3.4);
		float lens = x*2.15+y*.69;
		float socket = 1.-smoothstep(.043,.106,abs(lens-.87));
		float iris = 1.-smoothstep(.15,.23,abs(x*1.35)+y*.235);
		float lit = step(mod(floor(step_index),12.)+.001,remaining*12.);
		float orbit = 1.-smoothstep(.0,.13,abs(y-1.6));
		float warning = 1.-smoothstep(.02,.33,remaining);
		float blaze = warning*(.62+.38*cos(remaining*TAU*16.));
		float flash = sin(PI*fracture);
		float pieces = smoothstep(.13,.25,lattice);
		vec3 amber = mix(vec3(1.,.51,.062),vec3(1.,.064,.018),blaze);
		ALBEDO = mix(amber,vec3(.04,1.05,1.6),iris*lit);
		ALBEDO += vec3(.56,.77,.71)*flash;
		gold = .03+.74*rim+.12*band+.82*socket+.64*orbit+iris*lit+.8*flash;
		gold *= (1.-smoothstep(.12,1.,fracture))*mix(1.,pieces,flash);
	}
	if(maw){
		// Two jaws of fossil teeth close over the strip of light as time runs out.
		float tooth = abs(fract(18.*UV.x+2.*remaining)-.5);
		float height = abs(h+sin(UV.x*TAU*3.+remaining*5.)*.48);
		float root = 2.85+remaining*2.7;
		float edge = root-height;
		float tip = 2.68-5.3*tooth;
		float enamel = smoothstep(-.05,.05,edge)*(1.-smoothstep(tip-.09,tip+.09,edge));
		float blaze = 1.-smoothstep(.0,.32,remaining);
		float seam = 1.-smoothstep(.05,.2,abs(edge+.56));
		float heart = exp(-1.3*height)*(.8+.2*cos(remaining*TAU*19.));
		float split = sin(PI*fracture);
		ALBEDO = mix(vec3(1.,.232,.026),vec3(1.,.032,.011),blaze);
		ALBEDO += vec3(.61,.67,.42)*enamel*clamp(.24+edge*.32,0.,1.)+heart+split;
		gold = .03+.74*rim+.24*band+seam+.72*enamel+heart*(.38+.54*blaze)+.87*split;
		gold *= (1.-fracture)*mix(1.,smoothstep(.08,.31,lattice),split);
	}
	ALPHA=gold*.73;
}
