shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_schlick_ggx;

uniform bool spirit;
uniform vec2 pulse;
varying vec3 local_point;

void vertex() {
	local_point = VERTEX;
}

void fragment() {
	float rim = 1.0 - abs(dot(VIEW, NORMAL));
	float wave = dot(local_point, vec3(.34, 1., .57));
	float wake = max(0., 1. - abs(wave - (pulse.x * 8. - .8)) * .96);
	vec3 flame = vec3(.026,1.,.72);
	if (spirit) {
		float beat = .5 + .5 * sin(TIME * 3.4 - wave * 4.);
		ALBEDO = vec3(.01,.13,.16);
		EMISSION = mix(vec3(.006,.22,.33),flame,(1.-rim)*(1.-rim))
			* (1.1 + beat*.61 + 2.4*pulse.y) + vec3(.68,1.,.93)*wake*pulse.y;
		ROUGHNESS = .24;
	} else {
		// Projected UVs stay on the bone even when the wrist rolls.
		float wear = sin(UV.y*42.+sin(UV.x*31.)*3.) * sin(97.*UV.x+11.*UV.y);
		ALBEDO = mix(vec3(.42,.215,.126), vec3(.91,.78,.56), .7+.18*wear);
		EMISSION = flame * (.08+1.6*pulse.y) * (wake*.53+rim*rim*.59);
		ROUGHNESS = .56;
	}
}
