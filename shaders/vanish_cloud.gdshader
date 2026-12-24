shader_type spatial;
render_mode unshaded, depth_draw_never, cull_disabled, shadows_disabled;

uniform float age = 0.0;

void vertex() {
	vec4 centre = VIEW_MATRIX * MODEL_MATRIX[3];
	centre.xy += VERTEX.xy * length(MODEL_MATRIX[0].xyz);
	POSITION = PROJECTION_MATRIX * centre;
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float edge = length(p) + 0.07 * sin(7.0*p.x + age*4.0) * cos(8.0*p.y - age*3.0);
	float density = 1.0 - smoothstep(0.20, 0.91, edge);
	float light = smoothstep(-0.65, 0.55, -p.y - p.x * 0.3);
	ALBEDO = mix(vec3(0.40, 0.36, 0.56), vec3(0.89, 0.90, 1.0), light);
	ALPHA = density * 0.76 * (1.0 - smoothstep(0.09, 1.0, age));
}
