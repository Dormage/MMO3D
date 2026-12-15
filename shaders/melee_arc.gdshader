shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled;
uniform vec4 tint : source_color;
uniform float gain = 1.0;
uniform float rank;
void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float taper = smoothstep(-0.54,0.86,p.y);
	float d = length(p) - 0.88;
	float width = (0.095 + rank * 0.024) * taper;
	float core = 1.0 - smoothstep(0.0,0.055,abs(d));
	float body = 1.0 - smoothstep(0.0,width + 0.001,abs(d));
	float echo = rank >= 4.0 ? 1.0 - smoothstep(0.0,0.018,abs(d + width * 1.36)) : 0.0;
	ALBEDO = tint.rgb * 1.6 + vec3(1.0,0.94,0.74) * (core + echo);
	ALPHA = clamp(body + echo * 0.86,0.0,1.0) * taper * gain * (1.0-smoothstep(0.9,1.0,length(p)));
}
