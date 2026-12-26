shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled;
// The weapon aura vocabulary spread over a chest: rim, travelling veins and
// a glint. The panels stay readable, so the tint never floods the surface.
uniform vec4 tint : source_color;
uniform float tier = 2.0;
uniform float charge = 0.0; // 0 at rest, 1 just before the lid bursts
varying vec3 point;

void vertex() {
	point = VERTEX;
}

void fragment() {
	float power = (tier - 1.0) / 5.0;
	float rim = pow(1.0 - clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0), 2.6);
	float pulse = 0.8 + 0.2 * sin(TIME * (2.2 + 9.0 * charge));
	float field = dot(point, vec3(1.7, 1.1, 0.6));
	float wave = sin(9.0 * field - TIME * 2.6 + 1.6 * sin(point.z * 11.0 + TIME));
	float veins = pow(1.0 - abs(wave), 9.0) * smoothstep(0.3, 1.0, power + charge * 0.5);
	float glint = pow(max(0.0, cos(field * 1.55 - TIME * 1.15)), 90.0);
	vec3 hot = mix(tint.rgb, vec3(1.0), 0.55);
	ALBEDO = tint.rgb * (rim * (0.35 + 0.95 * power) * pulse + veins * (0.10 + 0.25 * power))
		+ hot * glint * (0.16 + 0.34 * power)
		+ tint.rgb * charge * (0.06 + 0.12 * power + rim * 0.7);
	ALPHA = 0.85;
}
