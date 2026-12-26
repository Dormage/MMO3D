shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;
// Ground light under a chest. rank 3 pools light, 4 adds a rune ring, 5 a sun
// and 6 molten cracks. wave > 0 sends the opening shockwave through it.
uniform vec4 tint : source_color;
uniform float rank = 3.0;
uniform float strength = 1.0;
uniform float wave = 0.0;
uniform float fade = 1.0;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453);
}

float ring(float r, float at, float width) {
	return smoothstep(width, 0.0, abs(r - at));
}

float cells(vec2 p) {
	vec2 cell = floor(p);
	vec2 f = fract(p);
	float first = 8.0;
	float second = 8.0;
	for (int y = -1; y <= 1; y++) {
		for (int x = -1; x <= 1; x++) {
			vec2 o = vec2(float(x), float(y));
			vec2 q = o + vec2(hash(cell + o), hash(cell + o + 17.0)) - f;
			float d = dot(q, q);
			if (d < first) { second = first; first = d; }
			else if (d < second) { second = d; }
		}
	}
	return sqrt(second) - sqrt(first);
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float a = atan(p.y, p.x);
	float light = pow(max(0.0, 1.0 - r), 2.2) * 0.62;
	if (rank > 3.5) {
		float spin = a + TIME * 0.22;
		float sector = floor(spin * 24.0 / TAU);
		float stroke = step(0.36, hash(vec2(sector, floor(r * 46.0))))
			* step(0.18, abs(fract(spin * 24.0 / TAU) - 0.5) * 2.0 * 0.6 + 0.12);
		light += ring(r, 0.62, 0.012) + ring(r, 0.76, 0.012);
		light += stroke * smoothstep(0.645, 0.665, r) * smoothstep(0.74, 0.72, r) * 0.9;
	}
	if (rank > 4.5) {
		float rays = pow(abs(cos((a - TIME * 0.12) * 8.0)), 26.0) + 0.6 * pow(abs(cos((a + TIME * 0.09) * 6.0)), 40.0);
		light += rays * smoothstep(0.95, 0.76, r) * smoothstep(0.35, 0.8, r) * 0.85;
	}
	if (rank > 5.5) {
		float crack = smoothstep(0.075, 0.0, cells(p * 4.6 + 3.0));
		light += crack * smoothstep(0.98, 0.35, r) * (0.8 + 0.35 * sin(TIME * 2.4 + r * 9.0));
	}
	light *= strength * (0.88 + 0.12 * sin(TIME * 2.2));
	float front = ring(r, wave, 0.035) + ring(r, wave * 0.86, 0.12) * 0.3;
	light += wave > 0.0 ? front * (1.0 - wave) * 1.35 : 0.0;
	light *= smoothstep(1.0, 0.86, r) * fade;
	// Mixed, not added: bright grass would wash an additive ring to white.
	ALBEDO = mix(tint.rgb, vec3(1.0, 0.93, 0.8), clamp(light - 0.95, 0.0, 0.4));
	ALPHA = clamp(light, 0.0, 1.0);
}
