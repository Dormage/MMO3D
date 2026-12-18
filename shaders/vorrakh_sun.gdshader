shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled;
uniform float phase;
uniform bool eclipse;
void vertex() {
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(
		INV_VIEW_MATRIX[0]*length(MODEL_MATRIX[0].xyz),
		INV_VIEW_MATRIX[1]*length(MODEL_MATRIX[1].xyz),
		INV_VIEW_MATRIX[2],MODEL_MATRIX[3]);
}
void fragment() {
	vec2 p = UV*2.0-1.0;
	float r = length(p);
	float a = atan(p.y,p.x+0.00001);
	float spin = phase*9.0;
	float rays = sin(9.0*a+spin-11.0*r)+0.55*sin(17.0*a-spin+6.0*r)+0.23*sin(37.0*a+spin);
	float edge = 0.43+0.025*rays;
	float corona = exp(-12.0*abs(r-edge))*(1.6+0.7*rays);
	float core = (1.0-smoothstep(0.13,edge,r))*(eclipse?0.04:1.75);
	ALBEDO = vec3(2.3,1.65,0.57)*core+vec3(1.9,0.38,0.025)*corona
		+vec3(1.0,0.91,0.57)*(1.0-smoothstep(0.0,0.046,abs(r-edge)));
	ALPHA = 1.0-smoothstep(0.68,1.0,r);
}
