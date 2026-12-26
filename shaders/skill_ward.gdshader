shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled;
uniform vec4 tint : source_color;
uniform float rank;
uniform float gain = 1.0;
// World direction of the last blow, and its ripple from 0 to 1.
uniform vec3 struck = vec3(0.0,0.0,1.0);
uniform float shock = 1.0;
varying vec3 outward;

void vertex() {
	outward = normalize((MODEL_MATRIX * vec4(VERTEX,0.0)).xyz);
}

// Distance to the nearest edge in a staggered hexagonal lattice.
float hex(vec2 p) {
	vec2 cell = vec2(1.0, 1.73205);
	vec2 a = mod(p,cell) - cell * 0.5;
	vec2 b = mod(p + cell * 0.5,cell) - cell * 0.5;
	vec2 q = abs(dot(a,a) < dot(b,b) ? a : b);
	return 0.5 - max(q.x, dot(q, vec2(0.5,0.866025)));
}

void fragment() {
	float edge = 1.0 - clamp(dot(NORMAL, VIEW),0.0,1.0);
	float rim = pow(edge, 2.2);
	float scan = pow(max(0.0,cos(UV.y * 11.0 + TIME * 3.7)), 12.0);
	float cells = 1.0 - smoothstep(0.012,0.06,hex(UV * vec2(14.0,7.0) + vec2(TIME * 0.25,0.0)));
	float lattice = cells * (0.09 + rank * 0.045 + scan * 0.5) * smoothstep(0.0,0.24,sin(UV.y * PI));
	// A crisp second line inside the rim gives the shell an edge from above.
	float shell = smoothstep(0.60,0.66,edge) * (1.0 - smoothstep(0.70,0.80,edge));
	float light = rim * 0.95 + shell * 0.24 + lattice + 0.045 + scan * 0.09;
	float reach = acos(clamp(dot(outward,normalize(struck + vec3(0.0,0.35,0.0))),-1.0,1.0));
	float fade = 1.0 - shock;
	float wave = exp(-abs(reach - shock * 3.0) * 6.5) * fade;
	float impact = exp(-reach * 3.6) * fade * fade;
	light += wave * (0.55 + cells * 1.5) + impact * (0.8 + cells * 1.4);
	ALBEDO = (tint.rgb * light + vec3(0.65,0.91,1.0) * rim * rim * 0.6 + vec3(1.0) * (impact * 0.5 + wave * 0.16)) * gain * (0.62 + rank * 0.12);
	ALPHA = 1.0;
}
