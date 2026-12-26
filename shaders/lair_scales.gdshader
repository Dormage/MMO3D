shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;

// Keep the painted relief legible even when the dragon leaves the spotlight.
// The wave follows skin UVs, so it travels with the wing during a downstroke.
uniform sampler2D hide_map : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D relief : hint_normal, filter_linear_mipmap;
uniform sampler2D polish : hint_default_white, filter_linear_mipmap;
uniform vec3 ember;
uniform vec3 crest;
uniform float charge;
uniform float extinguish;
uniform float ash;
uniform float plate;
uniform int element;
uniform int section; // scale, breastplate, membrane, horn

void fragment() {
	vec3 hide = texture(hide_map, UV).rgb;
	vec3 detail = texture(relief, UV).rgb;
	float gloss = texture(polish, UV).g;
	float rim = pow(1.0 - clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0), 2.8);
	float grain = max(hide.r, max(hide.g, hide.b));
	float phase = UV.y * 22.0 + UV.x * 9.0 + dot(detail.xy,vec2(4.0,3.0));
	float wave = 0.5 + 0.5*sin(phase - TIME*2.2);
	float vein = smoothstep(0.82,1.0,wave);
	ROUGHNESS = clamp(0.53 + gloss*0.30,0.53,0.83);
	SPECULAR = 0.24;
	NORMAL_MAP = detail;
	NORMAL_MAP_DEPTH = 0.94;
	if (element == 0) {
		float pattern = clamp(grain*3.1 + 0.31 + (detail.g-0.5)*0.45,0.12,1.0);
		vec3 tint = mix(ember,crest,clamp(0.65*rim + 0.3*vein + 0.3*grain,0.0,1.0));
		float glow = (0.52 + 0.21*wave + 0.26*vein + charge*0.52)*plate;
		// Compress highlights on the broad black scales under the key light.
		vec3 obsidian = hide/(1.0+1.3*hide);
		ALBEDO = obsidian*.88 + tint*pattern*plate*0.13;
		EMISSION = obsidian*0.68 + tint*(pattern*glow + rim*(0.37+plate*0.32+charge*0.25));
	} else {
		// Dark nacre between luminous ridges. Both masks are taken from the
		// painted hide so they stay fixed to the scales as the rig deforms.
		float ink = OUTPUT_IS_SRGB ? grain : sqrt(grain);
		float edge = smoothstep(.075,.31,length(detail.xy-vec2(.5)));
		float ridge = smoothstep(.22,.41,ink) * (.32+.68*edge);
		float flare = wave;
		if (element == 2) {
			flare = .4+.6*pow(wave,4.0);
		} else if (element == 3) {
			flare = .22+.78*smoothstep(.84,1.,sin(phase*.5-TIME*6.));
		}
		if (section == 1) {
			ridge = .45*edge*edge + .14*smoothstep(.15,.26,ink);
		} else if (section == 2) {
			ridge = .29*smoothstep(.063,.148,ink) + .26*edge*edge;
		} else if (section == 3) {
			ridge = .14+.38*edge;
		}
		float pulse = (.46+.42*flare+charge*.72);
		vec3 obsidian = vec3(.06,.064,.089) + vec3(.19,.21,.26)*ink;
		vec3 tint = mix(ember,crest,clamp(.17*flare+.42*charge+.35*rim,0.,1.));
		float light = (ridge*pulse + rim*(.20+.13*plate) + .022*plate + .045*charge);
		ALBEDO = obsidian + hide*.11;
		EMISSION = obsidian*.52 + tint*light;
		ROUGHNESS = .46+.29*gloss;
		SPECULAR = .17;
	}
	EMISSION *= 1.0-.89*extinguish;
	ALBEDO *= 1.0-.38*extinguish;
	if (ash>0.) {
		float edge = .48 + .22*sin(UV.y*33.+detail.g*2.) + .22*sin(UV.x*41.+grain*3.) - ash*1.1;
		if (edge<0.) { discard; }
		EMISSION += crest*(1.-smoothstep(0.,.065,edge))*1.4;
	}
}
