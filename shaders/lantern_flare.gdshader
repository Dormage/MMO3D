shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
uniform vec3 tone : source_color;
uniform float heat;
void vertex() {
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
}
void fragment() {
	vec2 v = abs(UV*2.0-1.0);
	float r = length(v);
	float rays = exp(-48.0*v.x-4.0*v.y)+exp(-75.0*v.y-2.6*v.x);
	float core = exp(-12.0*r);
	ALBEDO = tone*(.62*exp(-4.5*r)+rays)+vec3(2.0*core);
	ALPHA = heat*(1.0-smoothstep(.65,1.0,r));
}
