shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;
uniform float phase;

void fragment() {
	float t = phase*24.;
	float a = UV.x*TAU;
	float twist = a*3.+t-UV.y*14.;
	float strand = .5+.5*sin(twist+.65*sin(17.*a+UV.y*16.+t));
	float ribbon = pow(strand,3.);
	float flame = .5+.5*cos(UV.y*42.-t+a*7.);
	ALBEDO = vec3(.87,.098,.007)+vec3(.55,.75,.22)*ribbon+vec3(.16,.3,.11)*flame;
	ALPHA = .24+.67*ribbon+.12*flame;
}
