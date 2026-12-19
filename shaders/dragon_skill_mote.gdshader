shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
// Tiny camera-facing skill particle.  Shape is selected per element so frost
// uses sharp shards, fire/void use hot embers, and thunder uses streaks.
uniform vec4 tint : source_color = vec4(1.0, 1.0, 1.0, 1.0);
uniform vec4 hot : source_color = vec4(1.0, 1.0, 1.0, 1.0);
uniform float intensity = 1.0;
uniform int shape = 0;
varying float seed;

void vertex() {
	seed = float(INSTANCE_ID) * 2.39996;
	vec4 centre = VIEW_MATRIX * MODEL_MATRIX[3];
	float size = length(MODEL_MATRIX[0].xyz);
	centre.xy += VERTEX.xy * size;
	POSITION = PROJECTION_MATRIX * centre;
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float d = length(p);
	float alpha = 0.0;
	vec3 colour = tint.rgb;
	float pulse = 0.78 + 0.22 * sin(seed + TIME * 7.0);
	if (shape == 0) {
		float glow = pow(max(1.0 - d, 0.0), 2.7);
		colour = mix(tint.rgb, hot.rgb, glow * 0.65);
		alpha = glow;
	} else if (shape == 1) {
		float diamond = abs(p.x) * 1.35 + abs(p.y);
		float body = 1.0 - smoothstep(0.32, 0.94, diamond);
		float rim = exp(-48.0 * abs(diamond - 0.66));
		colour = mix(tint.rgb, hot.rgb, body * 0.6);
		alpha = body + rim * 0.35;
	} else if (shape == 2) {
		float streak = exp(-38.0 * p.x * p.x) * (1.0 - smoothstep(0.18, 0.96, abs(p.y)));
		alpha = streak;
		colour = mix(tint.rgb, hot.rgb, streak * 0.6);
	} else {
		float dark = 1.0 - smoothstep(0.28, 0.88, d);
		alpha = dark * 0.55;
		colour = mix(vec3(0.008, 0.004, 0.016), tint.rgb, 0.50);
	}
	ALBEDO = colour;
	ALPHA = clamp(alpha, 0.0, 1.0) * pulse * intensity * COLOR.a;
}
