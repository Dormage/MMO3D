shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;

uniform sampler2D vapor : repeat_enable, filter_linear_mipmap;
uniform float plume_time = -1.0;
varying float age;
varying float phase;

void vertex() {
	// Moving billboards share a curling plume from the brass bowl.
	float t = plume_time < 0.0 ? TIME : plume_time;
	phase = INSTANCE_CUSTOM.x * TAU;
	age = fract(t * 0.33 + INSTANCE_CUSTOM.x);
	float width = 0.094 + age * 0.43;
	vec3 center = vec3(age * (0.32 + 0.14 * sin(age * 8.0 + t * (TAU * 0.26))),
			age * 1.12, age * 0.13 * cos(age * 9.0 + t * (TAU * 0.21)));
	float a = phase + age * 2.3;
	vec2 corner = mat2(vec2(cos(a), sin(a)), vec2(-sin(a), cos(a))) * VERTEX.xy;
	VERTEX = (MODELVIEW_MATRIX * vec4(center, 1.0)).xyz + vec3(corner * width * length(MODEL_MATRIX[0].xyz), 0.0);
	POSITION = PROJECTION_MATRIX * vec4(VERTEX, 1.0);
}

void fragment() {
	float cloud = texture(vapor, UV * 0.43 + vec2(phase, age * 0.23)).r;
	ALBEDO = vec3(0.94, 0.91, 1.0);
	ALPHA = (1.0 - smoothstep(0.05, 0.49, length(UV - 0.5))) * (0.21 + 0.58 * cloud)
			* smoothstep(0.0, 0.06, age) * (1.0 - smoothstep(0.18, 1.0, age));
}
