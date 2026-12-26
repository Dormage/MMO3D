shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;
// Light pouring out of the open chest, on an open-ended cone.
uniform vec4 tint : source_color;
uniform float power = 1.0;
uniform float rise = 1.0;   // how far up the shaft has climbed
uniform float twist = 1.0;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	i.x = mod(i.x, 12.0);
	float next = mod(i.x + 1.0, 12.0);
	return mix(mix(hash(i), hash(vec2(next, i.y)), f.x),
		mix(hash(i + vec2(0.0, 1.0)), hash(vec2(next, i.y + 1.0)), f.x), f.y);
}

void fragment() {
	float up = 1.0 - clamp(UV.y * 2.0, 0.0, 1.0); // cylinder sides use the top half of the UV
	float edge = pow(abs(dot(NORMAL, VIEW)), 1.6);
	float flow = noise(vec2(UV.x * 12.0 + up * twist * 2.0, up * 3.0 - TIME * 1.9));
	float fine = noise(vec2(UV.x * 12.0 - up * twist * 3.0 + 5.0, up * 7.0 - TIME * 3.4));
	float streak = 0.35 + 0.9 * flow * flow + 0.5 * pow(fine, 3.0);
	float tip = smoothstep(rise, rise - 0.45, up);
	float light = streak * edge * tip * pow(1.0 - up, 1.25) * power;
	ALBEDO = mix(tint.rgb, vec3(1.0, 0.96, 0.88), clamp(pow(1.0 - up, 6.0) * 0.45 + light * 0.10, 0.0, 0.5)) * light;
	ALPHA = clamp(light, 0.0, 1.0);
}
