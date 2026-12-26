shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never, shadows_disabled;
uniform float age;
varying float phase;
varying float mode;
varying float elevation;
void vertex() {
	phase = clamp((age-UV2.x)/UV2.y,0.,1.);
	mode = COLOR.a;
	elevation = VERTEX.y;
	float rise = 1.-pow(1.-smoothstep(0.,.29,phase),3.);
	if (mode > .15 && mode < .45) {
		VERTEX.xz += .085*elevation*vec2(sin(elevation*3.-phase*14.),cos(elevation*2.-phase*19.));
		VERTEX.y *= 1.-smoothstep(.42,1.,phase);
	} else if (mode > .75) {
		VERTEX.x += .07*sin(floor(phase*14.)+elevation*8.)*elevation;
	}
	VERTEX.y *= rise;
}
void fragment() {
	float core = max(0.,1.-abs(UV.x));
	float power = smoothstep(0.,.055,phase)*(1.-smoothstep(.4,1.,phase));
	if (mode > .45 && mode < .75) {
		core = .14+.36*core+.22*UV.y;
		power *= .61;
	} else if (mode > .75) {
		power *= 1.2+.49*cos(phase*48.);
	} else if (mode > .15) {
		power *= .51+.18*sin(elevation*5.-phase*26.);
	}
	ALBEDO = COLOR.rgb*(1.6*core+.33)+vec3(.47,.37,.22)*pow(core,5.);
	ALPHA = power*core;
}
