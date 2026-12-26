shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never;
uniform float phase;
void vertex() {
	float radius = length(MODELVIEW_MATRIX[0].xyz);
	MODELVIEW_MATRIX = mat4(vec4(radius,0.,0.,0.),vec4(0.,radius,0.,0.),vec4(0.,0.,radius,0.),MODELVIEW_MATRIX[3]);
}
void fragment() {
	vec2 p = UV*2.-1.;
	float d = length(p);
	float a = atan(p.y,p.x+.00001);
	float wisps = sin(5.*a-18.*d+phase*19.+sin(a*9.+phase*6.)*1.3);
	float wall = abs(d-.47-wisps*.088);
	float haze = 1.-smoothstep(.34,1.,d);
	float fire = (1.-smoothstep(0.,.069,wall))*(.5+.5*wisps);
	ALBEDO = vec3(.24,.94,.04)*haze + vec3(.57,1.,.16)*fire;
	ALPHA = .39*haze+.45*fire;
}
