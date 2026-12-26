shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_schlick_ggx;

uniform int kind;
uniform float blink;
uniform vec2 pulse;
varying vec3 local_point;

void vertex() {
	local_point = VERTEX;
	if(kind==2) VERTEX += NORMAL*(.034*pulse.y+.053*max(0.,blink));
}

void fragment() {
	float rim = 1.0 - abs(dot(VIEW, NORMAL));
	float wave = dot(local_point, vec3(.34, 1., .57));
	float wake = max(0., 1. - abs(wave - (pulse.x * 8. - .8)) * .96);
	vec3 flame = vec3(.026,1.,.72);
	if (kind==2) {
		// Narrow to black, then flare white independently of the cast light.
		float light = clamp(1.+blink,0.,1.);
		float flash = max(0.,blink);
		ALBEDO = vec3(.005,.019,.014)*light;
		EMISSION = light*(vec3(.29,1.,.026)*(1.12+9.*pulse.y)+vec3(.86,1.,.48)*flash*7.);
		ROUGHNESS = .65;
	} else if (kind==3) {
		ALBEDO = vec3(.028,.16,.005);
		EMISSION = vec3(.31,1.,.031)*(.71+2.6*pulse.y+.33*sin(wave*5.-TIME*7.));
		ROUGHNESS = .23;
	} else if (kind==1) {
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
