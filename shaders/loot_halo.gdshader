shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;
uniform vec4 tint : source_color;
void fragment() {
	vec2 p = UV*2.-1.;
	float d = length(p);
	float pulse = 0.5+0.5*sin(TIME*3.6);
	float ring = 1.-smoothstep(0.008,0.058,abs(d-0.64-0.045*pulse));
	float turn = atan(p.y,p.x+0.00001)*3.-TIME*3.4;
	float spark = pow(max(0.,cos(turn)),10.);
	ALBEDO = tint.rgb*(0.83+0.4*pulse) + vec3(1.,0.87,0.55)*spark*ring;
	ALPHA = (1.-smoothstep(0.2,1.,d))*0.85 + ring*(0.37+spark);
}
