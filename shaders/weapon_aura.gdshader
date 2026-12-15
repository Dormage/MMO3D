shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled;

uniform vec4 tint : source_color;
uniform float tier;
varying vec3 point;

void vertex() {
	point = VERTEX;
}

void fragment() {
	float height = abs(point.y);
	float field = dot(point, vec3(1.7, 1.0, 0.6));
	float pulse = 0.82 + 0.18 * sin(TIME * 3.2);
	float rim = pow(1.0 - clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0), 2.0);
	float wave = sin(13.0 * field - TIME * 5.0 + 1.3 * sin(point.z * 24.0 + TIME * 2.0));
	float veins = pow(1.0 - abs(wave), 5.0);
	float glint = pow(max(0.0, cos(field * 4.0 - TIME * 3.8)), 48.0);
	float power = (tier - 1.0) / 5.0;
	float hot = (veins * 0.7 + glint) * power;
	ALBEDO = tint.rgb * (0.25 + power * (rim + 0.38) * pulse) + mix(tint.rgb, vec3(1.0), 0.55) * hot;
	ALPHA = mix(0.18, 0.9, smoothstep(0.06, 0.32, length(point))) * (0.32 + power * 0.68);
}
