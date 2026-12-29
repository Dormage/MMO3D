shader_type spatial;
// Invisible. Marks the pixels where a body can be seen, so the red outline of a
// hidden monster never paints over a player, another monster or itself.
render_mode unshaded, depth_draw_never, depth_test_default, cull_back, shadows_disabled, fog_disabled;
stencil_mode write, compare_always, 1;

void fragment() {
	ALBEDO = vec3(0.0);
	ALPHA = 0.0;
}
