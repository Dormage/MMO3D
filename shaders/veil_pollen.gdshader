shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
// Lazy pollen around a hovering Veilbloom. All motion runs on the GPU.
uniform vec3 tone : source_color;
uniform vec3 edge : source_color;
uniform float life = 1.0;
varying float shine;

void vertex() {
	float n = float(INSTANCE_ID);
	float seed = fract(sin(n*12.9898)*437.585);
	float other = fract(sin(n*78.233+2.0)*437.585);
	float t = fract(TIME*(.10+.05*seed)+seed);
	float a = other*40.0+TIME*(.35+.3*seed);
	float r = .55+.65*other+.25*sin(TIME*.8+n);
	// On death the whole cloud lets go and drifts off.
	r += 1.4*(1.0-life);
	vec3 p = vec3(sin(a)*r,.25+2.2*t+.5*(1.0-life),cos(a)*r);
	float size = .055+.05*fract(n*.73);
	VERTEX = p+(INV_VIEW_MATRIX[0].xyz*VERTEX.x+INV_VIEW_MATRIX[1].xyz*VERTEX.y)*mat3(MODEL_MATRIX)*size;
	shine = sin(t*3.14159)*(.55+.45*sin(TIME*3.0+n*1.7))*life;
	COLOR.r = mod(n,3.0)/2.0;
}

void fragment() {
	float r = length(UV*2.0-1.0);
	ALBEDO = mix(tone,edge,COLOR.r)*(1.1*exp(-3.0*r)+1.6*exp(-14.0*r));
	ALPHA = shine*(1.0-smoothstep(.6,1.0,r));
}
