shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled, diffuse_burley, specular_schlick_ggx;

// Stylised crystalline mineral used by the lair shards.  The low-poly facets
// carry the silhouette; the shader gives them a dark body, a bright Fresnel
// edge and a slow internal shimmer so they do not read as flat neon cones.

uniform vec3 body_color = vec3(0.18, 0.075, 0.42);
uniform vec3 deep_color = vec3(0.025, 0.010, 0.075);
uniform vec3 rim_color = vec3(0.63, 0.43, 1.0);
uniform vec3 glow_color = vec3(0.32, 0.085, 1.0);
uniform float height_min = 0.0;
uniform float height_max = 15.0;
uniform float emission_base = 0.24;
uniform float emission_edge = 0.85;
uniform float shimmer = 0.14;
uniform float shimmer_speed = 0.52;
uniform float sweep_strength = 0.22;

varying vec3 world_pos;
varying vec3 world_normal;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec3 n = normalize(world_normal);
	vec3 view = normalize(CAMERA_POSITION_WORLD - world_pos);
	float facing = clamp(dot(n, view), 0.0, 1.0);
	float rim = pow(1.0 - facing, 2.25);

	float h = clamp((world_pos.y - height_min) / max(height_max - height_min, 0.001), 0.0, 1.0);
	float band = 0.5 + 0.5 * sin(world_pos.y * 1.85
		+ sin(world_pos.x * 1.13 + world_pos.z * 0.91) * 1.35
		+ TIME * 0.28);
	float grain = 0.5 + 0.5 * sin(world_pos.x * 4.7 + world_pos.z * 3.9
		+ world_pos.y * 2.6 + 0.7);
	float pulse = 1.0 + shimmer * (
		0.64 * sin(TIME * shimmer_speed + world_pos.x * 0.11 + world_pos.z * 0.17)
		+ 0.36 * sin(TIME * shimmer_speed * 2.35 + world_pos.z * 0.23 + 1.7));

	vec3 body = mix(deep_color, body_color, smoothstep(0.02, 0.92, h));
	body *= 0.88 + 0.16 * band + 0.07 * grain;
	ALBEDO = body;
	ROUGHNESS = 0.17 + 0.10 * rim;
	METALLIC = 0.0;
	SPECULAR = 0.64;

	// Cool edge light plus a height-graded inner glow.  The inner term is
	// modulated by the facet normal against a fixed "inner light" direction
	// so adjacent faces of a low-poly shard keep distinct values.
	float core = smoothstep(0.0, 0.9, h);
	float facet = max(dot(n, normalize(vec3(0.28, 0.78, 0.35))), 0.0);
	float facet_gain = 0.72 + 0.58 * facet;
	vec3 edge = rim_color * rim * rim;
	vec3 inner = glow_color * (
		emission_base * (0.50 + 0.50 * core)
		+ 0.62 * core + 0.035 * band + 0.025 * grain
	) * facet_gain;
	// A slow moving facet highlight makes a static cluster read as if light is
	// travelling through the mineral.  It only changes emission, never shape or
	// collision, and costs a few ALU instructions.
	vec3 sweep_dir = normalize(vec3(
		sin(TIME * 0.33 + world_pos.y * 0.17), 0.78,
		cos(TIME * 0.29 + world_pos.x * 0.21)));
	float sweep = pow(max(dot(n, sweep_dir), 0.0), 5.0)
		* (0.65 + 0.35 * sin(TIME * 0.41 + world_pos.z * 0.22));
	EMISSION = (edge * emission_edge + inner
		+ rim_color * sweep * sweep_strength) * pulse;
}
