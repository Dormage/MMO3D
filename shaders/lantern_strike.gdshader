shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;

// This clock is shared with the monster's pose, including when a client joins mid-cast.
uniform vec3 tone : source_color;
uniform vec3 edge : source_color;
uniform int style;
uniform float phase;
uniform float lobes;

float glow(float distance_to_line, float width) {
	float q = distance_to_line / width;
	return 1.0 / (1.0 + q*q);
}

void fragment() {
	vec2 v = UV*2.0-1.0;
	float r = length(v);
	float a = atan(v.y,v.x+.00001);
	float p = min(phase,1.0);
	float t = max(phase-1.0,0.0);
	float wave = sqrt(t);
	float turn = a+phase*1.65;
	float glyph;
	float sparks;
	if (style == 0) {
		// Opposed, serrated jaws ratchet towards the target.
		float tooth = pow(abs(cos(a*lobes)),5.0);
		float gap = .9-.45*smoothstep(.35,1.0,p);
		glyph = glow(abs(v.x)+v.y*v.y*.7-gap+.18*tooth,.028)*smoothstep(.06,.32,abs(v.x));
		sparks = glow(r-.55-.07*tooth,.018)*smoothstep(.52,.9,abs(cos(turn*3.0)));
	} else if (style == 1) {
		// Two curling eddies close into crossing fang marks.
		float curl = sin(2.0*turn-7.5*r);
		glyph = glow(curl,.12)*smoothstep(.16,.42,r)*(1.0-smoothstep(.68,.92,r));
		sparks = glow(abs(v.x+.28*v.y)-.17,.018)*(1.0-smoothstep(.25,.68,abs(v.y)));
	} else {
		float petals = .28+.46*abs(sin(lobes*.5*turn));
		glyph = glow(r-petals,.024);
		sparks = glow(r-.8+.08*cos(lobes*(a-phase)),.016)*(.5+.5*cos(lobes*turn));
	}
	float dial = glow(r-.82,.014)*(.30+.70*smoothstep(-.05,.15,cos(turn*lobes)));
	float charge = glow(r-(.82-.54*p),.023);
	float blast = glow(r-.12-.8*wave,.034)*step(1.0,phase);
	float halo = glow(r-.48,.26);
	vec3 light = tone*(.19*halo+glyph*1.4+dial+.5*charge)+edge*(sparks+charge*.55+blast*1.8);
	ALBEDO = light;
	ALPHA = smoothstep(0.0,.22,p)*(1.0-smoothstep(.07,.88,t))*(1.0-smoothstep(.86,1.0,r));
}
