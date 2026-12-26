shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_back, shadows_disabled, fog_disabled;
// Drawn as an overlay for a few frames. The fill keeps the whole silhouette
// readable from above, the rim keeps some of the body's shape.
uniform vec4 tint : source_color = vec4(1.0);
uniform float power = 0.0;
void vertex() {
	VERTEX += NORMAL * 0.004;
}
void fragment() {
	float rim = pow(1.0 - abs(dot(normalize(NORMAL),normalize(VIEW))),1.6);
	ALBEDO = tint.rgb * (0.9 + rim * 0.9);
	ALPHA = clamp((0.42 + rim * 0.95) * power,0.0,0.94);
}
