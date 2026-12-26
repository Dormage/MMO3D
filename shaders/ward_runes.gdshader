shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;
// Floating glyphs around a shell, or (front) a curved wall before a raised shield.
uniform vec4 tint : source_color;
uniform float rank;
uniform float gain = 1.0;
uniform bool front = false;
varying vec3 local;
float seg(vec2 p, vec2 a, vec2 b) {
	vec2 d = b - a;
	return length(p - a - d * clamp(dot(p - a,d) / dot(d,d),0.0,1.0));
}
void vertex() { local = VERTEX; }
void fragment() {
	float a = atan(local.x,local.z);
	float h = local.y + 0.5;
	float light;
	if (front) {
		float mask = smoothstep(1.12,0.98,abs(a));
		float side = exp(-abs(abs(a) - 1.02) * 26.0);
		float cap = exp(-abs(h - 0.985) * 40.0) + exp(-abs(h - 0.015) * 40.0);
		float bar = pow(abs(cos(a * 7.0)),40.0) * 0.6;
		float crest = 1.0 - smoothstep(0.02,0.045,abs(abs(a) * 0.5 + abs(h - 0.55) - 0.22));
		float scan = pow(max(0.0,sin(h * 9.0 - TIME * 7.0)),10.0) * 0.35;
		light = mask * (side * 1.5 + cap * 1.3 + bar * 0.5 + crest * 1.4 + scan + 0.13);
	} else {
		float n = 5.0 + floor(rank * 0.5);
		float u = (a / 6.28318 + 0.5 + TIME * 0.09) * n;
		vec2 p = vec2((fract(u) - 0.5) * 2.4,h * 2.0 - 1.0);
		float id = floor(u);
		float bend = fract(sin(mod(id,n) * 12.7) * 43.7) - 0.5;
		float d = min(seg(p,vec2(0.0,-0.72),vec2(0.0,0.72)),min(seg(p,vec2(0.0,0.6),vec2(0.36,0.1 + bend * 0.5)),seg(p,vec2(0.0,-0.1),vec2(-0.36,-0.5 - bend * 0.4))));
		light = (1.0 - smoothstep(0.06,0.13,d)) * 1.5 + exp(-d * 7.0) * 0.5;
		light *= FRONT_FACING ? 1.0 : 0.35;
	}
	ALBEDO = (tint.rgb * light + vec3(0.75) * max(0.0,light - 0.9)) * gain;
}
