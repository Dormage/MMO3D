shader_type spatial;
render_mode unshaded, cull_disabled;

void fragment() {
	float pulse = 0.5 + 0.5 * sin(TIME * 4.0 - VERTEX.y * 3.0);
	float core = pow(abs(dot(NORMAL, VIEW)), 3.0);
	ALBEDO = mix(vec3(0.005,0.22,0.34), vec3(0.025,1.0,0.73), core + pulse * 0.28);
	EMISSION = vec3(0.01,0.55,0.34) * (0.6 + pulse);
}
