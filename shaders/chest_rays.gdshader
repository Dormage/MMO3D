shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, depth_test_disabled, cull_disabled, shadows_disabled;
// Camera-facing sunburst behind the lid as it bursts open.
uniform vec4 tint : source_color;
uniform float power = 0.0;
uniform float count = 7.0;

void vertex() {
	float size = length(MODEL_MATRIX[0].xyz);
	vec4 centre = VIEW_MATRIX * MODEL_MATRIX[3];
	centre.xy += VERTEX.xy * size;
	POSITION = PROJECTION_MATRIX * centre;
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float a = atan(p.y, p.x);
	float rays = pow(0.5 + 0.5 * cos(a * count + TIME * 0.9), 5.0) + 0.7 * pow(0.5 + 0.5 * cos(a * (count + 4.0) - TIME * 0.6 + 1.3), 7.0);
	float glow = pow(max(0.0, 1.0 - r), 3.0);
	float light = (glow * 1.3 + rays * pow(max(0.0, 1.0 - r), 1.9) * 0.75) * power;
	ALBEDO = mix(tint.rgb, vec3(1.0, 0.95, 0.85), clamp(glow * 0.9, 0.0, 0.8)) * light;
	ALPHA = clamp(light, 0.0, 1.0);
}
