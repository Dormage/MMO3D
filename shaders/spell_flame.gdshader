shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled;
uniform float phase;
uniform vec3 outward;
varying float visibility;

float hash(vec2 p) {
	return fract(sin(dot(mod(p, 127.0), vec2(41.3, 289.1))) * 4321.678);
}

float noise(vec2 p) {
	vec2 f = fract(p);
	f = f*f*(3.0 - 2.0*f);
	vec2 i = floor(p);
	return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),
	           mix(hash(i+vec2(0,1)),hash(i+vec2(1)),f.x), f.y);
}

void vertex() {
	// Keep each plume upright and broad enough to read from the overhead camera.
	visibility = 1.0 - 0.62 * smoothstep(0.0,0.42,dot(outward,INV_VIEW_MATRIX[2].xyz));
	vec3 up = MODEL_MATRIX[1].xyz;
	vec3 right = normalize(cross(up,INV_VIEW_MATRIX[2].xyz)) * length(MODEL_MATRIX[0].xyz);
	vec3 world = MODEL_MATRIX[3].xyz + up * VERTEX.y + right * VERTEX.x;
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(world,1.0);
}

void fragment() {
	vec2 p = vec2(UV.x * 2.0 - 1.0,1.0 - UV.y);
	vec2 flow = p * vec2(2.2,3.8) - vec2(phase, TIME * 3.8);
	float turbulence = noise(flow) * 0.63 + noise(flow * 2.3) * 0.37;
	float x = p.x + 0.19 * p.y * sin(phase + TIME * 7.0 - p.y * 8.0);
	float fuel = 1.02 - 1.2 * p.y - abs(x) * 0.8 + (turbulence - 0.5) * 1.14;
	vec3 flame = mix(vec3(1.05,0.038,0.004),vec3(1.8,0.45,0.01),smoothstep(0.06,0.47,fuel));
	ALBEDO = mix(flame,vec3(2.2,1.9,0.64),smoothstep(0.44,0.85,fuel));
	ALPHA = smoothstep(0.00,0.22,fuel) * (1.0 - smoothstep(0.68,1.0,abs(p.x)))
		* smoothstep(0.03,0.17,p.y) * (1.0 - smoothstep(0.86,1.0,p.y)) * 0.88 * visibility;
}
