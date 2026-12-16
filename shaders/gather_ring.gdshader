shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
uniform vec3 tint : source_color;
uniform float health = 1.0;
void fragment() {
	vec2 p = UV*2.0-1.0;
	float r = length(p);
	float a = atan(p.x,p.y)/6.2831853+0.5;
	float arc = smoothstep(0.018,0.07,abs(fract(a*10.0)-0.5));
	float ring = 1.0-smoothstep(0.018,0.054,abs(r-0.795));
	float inner = 1.0-smoothstep(0.0,0.022,abs(r-0.71));
	float pulse = 0.5+0.5*cos(6.2831853*(a*3.0-TIME*.55));
	float intensity = mix(0.13,1.0,step(a,health));
	ALBEDO = tint*(1.1+pulse*.54)*intensity;
	ALPHA = (ring*arc+inner*.55+.21*(1.0-smoothstep(.03,.19,abs(r-.78))))*.94;
}
