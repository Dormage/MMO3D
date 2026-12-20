shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled;
void fragment() {
	vec2 v = UV*2.-1.;
	float d = dot(v,v);
	ALBEDO = vec3(.068,.042,.06);
	ALPHA = .59*pow(max(0.,1.-d),3.);
}
