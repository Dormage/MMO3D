shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled;
uniform vec4 tint : source_color;
uniform float rank;
uniform float gain = 1.0;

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
	float light = rim * 1.45 + lattice + 0.045 + scan * 0.09;
	ALBEDO = (tint.rgb * light + vec3(0.65,0.91,1.0) * rim * rim) * gain * (0.62 + rank * 0.12);
	ALPHA = 1.0;
}
