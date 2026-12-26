shader_type spatial;
render_mode unshaded, cull_disabled;

// Solid glass cores stay legible in front of additive spell trails.
uniform float phase;
void fragment() {
	float rim = pow(1.0 - abs(dot(VIEW, NORMAL)), 3.0);
	float facet = .53 + .34 * NORMAL.x + .26 * NORMAL.y;
	float edge = smoothstep(.40, .49, abs(UV.x - .5));
	float band = 1.0 - smoothstep(.01,.12,abs(UV.y - fract(phase * 3.5 + COLOR.b)));
	vec3 hue = COLOR.rgb;
	ALBEDO = hue * (.31 + facet + .5 * UV.y) + (hue + vec3(.8)) *
		(.21 * rim + .43 * edge + .7 * band + smoothstep(.71,.95,UV.y));
}
