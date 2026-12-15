shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;

uniform vec4 tint : source_color;
uniform bool spark = false;
uniform float intensity = 1.0;
varying float seed;

void vertex() {
	seed = float(INSTANCE_ID) * 2.39996;
	float size = length(MODEL_MATRIX[0].xyz);
	vec4 centre = VIEW_MATRIX * MODEL_MATRIX[3];
	centre.xy += VERTEX.xy * size * (0.91 + 0.09 * sin(seed + TIME * 4.0));
	POSITION = PROJECTION_MATRIX * centre;
}

void fragment() {
	vec2 p = abs(UV * 2.0 - 1.0);
	float radius = length(p);
	float pulse = 0.76 + 0.24 * sin(seed + TIME * 3.5);
	float glow = pow(max(1.0 - radius, 0.0), 2.6);
	if (spark) {
		float rays = max(0.0, 1.0 - sqrt(p.x) - sqrt(p.y));
		ALBEDO = mix(tint.rgb, vec3(1.0, 0.91, 0.68), glow);
		ALPHA = min(1.0, 2.5 * rays + glow * 0.65) * pulse * COLOR.a;
	} else {
		ALBEDO = tint.rgb;
		ALPHA = glow * pulse * intensity;
	}
}
