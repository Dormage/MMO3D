shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, shadows_disabled;
uniform vec4 tint : source_color;
uniform float rank;
varying vec3 local;
void vertex() {
	local = VERTEX;
	VERTEX += NORMAL * (0.004 + rank * 0.0015);
}
void fragment() {
	float edge = pow(1.0 - abs(dot(VIEW, NORMAL)), 1.65);
	float phase = dot(local,vec3(3.0,12.0,4.0)) - TIME * 9.0;
	float spark = pow(max(0.0,cos(phase + sin(phase * 2.0) * 0.3)), 5.0);
	ALBEDO = tint.rgb * (0.85 + edge) + vec3(1.0,0.84,0.52) * (spark + edge * 0.65);
	ALPHA = (0.44 + rank * 0.065) * smoothstep(0.04,0.2,length(local));
}
