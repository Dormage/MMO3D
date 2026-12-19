shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
// Generic breath sheet for the black dragon family.  Geometry is a crossed
// three-plane jet along +Z, with UV.x running from the muzzle to the tip.
uniform vec4 primary : source_color = vec4(0.62, 0.34, 1.0, 1.0);
uniform vec4 secondary : source_color = vec4(0.08, 0.03, 0.22, 1.0);
uniform vec4 hot : source_color = vec4(0.95, 0.82, 1.0, 1.0);
uniform float phase = 0.0;
uniform float power = 1.0;
uniform float seed = 0.0;
uniform int style = 0; // 0 void, 1 fire, 2 frost, 3 thunder

float hash21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = hash21(i);
	float b = hash21(i + vec2(1.0, 0.0));
	float c = hash21(i + vec2(0.0, 1.0));
	float d = hash21(i + vec2(1.0, 1.0));
	return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

void fragment() {
	float u = UV.x;
	float v = UV.y * 2.0 - 1.0;
	float start_fade = smoothstep(0.0, 0.055, u);
	float tail_fade = 1.0 - smoothstep(0.82, 1.0, u);
	float taper = mix(0.28, 1.0, smoothstep(0.0, 0.55, u)) * (1.0 - 0.14 * u);
	float edge = abs(v) / taper;
	vec2 flow_uv = vec2(u * 4.7 - phase * 5.4 + seed, v * 2.1 + seed * 0.63);
	float flow = vnoise(flow_uv) * 0.64 + vnoise(flow_uv * 2.17 + 19.1) * 0.36;
	float vein = 0.0;
	vec3 colour = primary.rgb;
	float silhouette = 0.0;

	if (style == 0) {
		// Void: a dark heart wrapped in torn violet filaments.
		vein = exp(-11.0 * abs(flow - 0.46));
		float tear = exp(-17.0 * abs(abs(v) - 0.35 * taper + 0.1 * (flow - 0.5)));
		silhouette = (1.0 - smoothstep(0.3, 1.0, edge + 0.17 * (flow - 0.5))) * 0.86;
		colour = secondary.rgb * (0.44 + 0.22 * flow)
			+ primary.rgb * (vein * 0.92 + tear * 0.8)
			+ hot.rgb * (vein * vein * 0.5);
	} else if (style == 1) {
		// Ember breath: rolling oxygen-rich tongues and a compact yellow core.
		float curl = 0.14 * sin(u * 13.0 - phase * 13.0 + seed * 3.1)
			+ 0.08 * sin(u * 29.0 + phase * 8.0);
		float warp = abs(v - curl * (0.3 + u));
		float tongue = 1.0 - smoothstep(0.24, 0.89, warp / taper + 0.24 * (flow - 0.5));
		float core = exp(-14.0 * warp * warp) * (0.55 + 0.45 * flow);
		silhouette = tongue * 0.9;
		colour = secondary.rgb * (0.62 + 0.25 * flow) + primary.rgb * tongue * 1.3
			+ hot.rgb * core * 1.45;
	} else if (style == 2) {
		// Frost breath: a crisp, faceted stream with slush cores.
		float facet = abs(sin(v * 11.0 + sin(u * 17.0 - phase * 9.0) * 1.25 + flow * 4.0));
		float rime = 1.0 - smoothstep(0.31, 0.9, edge + 0.12 * (facet - 0.5));
		float core = exp(-18.0 * pow(abs(edge - 0.24), 2.0)) * (0.4 + 0.6 * vein);
		silhouette = rime * (0.72 + 0.2 * facet);
		colour = secondary.rgb * (0.55 + 0.25 * facet) + primary.rgb * rime * 1.12
			+ hot.rgb * (core + 0.16 * facet);
	} else {
		// Thunder breath: a violent white ribbon in a blue corona.
		float jag = abs(v - 0.34 * sin(u * 21.0 - phase * 38.0 + seed * 7.0)
			- 0.17 * sin(u * 43.0 + phase * 21.0));
		float bolt = exp(-90.0 * jag * jag);
		float halo = exp(-11.0 * jag * jag) * 0.72;
		float fork = exp(-95.0 * abs(v - 0.31 * sin(u * 27.0 + phase * 31.0)));
		silhouette = (bolt + halo * 0.4) * (1.0 - 0.35 * smoothstep(0.7, 1.0, edge));
		colour = secondary.rgb * (0.42 + halo) + primary.rgb * (bolt + halo * 0.6)
			+ hot.rgb * (bolt * 1.22 + fork * 0.75);
	}

	float alpha = silhouette * start_fade * tail_fade * power;
	// Crossed sheets add together at the core. Preserve the elemental hue.
	ALBEDO = colour * (style == 0 ? 1.24 : .69) * (.78+.22*power);
	ALPHA = clamp(alpha, 0.0, 1.0);
}
