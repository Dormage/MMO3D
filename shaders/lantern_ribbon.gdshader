shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;

// Paired curved blades. UV.x follows the cutting edge.
uniform vec3 source;
uniform vec3 target;
uniform vec3 tone : source_color;
uniform vec3 edge : source_color;
uniform float phase;
uniform int style;
uniform float strand;

void vertex() {
	float u = UV.x;
	float v = UV.y*2.0-1.0;
	float p = min(1.0,phase);
	float t = max(0.0,phase-1.0);
	float side = strand < .5 ? -1.0 : 1.0;
	float cut = smoothstep(.44,1.0,p);
	float taper = sin(u*PI);
	float w = v*taper;
	if (style == 0) {
		float a = (u-.5)*2.65;
		float arc = (1.0+.26*w+.36*t);
		vec3 claw = vec3(side*(arc*cos(a)-.94*cut+.32),.58*sin(a)+.21*w-.32*cut,arc*sin(a)*1.24);
		VERTEX = mix(source,target,.21+.79*cut)+claw;
	} else {
		float reach = .26+.74*cut;
		vec3 line = mix(source,target,reach*u);
		line.x += side*(.32+.34*taper+.18*w-.5*cut*u);
		line.y += .82*taper-.72*u*cut+.29*w+.45*t;
		line.z += .54*u*cut;
		VERTEX = line;
	}
}

void fragment() {
	float core = abs(UV.y*2.0-1.0);
	float pulse = pow(.5+.5*cos(UV.x*18.85-phase*25.13),4.0);
	float hot = 1.0-smoothstep(.0,.27,core);
	ALBEDO = mix(tone*1.5,edge*1.8,hot)+vec3(.7*hot*pulse);
	ALPHA = (1.0-smoothstep(.05,1.0,core))*sin(UV.x*PI)*smoothstep(.05,.46,phase)*(1.0-smoothstep(1.0,1.62,phase));
}
