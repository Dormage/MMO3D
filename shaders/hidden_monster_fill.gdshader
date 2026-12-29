shader_type spatial;
// Faint red body of a monster, only where something stands in front of it.
render_mode unshaded, depth_draw_never, depth_test_inverted, cull_back, shadows_disabled, fog_disabled;
stencil_mode read, write, compare_not_equal, 1;

uniform vec4 tint : source_color = vec4(1.0, 0.13, 0.08, 0.2);
// Metres. Grass and stones closer to the body than this do not count as cover.
uniform float slack = 0.8;

void vertex() {
	vec3 at = (MODELVIEW_MATRIX*vec4(VERTEX,1.0)).xyz;
	at -= normalize(at)*min(slack,length(at)*0.5);
	POSITION = PROJECTION_MATRIX*vec4(at,1.0);
}

void fragment() {
	ALBEDO = tint.rgb;
	ALPHA = tint.a;
}
