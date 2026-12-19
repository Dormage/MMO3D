shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
// Camera-facing singularity / elemental core.  The same spiral language is
// shared by the adult's cataclysm and the whelps' nova charges; palettes carry
// the elemental identity.
uniform vec4 deep : source_color = vec4(0.025, 0.008, 0.09, 1.0);
uniform vec4 bright : source_color = vec4(0.48, 0.20, 1.0, 1.0);
uniform vec4 hot : source_color = vec4(0.95, 0.84, 1.0, 1.0);
uniform float phase = 0.0;
uniform float force = 1.0;
uniform int style = 0;

void vertex() {
	vec3 center = MODELVIEW_MATRIX[3].xyz;
	center.xy += VERTEX.xy * length(MODEL_MATRIX[0].xyz);
	POSITION = PROJECTION_MATRIX * vec4(center, 1.0);
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float d = length(p);
	float a = atan(p.y, p.x + 0.00001);
	float t = phase * 11.0;
	float twist = a * 3.0 + 8.5 * d - t;
	float spiral = sin(twist + 0.55 * sin(twist * 2.0 + t * 0.37) + 0.34 * sin(5.0 * a + t * 0.6));
	float arms = exp(-9.0 * abs(spiral));
	float skin = abs(d - 0.48 - 0.045 * spiral - 0.028 * sin(7.0 * a - t));
	float veil = exp(-skin * 10.0);
	float wire = exp(-skin * 71.0);
	float core = exp(-6.5 * d);
	float halo = exp(-abs(d - 0.72 - 0.075 * sin(3.0 * a + t + 6.0 * d)) * 30.0);
	float glint = exp(-abs(p.y) * 68.0) * (1.0 - d) * smoothstep(0.30, 0.51, d);
	float fleck = 0.0;
	if (style == 2) {
		// Frost cabochon: crisp shard teeth instead of soft spiral arms.
		fleck = exp(-54.0 * abs(fract(a / 6.2831853 * 9.0 + d * 1.7) - 0.5)) * smoothstep(0.18, 0.48, d);
	} else if (style == 3) {
		// Thunder core: broken radial filaments.
		fleck = exp(-58.0 * abs(sin(a * 7.0 + t * 1.7) * d - 0.38));
	}
	vec3 hue = deep.rgb * (0.55 + 0.35 * core)
		+ bright.rgb * (arms * 0.82 + veil * 0.8)
		+ hot.rgb * (wire * 0.9 + core * 0.85 + halo * 0.42 + fleck * 0.85);
	if (style == 0) {
		// Preserve a readable dark event horizon inside the bright corona.
		hue *= 0.62 + 0.58 * smoothstep(0.12, 0.62, d);
	}
	float alpha = clamp(1.0 - smoothstep(0.40, 0.5, d) + veil + arms * (1.0 - d)
		+ glint + halo * 0.45 + fleck * 0.7, 0.0, 1.0)
		* (1.0 - smoothstep(0.79, 1.0, d)) * force;
	ALBEDO = hue * 1.15;
	ALPHA = alpha;
}
