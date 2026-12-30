shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled;

#include "res://shaders/glow_coverage.gdshaderinc"
uniform vec4 tint : source_color;
uniform float tier;
uniform bool shield = false;
varying vec3 point;

void vertex() {
	point = VERTEX;
}

void fragment() {
	float field = dot(point, vec3(1.7, 1.0, 0.6));
	float pulse = tier >= 5.0 ? 0.86 + 0.42 * sin(TIME * 4.8) : 0.86;
	float rim = pow(1.0 - clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0), 2.0);
	float wave = sin(13.0 * field - TIME * 5.0 + 1.3 * sin(point.z * 24.0 + TIME * 2.0));
	float veins = pow(1.0 - abs(wave), 5.0);
	float glint = pow(max(0.0, cos(field * 4.0 - TIME * 3.8)), 48.0);
	float power = (tier - 1.0) / 5.0;
	float hot = (veins * 0.7 + glint) * power;
	vec3 hue = tint.rgb;
	if (tier >= 6.) {
		float surge = smoothstep(0.38,0.94,sin(field*6.-TIME*3.2));
		hue = mix(hue,vec3(0.28,0.14,1.),surge);
	}
	ALBEDO = hue * (0.25 + power * (rim + 0.38) * pulse) + mix(hue, vec3(1.0), 0.55) * hot;
	float mask = mix(0.18, 0.82, smoothstep(0.06, 0.32, length(point)));
	// Keep the plate legible. Sweep the ward through raised filigree
	// and jewel settings, leaving timber and enamel in their own colours.
	if (shield) {
		mask = .024 + UV.y * (.27 + .42*power);
	}
	ALPHA = mask * (0.32 + power * 0.68);
	vec3 light_out = ALBEDO;
	float alpha_out = ALPHA;
	cover(light_out,alpha_out);
	ALBEDO = light_out;
	ALPHA = alpha_out;
}
