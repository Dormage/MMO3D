shader_type spatial;
render_mode depth_draw_opaque, cull_disabled, diffuse_burley, specular_schlick_ggx;

// Violet, blue and pale quartz share a mineral field in world space so the
// growth bands continue across UV seams and from a shaft into its pale tip.
uniform bool vault = false;
uniform vec3 body_color = vec3(0.18, 0.075, 0.42);
uniform vec3 deep_color = vec3(0.025, 0.010, 0.075);
uniform vec3 rim_color = vec3(0.63, 0.43, 1.0);
uniform vec3 glow_color = vec3(0.32, 0.085, 1.0);
uniform float emission_base = 0.24;
uniform float emission_edge = 0.85;
uniform float shimmer = 0.14;
uniform float shimmer_speed = 0.52;
uniform float sweep_strength = 0.22;

varying vec3 world_pos;
varying vec3 world_normal;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = MODEL_NORMAL_MATRIX * NORMAL;
}

float mineral_hash(vec3 cell) {
	vec3 p = fract(cell * vec3(0.1031, 0.11369, 0.13787));
	p += dot(p, p.yzx + 19.19);
	return fract((p.x + p.y) * p.z);
}

// Interpolate linearly inside each tetrahedron. Unlike smooth cloud noise,
// the boundaries of these layers form planes with sharp changes of slope.
float mineral(vec3 p) {
	vec3 cell = floor(p);
	vec3 f = fract(p);
	vec3 order = step(f.yzx, f);
	vec3 first = order * (1.0 - order.zxy);
	vec3 second = 1.0 - order.zxy * (1.0 - order);
	float high = max(f.x, max(f.y, f.z));
	float low = min(f.x, min(f.y, f.z));
	float mid = f.x + f.y + f.z - high - low;
	vec4 corners = vec4(mineral_hash(cell), mineral_hash(cell + first),
			mineral_hash(cell + second), mineral_hash(cell + 1.0));
	return dot(corners, vec4(1.0 - high, high - mid, mid - low, low));
}

// Keep thin inclusions stable when the camera pulls back.
float vein(float distance_to_plane, float width) {
	float pixel = max(fwidth(distance_to_plane), 0.0001);
	return (1.0 - smoothstep(0.0, width + pixel, abs(distance_to_plane)))
			* width / (width + pixel);
}

void fragment() {
	vec3 n = normalize(world_normal);
	vec3 view = normalize(CAMERA_POSITION_WORLD - world_pos);
	float facing = abs(dot(n, view));
	float rim = pow(max(1.0 - facing, 0.0), 3.0);
	float h = clamp(UV.y, 0.0, 1.0);
	// The last 14% of each facet tapers to a single vertex at U = 0.5.
	float half_width = min(0.5, (1.0 - h) / 0.28);
	// Batched columns encode sapphire mix, facet light and remaining
	// width in RGB. Keep the backdrop dimmer than the small growths.
	vec3 tint = glow_color;
	vec3 edge = rim_color;
	float gain = 1.0;
	if (vault) {
		half_width = 0.5 * COLOR.b;
		tint = mix(vec3(0.35, 0.10, 0.94), vec3(0.055, 0.35, 1.0), COLOR.r);
		edge = mix(vec3(0.74, 0.48, 1.0), vec3(0.36, 0.76, 1.0), COLOR.r);
		gain = 0.38 + 0.44 * COLOR.g;
	}
	float bevel = vein(half_width - abs(UV.x - 0.5), 0.035);

	// Fixed growth layers on the surface, and a second cut slightly under
	// the surface. Only the buried facets shift with the viewing angle.
	vec3 p = world_pos * (vault ? 0.54 : 1.0);
	float cut = mineral(vec3(p.x + p.z * 0.41, p.y * 0.64, p.z - p.x * 0.32));
	vec3 inside = p + refract(-view, n, 0.65) * 0.28;
	float inclusion = mineral(inside * vec3(2.7, 1.4, 2.7));
	float grain = mineral(p * vec3(7.5, 3.8, 7.5));
	float layer = dot(p, vec3(0.42, 0.94, -0.31)) + 0.98 * cut + 0.08 * grain;
	float strata = fract(layer);
	float seam = vein(strata - 0.48, 0.023) + 0.45 * vein(strata - 0.59, 0.012);
	float fracture = vein(inclusion - 0.54, 0.024) * smoothstep(0.34, 0.7, cut);
	float band = smoothstep(0.20, 0.49, strata) * (1.0 - smoothstep(0.50, 0.84, strata));
	float facet = 0.5 + 0.5 * dot(n, normalize(vec3(0.64, 0.38, 0.66)));
	float depth = clamp(0.17 + 0.45 * h + 0.34 * facet + 0.52 * (cut - 0.5)
			+ 0.10 * band + 0.45 * (inclusion - 0.5) + 0.09 * (grain - 0.5), 0.0, 1.0);
	vec3 body = mix(deep_color, body_color, depth * depth);
	ALBEDO = (vault ? mix(deep_color, tint * 0.28, depth) : body) * (0.32 + 0.24 * inclusion);
	ROUGHNESS = (vault ? 0.40 : 0.20) + 0.21 * cut + 0.09 * band;
	SPECULAR = vault ? 0.07 : 0.38;

	float pulse = 1.0 + shimmer * sin(TIME * shimmer_speed + dot(p, vec3(0.11, 0.06, 0.17)));
	vec3 reflection = reflect(-view, n);
	float sweep = pow(max(0.0, dot(reflection, normalize(vec3(
			sin(TIME * 0.33), 0.48, cos(TIME * 0.33))))), 12.0);
	float shine = seam * (0.03 + 0.25 * inclusion) + fracture * 0.36;
	float flecks = smoothstep(0.79, 0.96, grain) * (0.13 + 0.8 * sweep);
	float crown = smoothstep(0.55, 1.0, h);
	vec3 gem = mix(tint, edge, (vault ? 0.48 : 0.76) * crown);
	vec3 inner = gem * emission_base * (0.41 + 1.22 * depth * depth);
	vec3 highlights = edge * (rim * emission_edge * 0.62 + shine + flecks
			+ bevel * (0.18 + 0.44 * h + sweep)
			+ sweep * sweep_strength * (0.55 + 2.0 * shine));
	EMISSION = (inner + highlights) * pulse * gain;
}
